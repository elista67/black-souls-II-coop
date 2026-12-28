"""Exclusive handoff of the guest's native combat state. No damage simulation."""
from time import monotonic
from gameplay import CommandError
from protocol import integer
from guest_bag import validate_bag
from guest_character import validate_character
from expanded_progress_rules import EVENT_TROOPS

# Numeric metadata for reviewed pages. The map-37 groups depend on a scoped
# host encounter tier; do not copy the host's raw story switches/variables.
SOLO_EVENTS=dict(EVENT_TROOPS)

class SoloBattle:
    def __init__(self,clock=monotonic):
        self.clock=clock;self.record=None;self.last_id=0;self.last_result=None;self.tier=-1
    def current(self):
        if self.record and self.record['phase']=='requested' and self.clock()-self.record['created']>25:
            self._clear('cancelled')
        return self.record
    def locked(self):return self.current() is not None
    def combat_locked(self):
        r=self.current();return bool(r and r['phase'] in ('active','finished'))
    def flag(self):
        r=self.current();return f"ss.{r['map_id']}.{r['event_id']}.D" if r else None
    def _clear(self,outcome):
        r=self.record;self.last_result={'id':r['id'],'outcome':outcome};self.record=None
    def _record(self,slot,msg,phase,required_slot):
        r=self.current()
        if slot!=required_slot or not r or r['phase']!=phase or not integer(msg.get('lease_id'),r['id'],r['id']):raise CommandError('invalid solo lease or owner')
        return r
    def _separation_basis(self,session,m):
        if session.online()!={1,2}:return None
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
        choices=SOLO_EVENTS.get((m,e),())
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
    def approve(self,slot,msg,session):
        r=self._record(slot,msg,'requested',1)
        if type(msg.get('accepted')) is not bool:raise CommandError('invalid solo approval')
        if not msg['accepted'] or not self.allowed_troop(r['map_id'],r['event_id'],r['troop']) or self._separation_basis(session,r['map_id'])!=r['basis'] or not self._not_shared(session) or not integer(msg.get('bag_revision'),session.guest_bag.revision,session.guest_bag.revision) or not integer(msg.get('character_revision'),session.guest_character.revision,session.guest_character.revision) or session.progress.values.get(self.flag()) is True:
            self._clear('cancelled');return True
        r.update(phase='active',bag_revision=session.guest_bag.revision,character_revision=session.guest_character.revision);return True
    def finish(self,slot,msg,session):
        r=self._record(slot,msg,'active',2)
        result=msg.get('result')
        if not integer(result,0,2):raise CommandError('invalid native battle result')
        bag=validate_bag(msg.get('bag'));char=validate_character(msg.get('character'));old=session.guest_character.value
        if char['template']!=old['template'] or char['class_id']!=old['class_id'] or char['equips']!=old['equips'] or char['level']<old['level'] or char['exp']<old['exp']:raise CommandError('guest identity or equipment changed in solo battle')
        if result!=0 and (char['exp']!=old['exp'] or char['level']!=old['level'] or bag['gold']>session.guest_bag.bag['gold']):raise CommandError('reward with no victory')
        if session.guest_bag.revision!=r['bag_revision'] or session.guest_character.revision!=r['character_revision'] or session.progress.values.get(self.flag()) is True:raise CommandError('solo state changed unexpectedly')
        # Validate all values before committing. The progress store is the only fallible durable write.
        if result==0:session.progress.patch(session.progress.revision,[[self.flag(),True]])
        session.guest_bag.bag=bag;session.guest_bag.revision+=1
        session.guest_character.value=char;session.guest_character.revision+=1
        r.update(phase='finished',battle_result=result,bag_revision=session.guest_bag.revision,character_revision=session.guest_character.revision)
        return True
    def ack(self,slot,msg):
        self._record(slot,msg,'finished',1);self._clear('applied');return True
    def cancel(self,slot,msg):
        r=self.current()
        if slot!=2 or not r or r['phase'] not in ('requested','active') or not integer(msg.get('lease_id'),r['id'],r['id']):raise CommandError('cannot cancel solo lease')
        self._clear('cancelled');return True
    def disconnect(self,slot):
        r=self.current()
        if r and r['phase'] in ('requested','active') and slot==2:self._clear('cancelled')
    def snapshot(self):
        r=self.current()
        return {'type':'solo_status','lease':{k:v for k,v in r.items() if k not in ('created','basis')} if r else None,'result':self.last_result,'tier':self.tier}
