"""Exclusive handoff of the guest's native combat state. No damage simulation."""
from time import monotonic
from gameplay import CommandError
from protocol import integer
from guest_bag import validate_bag
from guest_character import validate_character
from expanded_progress_rules import EVENT_TROOPS,event_troops,LEGACY_BUILD_PROFILE,validate_build_profile

# Numeric metadata for reviewed pages. The map-37 groups depend on a scoped
# host encounter tier; do not copy the host's raw story switches/variables.
SOLO_EVENTS=dict(EVENT_TROOPS)
DEATH_ACTIVE_TTL=240

class SoloBattle:
    def __init__(self,clock=monotonic,build_profile=LEGACY_BUILD_PROFILE):
        self.build_profile=validate_build_profile(build_profile);self.events=event_troops(build_profile)
        self.clock=clock;self.record=None;self.last_id=0;self.last_result=None;self.tier=-1;self.last_death_battle_seq=0
    def current(self):
        if self.record:
            phase=self.record['phase']
            elapsed=self.clock()-self.record['created']
            if (phase=='requested' and elapsed>25) or (phase=='active' and self.record.get('kind')=='death' and elapsed>DEATH_ACTIVE_TTL):
                self._clear('cancelled')
        return self.record
    def locked(self):return self.current() is not None
    def combat_locked(self):
        r=self.current();return bool(r and r['phase'] in ('active','finished'))
    def flag(self):
        r=self.current();return f"ss.{r['map_id']}.{r['event_id']}.D" if r and r.get('kind')!='death' else None
    def _clear(self,outcome):
        r=self.record;self.last_result={'id':r['id'],'outcome':outcome}
        if r.get('kind')=='death':self.last_result.update(kind='death',battle_seq=r['battle_seq'],bag_revision=r['bag_revision'],character_revision=r['character_revision'])
        self.record=None
    def _record(self,slot,msg,phase,required_slot):
        r=self.current()
        if slot!=required_slot or not r or r['phase']!=phase or not integer(msg.get('lease_id'),r['id'],r['id']):raise CommandError('invalid solo lease or owner')
        return r
    def _separation_basis(self,session,m):
        # Applies only to a new request/approval, never native finish/ACK.
        if session.online()!={1,2} or any(not session.players[i].position_confirmed for i in (1,2)):return None
        a,b=(session.players[i].pos for i in (1,2))
        if not a or not b or b['map_id']!=m:return None
        if a['map_id']!=m:return 'offmap'
        observed=session.observed_battle
        if observed.state in ('idle','ended'):
            # Guest may own its first fight while the host is exploring.
            return 'host_idle' if abs(b['x']-a['x'])+abs(b['y']-a['y'])>5 else None
        loc=observed.location
        # An already-active host fight retains its fixed origin.
        if observed.state=='active' and observed.guest_actor==0 and loc and loc[0]==m and abs(b['x']-loc[1])+abs(b['y']-loc[2])>5:
            return 'host_active'
        return None
    def cancel_requested(self):
        r=self.current()
        if r and r['phase']=='requested':
            self._clear('cancelled')
            return True
        return False
    def _not_shared(self,session):
        b=session.observed_battle
        return not (b.state=='active' and b.guest_actor) and not (session.battle and session.battle.status=='active')
    def context(self,slot,msg):
        tier=msg.get('tier')
        if slot!=1 or not integer(tier,0,2):raise CommandError('invalid host encounter context')
        changed=self.tier!=tier;self.tier=tier;return changed
    def allowed_troop(self,m,e,t):
        choices=self.events.get((m,e),())
        if m==37:
            if self.tier==1:choices=choices[:3]
            elif self.tier==2:choices=choices[3:]
            else:choices=()
        return t in choices
    def request(self,slot,msg,session):
        if slot!=2 or self.locked():raise CommandError('solo battle unavailable')
        m,e,t=(msg.get(k) for k in ('map_id','event_id','troop'))
        if not all(integer(v,1,999999) for v in (m,e,t)) or not self.allowed_troop(m,e,t) or (m,e) not in session.event_intents.allowed:raise CommandError('unreviewed solo encounter')
        key=f'ss.{m}.{e}.D'
        if key not in session.progress.rules or session.progress.values.get(key) is True:raise CommandError('encounter already cleared or unavailable')
        basis=self._separation_basis(session,m)
        if basis is None or not self._not_shared(session) or session.event_intents.snapshot() or session.guest_character._pending():raise CommandError('solo encounter requires separate available players')
        br,cr=msg.get('bag_revision'),msg.get('character_revision')
        if not session.guest_bag.bag or not session.guest_character.value or not integer(br,1,session.guest_bag.revision) or not integer(cr,1,session.guest_character.revision):raise CommandError('guest state not synchronized')
        self.last_id+=1;self.record=dict(id=self.last_id,phase='requested',map_id=m,event_id=e,troop=t,bag_revision=br,character_revision=cr,created=self.clock(),battle_result=-1,basis=basis)
        return True
    def _shared_end_state(self,slot,msg,session,dead):
        # The host captured pre-end life state before native victory cleanup,
        # then synchronized the final runtime clone and separate reward bag.
        if slot!=1 or self.locked() or session.online()!={1,2}:raise CommandError('shared death reservation unavailable')
        if type(msg.get('pre_end_dead')) is not bool or msg['pre_end_dead'] is not dead:
            raise CommandError('explicit native pre-end life proof required')
        observed=session.observed_battle
        seq,actor=msg.get('battle_seq'),msg.get('guest_actor')
        defeat=dead and observed.result==2
        if (observed.state!='ended' or not (observed.result==0 or defeat) or observed.host_left or
                not integer(seq,observed.seq,observed.seq) or seq<=self.last_death_battle_seq or
                not integer(actor,1,999999) or actor!=observed.guest_actor):
            raise CommandError('shared death must reference current unconsumed shared battle end')
        rows=(observed.stats or {}).get('actors',[])
        guest_rows=[row for row in rows if row[0]==actor]
        host_rows=[row for row in rows if row[0]!=actor]
        if defeat:
            proof=observed.defeat_proof
            if (not proof or proof['guest_actor']!=actor or proof['end_seq']!=seq or proof['seq']>=seq or
                    len(guest_rows)!=1 or not host_rows or any(row[2] not in (0,1) for row in rows) or
                    {row[0] for row in rows}!=proof['actors']):
                raise CommandError('shared loss requires validated native pre-defeat proof')
        elif len(guest_rows)!=1 or (guest_rows[0][2]==0) is not dead or not host_rows or (dead and not any(row[2]>0 for row in host_rows)):
            raise CommandError('no matching native guest life proof and shared host roster at battle end')
        br,cr=msg.get('bag_revision'),msg.get('character_revision')
        if (session.guest_bag.bag is None or session.guest_character.value is None or
                not integer(br,session.guest_bag.revision,session.guest_bag.revision) or
                not integer(cr,session.guest_character.revision,session.guest_character.revision) or
                session.guest_character._pending() or session.event_intents.snapshot() or not self._not_shared(session)):
            raise CommandError('final shared guest state not synchronized')
        hp=session.guest_character.value['hp']
        # Actual RGSS3 victory evidence: pre-end HP0 becomes HP1 in native
        # battle_end. It is not in-fight Raise; still run original common 11.
        if (dead and hp not in (0,1)) or (not dead and hp<=0):
            raise CommandError('final native guest life state does not match proof')
        return seq,br,cr

    def death_start(self,slot,msg,session):
        seq,br,cr=self._shared_end_state(slot,msg,session,True)
        self.last_id+=1;self.last_death_battle_seq=seq
        self.record=dict(id=self.last_id,kind='death',phase='active',battle_seq=seq,
                         map_id=0,event_id=0,troop=0,bag_revision=br,character_revision=cr,
                         created=self.clock(),battle_result=-1,host_applied=False)
        return True

    def death_release(self,slot,msg,session):
        seq,br,cr=self._shared_end_state(slot,msg,session,False)
        if not session.observed_battle.actor_death_seq.get(msg['guest_actor'],0):
            raise CommandError('guest has no prior observed death to release')
        self.last_id+=1;self.last_death_battle_seq=seq
        # No-op state reservation: no native death or revision change. Keep
        # exact final revisions locked until the guest sees/imports them;
        # otherwise a new battle could overtake a stale dead preview.
        self.record=dict(id=self.last_id,kind='death',phase='finished',battle_seq=seq,
                         map_id=0,event_id=0,troop=0,bag_revision=br,character_revision=cr,
                         created=self.clock(),battle_result=-1,host_applied=True)
        return True

    def approve(self,slot,msg,session):
        r=self._record(slot,msg,'requested',1)
        if type(msg.get('accepted')) is not bool:raise CommandError('invalid solo approval')
        if not msg['accepted'] or not self.allowed_troop(r['map_id'],r['event_id'],r['troop']) or self._separation_basis(session,r['map_id'])!=r['basis'] or not self._not_shared(session) or not integer(msg.get('bag_revision'),session.guest_bag.revision,session.guest_bag.revision) or not integer(msg.get('character_revision'),session.guest_character.revision,session.guest_character.revision) or session.progress.values.get(self.flag()) is True:
            self._clear('cancelled');return True
        guest=session.players[2].pos
        # Freeze the actual guest position at approval. Later reverse join
        # uses this encounter origin, never the moving peer map marker.
        origin=[r['map_id'],guest['x'],guest['y']]
        r.update(phase='active',bag_revision=session.guest_bag.revision,character_revision=session.guest_character.revision,origin=origin);return True
    def finish(self,slot,msg,session):
        r=self._record(slot,msg,'active',2)
        result=msg.get('result')
        if not integer(result,0,2):raise CommandError('invalid native battle result')
        bag=validate_bag(msg.get('bag'));char=validate_character(msg.get('character'));old=session.guest_character.value
        if r.get('kind')=='death':
            return self._finish_death(r,result,bag,char,session)
        if char['template']!=old['template'] or char['class_id']!=old['class_id'] or char['equips']!=old['equips'] or char['level']<old['level'] or char['exp']<old['exp']:raise CommandError('guest identity or equipment changed in solo battle')
        if result!=0 and (char['exp']!=old['exp'] or char['level']!=old['level'] or bag['gold']>session.guest_bag.bag['gold']):raise CommandError('reward with no victory')
        if session.guest_bag.revision!=r['bag_revision'] or session.guest_character.revision!=r['character_revision'] or session.progress.values.get(self.flag()) is True:raise CommandError('solo state changed unexpectedly')
        # Validate all values before committing. The progress store is the only fallible durable write.
        if result==0:session.progress.patch(session.progress.revision,[[self.flag(),True]])
        session.guest_bag.bag=bag;session.guest_bag.revision+=1
        session.guest_character.value=char;session.guest_character.revision+=1
        r.update(phase='finished',battle_result=result,bag_revision=session.guest_bag.revision,character_revision=session.guest_character.revision)
        return True
    def _finish_death(self,r,result,bag,char,session):
        old=session.guest_character.value;old_bag=session.guest_bag.bag
        if (session.online()!={1,2} or session.guest_bag.revision!=r['bag_revision'] or
                session.guest_character.revision!=r['character_revision'] or old['hp'] not in (0,1)):
            raise CommandError('reserved death state changed unexpectedly')
        if result!=2 or char['hp']<=0:raise CommandError('death settlement requires native recovery')
        if any(char[k]!=old[k] for k in ('template','class_id','level','exp','equips')):
            raise CommandError('death settlement cannot change identity, equipment or experience')
        counts={(kind,item):qty for kind,item,qty in old_bag['entries']}
        if bag['gold']>old_bag['gold']:
            raise CommandError('death settlement cannot award souls')
        for kind,item,qty in bag['entries']:
            old_qty=counts.get((kind,item),0)
            if qty<=old_qty:continue
            # Reviewed native common event 11: refill items 1/2 from local
            # capacity variables and grant exactly one item 17. Native
            # ordinary inventory cap is 99; never allow other item gains.
            refill=kind=='item' and item in (1,2) and qty<=99
            death_item=kind=='item' and item==17 and qty<=min(old_qty+1,99)
            if not (refill or death_item):
                raise CommandError('death settlement cannot award unreviewed items')
        # All checks succeeded. Atomic in-memory commit under Session.lock.
        # Unlike encounter victory, there is no shared progress flag write.
        session.guest_bag.bag=bag;session.guest_bag.revision+=1
        session.guest_character.value=char;session.guest_character.revision+=1
        r.update(phase='finished',battle_result=2,bag_revision=session.guest_bag.revision,character_revision=session.guest_character.revision)
        return True

    def ack(self,slot,msg):
        r=self._record(slot,msg,'finished',1)
        if r.get('kind')=='death':
            if r['host_applied']:return False
            r['host_applied']=True
        else:self._clear('applied')
        return True

    def death_ack(self,slot,msg):
        r=self._record(slot,msg,'finished',2)
        if (r.get('kind')!='death' or not r['host_applied'] or
                not integer(msg.get('bag_revision'),r['bag_revision'],r['bag_revision']) or
                not integer(msg.get('character_revision'),r['character_revision'],r['character_revision'])):
            raise CommandError('death state is not committed and imported')
        self._clear('not_needed' if r['battle_result']==-1 else 'applied');return True
    def cancel(self,slot,msg):
        r=self.current()
        if not r or (slot!=2 and not (slot==1 and r.get('kind')=='death')) or r['phase'] not in ('requested','active') or not integer(msg.get('lease_id'),r['id'],r['id']):raise CommandError('cannot cancel solo lease')
        self._clear('cancelled');return True
    def disconnect(self,slot):
        r=self.current()
        if r and r['phase'] in ('requested','active') and (slot==2 or slot==1 and r.get('kind')=='death'):self._clear('cancelled')
    def snapshot(self):
        r=self.current()
        return {'type':'solo_status','lease':{k:v for k,v in r.items() if k not in ('created','basis')} if r else None,'result':self.last_result,'tier':self.tier}
