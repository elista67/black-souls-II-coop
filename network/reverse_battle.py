"""Private lease-scoped native guest observation and host join foundation.
No local simulation; victory-only atomic settlement; non-victory held.
A permitted clone is conservatively locked until future verified settlement.
"""
import copy
import json
from time import monotonic
from battle_observation import BattleObservation
from battle_input_queue import BattleInputQueue
from battle_stats import validate_stats
from guest_bag import validate_bag
from guest_character import validate_character
from gameplay import CommandError
from protocol import integer,MAX_FRAME
from expanded_progress_rules import LEGACY_BUILD_PROFILE,validate_build_profile,map37_tier_event_id

# This narrow multi-enemy scope was inspected against the local native game data.
# Multiple members may share an enemy database ID; index is the identity.
REVERSE_MULTI_ENEMY_TROOPS={(37,8,65):(40,),(37,8,66):(40,40),(37,8,67):(40,40,40),
                            (37,8,68):(41,),(37,8,69):(41,41),(37,8,70):(41,41,41),(53,15,8):(8,)}
REVERSE_EVENTS=frozenset(((51,13,1),(51,14,1))) | frozenset(REVERSE_MULTI_ENEMY_TROOPS)
OFFER_TTL=15.0
OWNER_TRANSITION_TTL=15.0
OWNER_PHASES=('owner_escape_reserved','owner_departed','owner_rejoin_permitted')
LOCKED_PHASES=('offered','escrowed','permitted','joined','settlement_required','held','committed','escape_committed')+OWNER_PHASES
IRREVERSIBLE_PHASES=('permitted','joined','settlement_required','held','committed')+OWNER_PHASES
REVERSE_COMMANDS=frozenset(('reverse_observe','reverse_offer','reverse_offer_bag','reverse_ready',
                            'reverse_join_applied','reverse_cancel_offer','reverse_input_open',
                            'reverse_input_choose','reverse_input_finish','reverse_settle_host','reverse_settle_guest','reverse_settle_ack','reverse_escape_report','reverse_escape_ack','reverse_partial_reward_host','reverse_partial_reward_guest','reverse_partial_death_finish',
                            'reverse_owner_escape_intent','reverse_owner_escape_report','reverse_owner_rejoin_prepare','reverse_owner_rejoin_applied',
                            'reverse_host_only_owner_confirm','reverse_host_only_finish','reverse_item_used','reverse_host_only_escape_report'))
REVERSE_QUERIES=frozenset(('reverse_status','reverse_observation','reverse_input','reverse_options',
                           'reverse_bag_status','reverse_character_status','reverse_settlement_status','reverse_result_host','reverse_result_guest','reverse_parity_status','reverse_escape_result','reverse_partial_status','reverse_partial_reward_result','reverse_owner_status','reverse_current_bag','reverse_item_status'))

def validate_fidelity(value,character):
    if not isinstance(value,dict) or set(value)!={'params','skills','learned','attack','guard','clean'} or value['clean'] is not True:
        raise CommandError('unsupported reverse actor state')
    params=value['params']
    if (not isinstance(params,list) or len(params)!=8 or not all(integer(v,0,999999999) for v in params)
            or params[0]<1 or character['hp']>params[0] or character['mp']>params[1]):
        raise CommandError('invalid reverse actor parameters')
    for key in ('skills','learned'):
        ids=value[key]
        if (not isinstance(ids,list) or len(ids)>128 or not all(integer(v,1,999999) for v in ids)
                or ids!=sorted(set(ids))):
            raise CommandError('invalid reverse skill list')
    if not set(value['learned']).issubset(value['skills']) or not all(integer(value[k],1,999999) for k in ('attack','guard')):
        raise CommandError('invalid reverse actor skills')
    return copy.deepcopy(value)

class ReverseBattle:
    def __init__(self,clock=monotonic,parity_enabled=False,partial_death_enabled=False,owner_escape_enabled=False,strict_skill_enabled=False,item1_enabled=False,owner_terminal_enabled=False,build_profile=LEGACY_BUILD_PROFILE):
        if (partial_death_enabled or owner_escape_enabled) and not parity_enabled:raise ValueError('reverse optional parity required')
        if item1_enabled and not strict_skill_enabled:raise ValueError('native item1 requires strict private skill gate')
        if owner_terminal_enabled and not owner_escape_enabled:raise ValueError('host-only terminal requires private owner escape')
        self.build_profile=validate_build_profile(build_profile)
        self.reviewed_troops={(m,map37_tier_event_id(self.build_profile) if (m,e)==(37,8) else e,t):ids
                              for (m,e,t),ids in REVERSE_MULTI_ENEMY_TROOPS.items()}
        self.reviewed_events=frozenset(((51,13,1),(51,14,1))) | frozenset(self.reviewed_troops)
        self.owner_terminal_enabled=owner_terminal_enabled
        self.strict_skill_enabled=strict_skill_enabled;self.item1_enabled=item1_enabled
        self.clock=clock;self.parity_enabled=parity_enabled;self.partial_death_enabled=partial_death_enabled;self.owner_escape_enabled=owner_escape_enabled
        self._reset()
    def _reset(self):
        self.lease_id=0;self.origin=None;self.event_id=0;self.troop=0;self.owner_actor=0
        self.phase='unavailable';self.offer=None;self.last_offer=None;self.last_offer_id=0
        self.observed=BattleObservation();self.input=BattleInputQueue();self.settlement=None
        self.escape_attempt=None;self.escape=None;self.last_escape=None;self.last_escape_failure=None;self.partial_proof=None
        self.item_attempt=None;self.last_item_used=None;self.item_revision=0
        self.owner_transition=None;self.owner_departure=None;self.owner_generation=0;self.last_owner_transition=None;self.owner_victory_proof=None
        self.owner_terminal_proof=None;self.last_host_only_escape=None
    def _eligible(self,session):
        if not session.reverse_enabled:return None
        r=session.solo.current()
        if not r or r['phase']!='active' or r.get('kind')=='death' or (r['map_id'],r['event_id'],r['troop']) not in self.reviewed_events:
            return None
        origin=r.get('origin')
        if not isinstance(origin,list) or len(origin)!=3 or origin[0]!=r['map_id'] or not all(integer(v,0,99999) for v in origin[1:]):
            return None
        return r
    def _validate_encounter_stats(self,value):
        stats=validate_stats(value)
        if self.origin:
            expected=self.reviewed_troops.get((self.origin[0],self.event_id,self.troop))
            if expected is not None:
                roster=[(row[0],row[1]) for row in stats['enemies']]
                if roster!=[(ident,index) for index,ident in enumerate(expected)]:
                    raise CommandError('reverse multi-enemy roster must match reviewed troop')
            if (self.origin[0],self.event_id,self.troop)==(53,15,8):
                row=stats['enemies'][0]
                if row[3]!=600 or row[5]!=50 or self.observed.stats is None and row[2:6]!=[600,600,50,50]:
                    raise CommandError('reverse T8 requires exact ordinary native stats')
        return stats
    def _drop_offer(self,outcome):
        if self.offer:
            self.last_offer={'id':self.offer['id'],'outcome':outcome}
            self.offer=None
        self.phase='ended' if self.observed.state=='ended' else 'watching'
        self.input.cancel()
    def _hold(self,outcome):
        if self.offer:self.last_offer={'id':self.offer['id'],'outcome':outcome}
        self.phase='held'
        self.input.cancel()
    def sync(self,session):
        lease=self._eligible(session)
        if self.phase in ('committed','escape_committed'):
            # The finished solo lease is retained until both import ACKs.
            return
        if self.phase in ('retired','escape_retired') and not lease:return
        if not lease and self.last_escape and self.offer is None and self.phase in ('watching','ended'):
            # Host import ACK may have succeeded but its receipt was lost
            # just before the owner finished. Keep the exact detach tombstone.
            self.phase='escape_retired';return
        if not lease or self.lease_id!=lease['id']:
            if self.phase in IRREVERSIBLE_PHASES:
                # A legacy solo lease must never clear after permit; if
                # external code unexpectedly does, retain the escrow.
                self._hold('lease_lost')
                return
            self._reset()
            if lease:
                self.lease_id=lease['id'];self.origin=list(lease['origin'])
                self.event_id=lease['event_id'];self.troop=lease['troop']
                char=session.guest_character.value
                self.owner_actor=char['template'] if char else 0
                self.phase='available'
        if self.offer and self.phase in ('offered','escrowed','permitted'):
            elapsed=self.clock()-self.offer['created']
            if elapsed>OFFER_TTL:
                if self.phase=='permitted':self._hold('permit_timeout')
                else:self._drop_offer('expired')
        if self.owner_transition and self.phase in ('owner_escape_reserved','owner_rejoin_permitted') and self.clock()-self.owner_transition['created']>OWNER_TRANSITION_TTL:
            self._hold('owner_transition_timeout')
        if session.online()!={1,2} and self.offer:
            if self.phase in ('offered','escrowed'):self._drop_offer('disconnected')
            elif self.phase in ('permitted','joined')+OWNER_PHASES or self.phase=='settlement_required' and self.settlement is None:self._hold('disconnected')
    def host_locked(self,session):
        self.sync(session)
        return bool(self.offer and self.phase in LOCKED_PHASES)
    def settlement_locked(self,session):
        self.sync(session)
        return bool(self.offer and self.phase in IRREVERSIBLE_PHASES)
    def disconnect(self,slot,session):
        # Called after writer is cleared, under Session.lock.
        self.sync(session)
    def _lease(self,msg,session):
        self.sync(session)
        if not self.lease_id or not integer(msg.get('lease_id'),self.lease_id,self.lease_id):
            raise CommandError('stale or unsupported reverse lease')
    def _offer(self,msg,session):
        self._lease(msg,session)
        if not self.offer or not integer(msg.get('offer_id'),self.offer['id'],self.offer['id']):
            raise CommandError('stale reverse offer')
        return self.offer
    def _seq(self,msg):
        if not integer(msg.get('observation_seq'),self.observed.seq,self.observed.seq):
            raise CommandError('stale reverse observation')
    def _host_idle(self,session):
        if session.online()!={1,2} or session.observed_battle.state=='active' or (session.battle and session.battle.status=='active'):
            return False
        if session.event_intents.snapshot() or session.guest_character._pending() or session.dialogue.value or session.battle_input.pending:
            return False
        # Host proximity for a new offer/permit must be observed in the
        # current connection, not the retained escrow coordinate.
        if not session.players[1].position_confirmed:return False
        p=session.players[1].pos
        return bool(p and self.origin and p['map_id']==self.origin[0] and abs(p['x']-self.origin[1])+abs(p['y']-self.origin[2])<=5)
    def _owner_alive(self):
        rows=(self.observed.stats or {}).get('actors',[])
        return any(row[0]==self.owner_actor and row[2]>0 for row in rows)
    def _host_actor(self):
        return self.offer.get('host_actor',0) if self.offer else 0
    def observe(self,slot,msg,session):
        self._lease(msg,session)
        if self.phase=='escape_committed':
            lease=self._eligible(session)
            if not lease or lease['id']!=self.lease_id:raise CommandError('escaped native owner lease already ended')
        if slot!=2 or self.phase in ('held','settlement_required','ended','committed','retired','escape_retired'):
            raise CommandError('only active native guest owner may observe')
        event=msg.get('event')
        if self.phase in ('owner_escape_reserved','owner_rejoin_permitted'):
            raise CommandError('native owner transition reserved until exact report')
        if self.escape_attempt and self.escape_attempt.get('host_only'):
            raise CommandError('host-only native escape must report before further observation')
        if self.owner_terminal_proof and event!='end':
            proof=self.owner_terminal_proof
            if (proof['result']!=2 or event!='stats' or proof.get('native_cleanup_seq')):
                raise CommandError('host-only terminal proof holds observation until native end')
            stats=self._validate_encounter_stats(msg.get('stats'));rows=stats['actors'];before=proof['stats']
            if (len(rows)!=1 or rows[0][0]!=self._host_actor() or rows[0][1]!=0 or rows[0][2] not in (0,1) or
                    rows[0][3:]!=before['actors'][0][3:] or stats['enemies']!=before['enemies']):
                raise CommandError('host-only native defeat cleanup changed roster/HP or enemies')
            changed=self.observed.apply(msg);proof['native_cleanup_seq']=self.observed.seq
            return changed
        if self.item_attempt:
            if event not in ('action','stats','audio'):raise CommandError('native item proof required before battle transition')
            if event=='action' and (self.item_attempt.get('action_seq') or msg.get('side')!='actor' or msg.get('subject')!=self.item_attempt['actor'] or msg.get('item')!=1):
                raise CommandError('unexpected action before native item proof')
        if event=='start':
            location=msg.get('location')
            valid_location=isinstance(location,list) and len(location)==3 and all(integer(v,w,w) for v,w in zip(location,self.origin))
            if self.phase!='available' or not integer(msg.get('troop'),self.troop,self.troop) or not valid_location or not integer(msg.get('owner_actor'),self.owner_actor,self.owner_actor) or not self.owner_actor:
                raise CommandError('reverse start does not match approved native encounter')
            self.observed.apply(dict(seq=msg.get('seq'),event='start',troop=self.troop,location=self.origin,guest_actor=0))
            self.phase='watching';return True
        if self.observed.state!='active' or self.phase=='available' or event not in ('stats','action','audio','end','defeat_proof','partial_victory_proof','host_only_victory_proof','host_only_defeat_proof'):
            raise CommandError('invalid reverse observation event')
        if event=='host_only_defeat_proof':return self.capture_host_only_defeat(msg)
        if event=='host_only_victory_proof':
            return self.capture_host_only_proof(msg)
        if event=='partial_victory_proof':
            return self.capture_partial_proof(msg)
        if event=='defeat_proof':
            if (not self.parity_enabled or self.phase!='joined' or self.escape_attempt is not None or
                    msg.get('native_death') is not True or not integer(msg.get('native_event'),self.event_id,self.event_id) or
                    not integer(msg.get('host_actor'),self._host_actor(),self._host_actor())):
                raise CommandError('reverse native defeat proof unavailable')
            msg=dict(msg,guest_actor=self._host_actor())
        if event=='stats':
            stats=self._validate_encounter_stats(msg.get('stats'));rows=stats['actors'];ids={row[0] for row in rows}
            expected={self.owner_actor} if self.phase!='owner_departed' else {self._host_actor()}
            if self.phase in ('permitted','joined'):expected.add(self._host_actor())
            if ((self.owner_actor not in ids and self.phase!='owner_departed') or len(ids)!=len(rows) or not ids.issubset(expected) or
                    self.phase in ('joined','owner_departed') and ids!=expected or
                    self.phase=='owner_departed' and rows[0][1]!=0):
                raise CommandError('reverse stats roster does not match permitted native actors')
        if event=='action' and msg.get('side')=='enemy':
            expected=self.reviewed_troops.get((self.origin[0],self.event_id,self.troop))
            if expected is not None and (not integer(msg.get('subject'),1,999999) or msg['subject'] not in expected):
                raise CommandError('reverse action enemy not in reviewed native troop')
            if (self.origin[0],self.event_id,self.troop)==(53,15,8) and (self.observed.stats is None or not integer(msg.get('item'),1,999999) or msg['item'] not in (7,60)):
                raise CommandError('reverse T8 action not in reviewed native AI')
        if event=='action' and msg.get('side')=='actor':
            allowed={self.owner_actor} if self.phase!='owner_departed' else {self._host_actor()}
            if self.phase=='joined':allowed.add(self._host_actor())
            subject=msg.get('subject')
            if not integer(subject,1,999999) or subject not in allowed:raise CommandError('reverse action actor not joined')
            if (self.partial_death_enabled or self.owner_escape_enabled) and self.observed.actor_dead(subject):
                raise CommandError('dead reverse actor cannot execute action before observed revival')
        # Capture fresh living final roster before native post-battle effects.
        victory_proof=False;defeat_proof=False;partial_proof=None;host_only=None
        if event=='end' and self.phase=='joined' and self.escape_attempt is None and msg.get('result')==0:
            stats=self.observed.stats or {};rows=stats.get('actors',[]);enemies=stats.get('enemies',[])
            victory_proof=bool(self.observed.stats_seq==self.observed.seq and len(rows)==2 and
                {row[0] for row in rows}=={self.owner_actor,self._host_actor()} and
                all(row[2]>0 for row in rows) and enemies and all(row[2]==0 for row in enemies))
        if event=='end' and self.phase=='joined' and self.parity_enabled and self.escape_attempt is None and msg.get('result')==2:
            proof=self.observed.defeat_proof
            defeat_proof=bool(proof and proof['actors']=={self.owner_actor,self._host_actor()} and
                              proof['guest_actor']==self._host_actor())
        if (event=='end' and self.phase=='joined' and msg.get('result')==0 and self.partial_proof and
                self.escape_attempt is None and self.partial_proof['proof_seq']==self.observed.seq):
            partial_proof=copy.deepcopy(self.partial_proof)
        if (event=='end' and self.phase=='owner_departed' and msg.get('result')==0 and self.owner_victory_proof and
                self.owner_victory_proof['proof_seq']==self.observed.seq):
            host_only=copy.deepcopy(self.owner_victory_proof)
        if (event=='end' and self.phase=='owner_departed' and self.owner_terminal_proof and
                msg.get('result')==self.owner_terminal_proof['result'] and
                self.observed.seq==self.owner_terminal_proof.get('native_cleanup_seq',self.owner_terminal_proof['proof_seq'])):
            host_only=copy.deepcopy(self.owner_terminal_proof)
        changed=self.observed.apply(msg)
        if self.item_attempt and event=='action':self.item_attempt['action_seq']=self.observed.seq
        self.owner_victory_proof=None;self.owner_terminal_proof=None
        # Any successfully received action/stats/audio after this exact
        # pre-native victory marker invalidates the partial protocol proof.
        self.partial_proof=None
        if event=='end':
            self.input.cancel()
            if self.phase=='escape_committed':return changed
            if self.phase=='owner_departed' and not host_only:
                self._hold('owner_host_only_unproven_end')
                return changed
            if self.phase in ('permitted','joined','owner_departed'):
                self.phase='settlement_required'
                self.last_offer={'id':self.offer['id'],'outcome':'settlement_required'}
                if victory_proof or partial_proof or host_only or (defeat_proof and self.observed.defeat_proof and self.observed.defeat_proof['end_seq']==self.observed.seq):
                    lease=session.solo.current()
                    self.settlement={'ended_seq':self.observed.seq,'bag_revision':lease['bag_revision'],
                        'character_revision':lease['character_revision'],'parts':{},'acks':set(),
                        'result':host_only.get('result',0) if host_only else (0 if victory_proof or partial_proof else 2),
                        'defeat_proof_seq':0 if victory_proof or partial_proof or host_only else self.observed.defeat_proof['seq']}
                    if partial_proof:
                        self.settlement.update(partial=partial_proof,reward_parts={},death_part=None,
                            guest_baseline=copy.deepcopy(session.guest_character.value),
                            guest_baseline_bag=copy.deepcopy(session.guest_bag.bag))
                    if host_only:
                        self.settlement.update(host_only=host_only,departed_owner=copy.deepcopy(self.owner_departure['state']))
            elif self.offer:self._drop_offer('ended')
            else:self.phase='ended'
        return changed
    def capture_partial_proof(self,msg):
        stats=self.observed.stats or {};actors=stats.get('actors',[]);enemies=stats.get('enemies',[])
        dead=msg.get('dead_actor');host=self._host_actor()
        if (not self.partial_death_enabled or self.phase!='joined' or self.partial_proof is not None or
                self.escape_attempt is not None or self.item_attempt is not None or self.observed.stats_seq!=self.observed.seq or
                not integer(msg.get('seq'),self.observed.seq+1,self.observed.seq+1) or
                not integer(msg.get('seq'),1,2**53-1) or msg.get('native_victory') is not True or
                not integer(msg.get('native_event'),self.event_id,self.event_id) or not integer(msg.get('host_actor'),host,host) or
                not integer(dead,1,999999) or len(actors)!=2 or {row[0] for row in actors}!={self.owner_actor,host} or
                [row[0] for row in actors if row[2]==0]!=[dead] or not enemies or any(row[2]!=0 for row in enemies)):
            raise CommandError('reverse partial victory requires fresh exact one-dead pre-native roster')
        self.observed.seq=msg['seq']
        self.partial_proof={'dead_slot':2 if dead==self.owner_actor else 1,'dead_actor':dead,'proof_seq':msg['seq']}
        self.input.cancel()
        return True
    def offer_host(self,slot,msg,session):
        self._lease(msg,session);self._seq(msg)
        if slot!=1 or self.phase!='watching' or self.observed.state!='active' or not self._host_idle(session) or not self._owner_alive():
            raise CommandError('host cannot offer outside a living nearby idle native fight')
        # Host adapter must prove its local map/one real actor/inventory/save
        # and checkpoint gate; server verifies independently visible state.
        if msg.get('host_safe') is not True or msg.get('checkpoint_idle') is not True or not integer(msg.get('world_revision'),session.progress.revision,session.progress.revision):
            raise CommandError('host local readiness or world revision changed')
        char=validate_character(msg.get('character'))
        if char['hp']<=0:raise CommandError('dead host cannot join')
        fidelity=validate_fidelity(msg.get('fidelity'),char)
        avatar=session.players[1].avatar
        if avatar and any(char[k]!=avatar[a] for k,a in (('template','actor'),('class_id','class_id'),('level','level'))):
            raise CommandError('host character does not match observed avatar')
        self.last_offer_id+=1
        self.offer={'id':self.last_offer_id,'created':self.clock(),'character':char,'fidelity':fidelity,'bag':None,
                    'world_revision':session.progress.revision,'host_actor':0}
        self.phase='offered';return True
    def offer_bag(self,slot,msg,session):
        p=self._offer(msg,session)
        if slot!=1 or self.phase!='offered' or p['bag'] is not None or not self._host_idle(session) or not self._owner_alive() or session.progress.revision!=p['world_revision']:
            raise CommandError('host bag escrow unavailable')
        bag=validate_bag(msg.get('bag'))
        frame={'type':'reverse_bag_status','lease_id':self.lease_id,'offer_id':p['id'],'bag':bag,'request_id':'X'*32}
        if len(json.dumps(frame,separators=(',',':'),ensure_ascii=False).encode())+1>MAX_FRAME:
            raise CommandError('host bag escrow exceeds one bounded frame')
        p['bag']=bag;p['current_bag']=copy.deepcopy(bag);self.item_attempt=None;self.last_item_used=None;self.item_revision=0;self.phase='escrowed';return True
    def cancel_offer(self,slot,msg,session):
        self._offer(msg,session)
        if slot!=1 or self.phase not in ('offered','escrowed'):raise CommandError('cannot cancel a permitted or joined reverse offer')
        self._drop_offer('cancelled');return True
    def ready(self,slot,msg,session):
        p=self._offer(msg,session);self._seq(msg)
        if slot!=2 or self.phase!='escrowed' or type(msg.get('accepted')) is not bool:
            raise CommandError('reverse prepare confirmation unavailable')
        if not msg['accepted']:
            if msg.get('host_actor',0)!=0:raise CommandError('rejected prepare cannot allocate actor')
            self._drop_offer('denied');return True
        actor=msg.get('host_actor')
        rows=(self.observed.stats or {}).get('actors',[])
        if (msg.get('safe_boundary') is not True or not self._host_idle(session) or not self._owner_alive() or
                session.progress.revision!=p['world_revision'] or not integer(actor,1,999999) or
                actor==self.owner_actor or any(row[0]==actor for row in rows)):
            raise CommandError('unsafe reverse clone prepare boundary')
        char=validate_character(msg.get('character'))
        fidelity=validate_fidelity(msg.get('fidelity'),char)
        if char!=p['character'] or fidelity!=p['fidelity']:
            raise CommandError('reverse clone fidelity mismatch')
        p['host_actor']=actor;p['created']=self.clock()
        self.phase='permitted';return True
    def join_applied(self,slot,msg,session):
        p=self._offer(msg,session);self._seq(msg)
        actor=msg.get('host_actor')
        rows=(self.observed.stats or {}).get('actors',[])
        if (slot!=2 or self.phase!='permitted' or msg.get('applied') is not True or
                not integer(actor,p['host_actor'],p['host_actor']) or not self._host_idle(session) or
                session.progress.revision!=p['world_revision'] or self.observed.stats_seq!=self.observed.seq or
                len(rows)!=2 or {row[0] for row in rows}!={self.owner_actor,actor} or any(row[2]<=0 for row in rows)):
            raise CommandError('reverse native roster has not safely applied')
        # Native roster evidence first; only then expose the clone as the
        # remote controlled actor in this completely distinct lane.
        self.observed.apply({'seq':self.observed.seq+1,'event':'join','guest_actor':actor})
        self.phase='joined';return True
    def _current_host_bag(self):
        p=self.offer or {}
        return p.get('current_bag') or p.get('bag')
    def _item_qty(self):
        bag=self._current_host_bag()
        return next((v[2] for v in bag['entries'] if v[:2]==['item',1]),0) if bag else 0
    def _fresh_enemy_targets(self,min_mp):
        """Only a fresh joined roster permits reviewed native enemy skills."""
        stats=self.observed.stats or {};rows=stats.get('actors',[])
        if (self.phase!='joined' or self.observed.stats_seq!=self.observed.seq or len(rows)!=2 or
                [r[0] for r in rows]!=[self.owner_actor,self._host_actor()] or [r[1] for r in rows]!=[0,1] or
                rows[1][2]<=0 or rows[1][4]<min_mp):
            return set()
        return {r[1] for r in stats.get('enemies',[]) if r[2]>0}

    def _reviewed_enemy_skill_targets(self,skill_id):
        if skill_id==28:return self._fresh_enemy_targets(6)
        if skill_id==30:return {-1} if self._fresh_enemy_targets(12) else set()
        if skill_id==9:return {-1} if self._fresh_enemy_targets(0) else set()
        return set()

    def _strict_native_options(self,opts):
        p=self.offer;stats=self.observed.stats
        if not p or not stats or not isinstance(opts,list) or not opts:
            raise CommandError('strict reverse options require current native roster')
        f=p['fidelity']
        enemies={row[1] for row in stats['enemies'] if row[2]>0}
        dead_allies={row[1] for row in stats['actors'] if row[0]!=self._host_actor() and row[2]==0}
        wounded_self={row[1] for row in stats['actors'] if row[0]==self._host_actor() and 0<row[2]<row[3]}
        all_ally_heal=any(0<row[2]<row[3] for row in stats['actors'])
        for row in opts:
            if not isinstance(row,list) or len(row) not in (3,4):
                raise CommandError('strict reverse option shape')
            kind,sid,targets=row[:3]
            if not integer(sid,0,999999) or not isinstance(targets,list) or not targets or not all(integer(t,-1,63) for t in targets):
                raise CommandError('strict reverse option target shape')
            if kind=='item':
                allowed=wounded_self if self.item1_enabled and self.phase=='joined' and sid==1 and len(row)==4 and integer(row[3],1,999999) and row[3]==self._item_qty() else set()
            elif len(row)!=3:allowed=set()
            elif kind=='escape':
                allowed={-1} if self.parity_enabled and (self.phase=='joined' or self.phase=='owner_departed' and self.owner_terminal_enabled) and sid==0 else set()
            elif kind=='skill':
                if sid==f['attack']:allowed=enemies
                elif sid==f['guard']:allowed={-1}
                elif sid in (9,14,15,25,28,30,33,34) and sid in f['skills'] and sid in f['learned']:
                    if sid==14:allowed=enemies
                    elif sid in (9,28,30):allowed=self._reviewed_enemy_skill_targets(sid)
                    elif sid==15:allowed={-1} if self.phase=='joined' and all_ally_heal else set()
                    elif sid==25:allowed={-1} if self.phase=='joined' and enemies else set()
                    elif sid==33:allowed=dead_allies
                    else:allowed={-1} if dead_allies else set()
                else:allowed=set()
            else:allowed=set()
            if not allowed or len(targets)!=len(set(targets)) or set(targets)!=allowed:
                raise CommandError('strict reverse skill or target not reviewed')
    def item_used(self,slot,msg,session):
        if not self.item1_enabled or slot!=2:raise CommandError('native reverse item proof unavailable')
        p=self._offer(msg,session)
        report={k:v for k,v in msg.items() if k!='request_id'}
        if self.last_item_used and report==self.last_item_used:return False
        self._seq(msg)
        a=self.item_attempt
        if self.phase!='joined' or not a or msg.get('native_item') is not True or msg.get('native_quick') is not True:
            raise CommandError('native quick item proof unavailable')
        exact={'input_id':a['input_id'],'actor':a['actor'],'item':1,'target':a['target'],'old_qty':a['qty'],'new_qty':a['qty']-1,
               'action_seq':a.get('action_seq',0),'hp_before':a['hp'],'ap_before':a['ap'],'ap_after':a['ap']}
        if not a.get('action_seq') or any(not integer(msg.get(k),v,v) for k,v in exact.items()):
            raise CommandError('native item proof generation or escrow mismatch')
        stats=self.observed.stats or {};actors=stats.get('actors',[])
        row=next((v for v in actors if v[0]==a['actor'] and v[1]==a['target']),None)
        if (self.observed.stats_seq!=self.observed.seq or not row or not integer(msg.get('hp_after'),a['hp']+1,row[3]) or row[2]!=msg['hp_after'] or row[7]!=a['ap'] or
                not integer(msg.get('quick_count_before'),0,999) or not integer(msg.get('quick_count_after'),msg['quick_count_before']+1,msg['quick_count_before']+1) or self._item_qty()!=a['qty']):
            raise CommandError('native quick item healing/AP/count proof mismatch')
        bag=copy.deepcopy(self._current_host_bag())
        bag['entries']=[([kind,item,qty-1] if qty>1 else None) if (kind,item)==('item',1) else [kind,item,qty] for kind,item,qty in bag['entries']]
        bag['entries']=[v for v in bag['entries'] if v is not None]
        p['current_bag']=validate_bag(bag);self.item_revision+=1
        self.last_item_used=copy.deepcopy(report);self.item_attempt=None
        return True
    def input_command(self,slot,msg,session):
        self._offer(msg,session);self._seq(msg)
        if self.phase not in ('joined','owner_departed') or session.online()!={1,2} or self.escape_attempt is not None or self.partial_proof is not None or self.owner_victory_proof is not None or self.owner_terminal_proof is not None or self.item_attempt is not None:raise CommandError('reverse input unavailable before confirmed join or unresolved escape')
        kind=msg['type']
        if kind=='reverse_input_open':
            if slot!=2 or not integer(msg.get('actor'),self._host_actor(),self._host_actor()):raise CommandError('only native guest opens reverse host input')
            # No item/escape settlement in this foundation. Skill options
            # are bounded by the existing queue; actual fidelity is local.
            opts=msg.get('options')
            kinds=('skill','escape') if self.parity_enabled and (self.phase=='joined' or self.phase=='owner_departed' and self.owner_terminal_enabled) else ('skill',)
            if self.item1_enabled and self.phase=='joined':kinds=kinds+('item',)
            if not isinstance(opts,list) or any(not isinstance(row,list) or not row or row[0] not in kinds for row in opts):
                raise CommandError('reverse foundation rejects unreviewed item commands')
            if self.strict_skill_enabled:self._strict_native_options(opts)
            return self.input.open(1,msg,self.observed,{1,2})
        if kind=='reverse_input_choose':
            if slot!=1:raise CommandError('only host chooses reverse input')
            skill_id=msg.get('item')
            if (self.strict_skill_enabled and msg.get('kind')=='skill' and skill_id in (9,28,30) and
                    skill_id not in (self.offer['fidelity']['attack'],self.offer['fidelity']['guard'])):
                target=msg.get('target')
                if not integer(target,-1,63) or target not in self._reviewed_enemy_skill_targets(skill_id):
                    raise CommandError('native reviewed enemy skill target/caster no longer available')
            return self.input.choose(2,msg,self.observed,{1,2})
        if slot!=2:raise CommandError('only native guest finishes reverse input')
        pending=self.input.pending
        if (self.strict_skill_enabled and msg.get('accepted') is True and pending and pending['choice'] and
                pending['choice'][0]=='skill' and pending['choice'][1] in (9,28,30) and
                pending['choice'][1] not in (self.offer['fidelity']['attack'],self.offer['fidelity']['guard']) and
                pending['choice'][2] not in self._reviewed_enemy_skill_targets(pending['choice'][1])):
            raise CommandError('native reviewed enemy skill target/caster no longer available')
        is_escape=bool(pending and pending['choice'] and pending['choice'][0]=='escape' and msg.get('accepted') is True)
        is_item=bool(pending and pending['choice'] and pending['choice'][0]=='item' and msg.get('accepted') is True)
        if is_item:
            if not self.item1_enabled or self.phase!='joined' or pending['choice'][1]!=1 or self._item_qty()<=0:raise CommandError('native item escrow unavailable')
            target=pending['choice'][2];row=next((v for v in (self.observed.stats or {}).get('actors',[]) if v[0]==pending['actor'] and v[1]==target and 0<v[2]<v[3]),None)
            if not row:raise CommandError('native item target no longer wounded')
            attempt=dict(input_id=pending['id'],actor=pending['actor'],target=target,qty=self._item_qty(),hp=row[2],ap=row[7],seq=self.observed.seq)
        host_only_escape=bool(is_escape and self.phase=='owner_departed')
        if host_only_escape:
            if not self.owner_terminal_enabled or not self.owner_departure:
                raise CommandError('host-only native escape unavailable')
            rollback_stats=self._owner_stats(False)
            if all(r[2]==0 for r in rollback_stats['enemies']):raise CommandError('native battle already won')
        changed=self.input.finish(1,msg,self.observed,{1,2})
        if is_item:self.item_attempt=attempt
        if is_escape:
            self.escape_attempt={'input_id':pending['id'],'actor':pending['actor'],'seq':self.observed.seq}
            if host_only_escape:
                self.escape_attempt.update(host_only=True,departure_id=self.owner_departure['id'],stats=rollback_stats)
        return changed
    @staticmethod
    def _no_reward(part,baseline,baseline_bag,death=False):
        char=part['character'];bag=part['bag']
        if (char['hp']<=0 or any(char[k]!=baseline[k] for k in ('template','class_id','level','exp','equips')) or
                bag['gold']>baseline_bag['gold']):
            raise CommandError('native non-victory cannot award souls, progression or equipment')
        counts={(kind,item):qty for kind,item,qty in baseline_bag['entries']}
        for kind,item,qty in bag['entries']:
            old=counts.get((kind,item),0)
            if qty<=old:continue
            if death and kind=='item' and ((item in (1,2) and qty<=99) or (item==17 and qty<=min(old+1,99))):
                continue
            raise CommandError('native non-victory cannot award unreviewed items')
    def escape_report(self,slot,msg,session):
        if not self.parity_enabled or slot!=2 or type(msg.get('success')) is not bool:
            raise CommandError('reverse escape reporting unavailable')
        p=self._offer(msg,session)
        report={k:v for k,v in msg.items() if k!='request_id'}
        attempt=self.escape_attempt
        if attempt and attempt.get('host_only'):raise CommandError('host-only escape uses its own native proof')
        pending_disconnect=bool(self.phase=='held' and self.last_offer and self.last_offer['outcome']=='disconnected' and
                                self.observed.state=='active' and 2 in session.online())
        if not attempt or (self.phase!='joined' and not pending_disconnect):
            # Receipt loss replay is a no-op only for an exact previously
            # authenticated authority report.
            prior=self.escape or self.last_escape_failure
            if prior and prior['report']==report:return False
            raise CommandError('reverse native escape attempt unavailable')
        self._seq(msg)
        if (not integer(msg.get('input_id'),attempt['input_id'],attempt['input_id']) or
                not integer(msg.get('host_actor'),attempt['actor'],attempt['actor']) or
                msg.get('native_escape') is not True or not self._owner_alive() or
                self.observed.actor_dead(attempt['actor']) or self.observed.actor_death_seq.get(attempt['actor'],0)>attempt['seq']):
            raise CommandError('reverse native escape proof mismatch')
        if not msg['success']:
            if any(k in msg for k in ('stats','bag','character')):raise CommandError('failed escape cannot settle')
            self.observed.apply(dict(seq=self.observed.seq+1,event='escape_failed',guest_actor=attempt['actor']))
            self.last_escape_failure={'report':copy.deepcopy(report)}
            self.escape_attempt=None;return True
        stats=self._validate_encounter_stats(msg.get('stats'));rows=stats['actors']
        if len(rows)!=1 or rows[0][0]!=self.owner_actor or rows[0][2]<=0:
            raise CommandError('successful escape must retain one living native owner')
        old_stats=self.observed.stats or {};old_enemies=old_stats.get('enemies',[])
        # Keep legacy identity behavior for reviewed single-enemy troop1.
        # New same-ID groups must retain all indexed native members.
        if self.origin and (self.origin[0],self.event_id,self.troop) in self.reviewed_troops:
            same_roster=[row[:2] for row in old_enemies]==[row[:2] for row in stats['enemies']]
        else:same_roster={row[0] for row in old_enemies}=={row[0] for row in stats['enemies']}
        if not same_roster:
            raise CommandError('native escape cannot change enemy roster')
        part={'bag':validate_bag(msg.get('bag')),'character':validate_character(msg.get('character'))}
        self._no_reward(part,p['character'],self._current_host_bag())
        result=dict(type='reverse_escape_result',lease_id=self.lease_id,offer_id=p['id'],
                    observation_seq=self.observed.seq+2,input_id=attempt['input_id'],result=1,participant_slot=1,**part)
        bounded=dict(result,request_id='X'*32)
        if len(json.dumps(bounded,separators=(',',':'),ensure_ascii=False).encode())+1>MAX_FRAME:
            raise CommandError('reverse escape result exceeds bounded frame')
        # Validate both observation changes on a private copy before exposing
        # detached roster or host escrow result.
        obs=copy.deepcopy(self.observed)
        obs.apply(dict(seq=obs.seq+1,event='leave',guest_actor=attempt['actor']))
        obs.apply(dict(seq=obs.seq+1,event='stats',stats=stats))
        self.observed=obs;self.escape={'result':result,'report':copy.deepcopy(report)}
        self.escape_attempt=None;self.phase='escape_committed';self.input.cancel()
        return True
    def escape_ack(self,slot,msg,session):
        if not self.parity_enabled or slot!=1:raise CommandError('only host acknowledges own native escape')
        self.sync(session)
        old=self.last_escape
        keys=('lease_id','offer_id','observation_seq','input_id')
        if old and all(integer(msg.get(k),old[k],old[k]) for k in keys):return False
        p=self._offer(msg,session)
        if self.phase!='escape_committed' or not self.escape:raise CommandError('reverse native escape result unavailable')
        result=self.escape['result']
        if any(not integer(msg.get(k),result[k],result[k]) for k in keys):
            raise CommandError('stale reverse native escape acknowledgement')
        self.last_escape={k:result[k] for k in keys}
        self.last_offer={'id':p['id'],'outcome':'escaped'}
        self.escape=None;self.offer=None
        lease=self._eligible(session)
        self.phase='watching' if lease and lease['id']==self.lease_id and self.observed.state=='active' else 'escape_retired'
        return True
    def parity_status(self,session):
        self.sync(session)
        t=self.settlement or {}
        value={'type':'reverse_parity_status','enabled':self.parity_enabled,'lease_id':self.lease_id,
               'offer_id':self.offer['id'] if self.offer else 0,'settlement_result':t.get('result',-1),
               'defeat_proof_seq':t.get('defeat_proof_seq',0),'escape_attempt':copy.deepcopy(self.escape_attempt),
               'escape_result':None,'last_escape':copy.deepcopy(self.last_escape)}
        if self.escape:
            value['escape_result']={k:v for k,v in self.escape['result'].items() if k not in ('bag','character')}
        return value
    def _settlement_proof(self,msg,session,committed=False):
        self._offer(msg,session);self._seq(msg)
        t=self.settlement
        if not t or self.phase not in (('committed','retired') if committed else ('settlement_required','committed','retired')):
            raise CommandError('reverse victory proof unavailable')
        if not integer(msg.get('observation_seq'),t['ended_seq'],t['ended_seq']):
            raise CommandError('stale reverse settlement observation')
        suffix='final_' if committed else ''
        for key in ('bag_revision','character_revision'):
            if not integer(msg.get(key),t[suffix+key],t[suffix+key]):
                raise CommandError('stale reverse settlement revisions')
        return t
    def _part(self,msg,baseline,baseline_bag,participant,t):
        bag=validate_bag(msg.get('bag'));char=validate_character(msg.get('character'))
        if (char['hp']<=0 or any(char[k]!=baseline[k] for k in ('template','class_id','equips')) or
                char['level']<baseline['level'] or char['exp']<baseline['exp']):
            raise CommandError('reverse victory changed identity, equipment or living progression')
        if t['result']==2:self._no_reward({'bag':bag,'character':char},baseline,baseline_bag,death=True)
        frame={'type':'reverse_result_host' if participant==1 else 'reverse_result_guest',
               'lease_id':self.lease_id,'offer_id':self.offer['id'],'observation_seq':t['ended_seq'],
               'result':t['result'],'participant_slot':participant,'bag_revision':t['bag_revision']+1,
               'character_revision':t['character_revision']+1,'bag':bag,'character':char,'request_id':'X'*32}
        if len(json.dumps(frame,separators=(',',':'),ensure_ascii=False).encode())+1>MAX_FRAME:
            raise CommandError('reverse result exceeds one bounded frame')
        return {'bag':bag,'character':char}
    def settle_part(self,slot,msg,session):
        t=self._settlement_proof(msg,session)
        if t.get('partial') or t.get('host_only'):raise CommandError('special reverse native outcome owns typed settlement')
        participant=1 if msg['type']=='reverse_settle_host' else 2
        if slot!=(participant if t['result']==2 else 2) or not integer(msg.get('result'),t['result'],t['result']):
            raise CommandError('wrong native settlement authority or result')
        if t['result']==2 and (msg.get('native_recovery') is not True or not integer(msg.get('native_common_event'),11,11)):
            raise CommandError('each defeated actual player must attest native common event 11 recovery')
        # The baseline guest identity must survive commit too, so validate
        # replay against the original immutable typed profile.
        baseline=self.offer['character'] if participant==1 else t.get('guest_baseline',session.guest_character.value)
        baseline_bag=self._current_host_bag() if participant==1 else t.get('guest_baseline_bag',session.guest_bag.bag)
        part=self._part(msg,baseline,baseline_bag,participant,t)
        existing=t['parts'].get(participant)
        if existing is not None:
            if existing!=part:raise CommandError('conflicting reverse result replay')
            return False
        if self.phase!='settlement_required':raise CommandError('reverse result already committed')
        lease=session.solo.current()
        if (session.online()!={1,2} or not lease or lease['phase']!='active' or lease['id']!=self.lease_id or
                session.guest_bag.revision!=t['bag_revision'] or session.guest_character.revision!=t['character_revision'] or
                session.progress.revision!=self.offer['world_revision'] or session.progress.values.get(session.solo.flag()) is True or
                any(t[k]>=2**53-1 for k in ('bag_revision','character_revision'))):
            raise CommandError('reverse baseline changed or peers unavailable')
        if not t['parts']:
            t['guest_baseline']=copy.deepcopy(session.guest_character.value)
            t['guest_baseline_bag']=copy.deepcopy(session.guest_bag.bag)
            t['parts'][participant]=part
            return True
        parts=dict(t['parts']);parts[participant]=part
        # Existing solo.finish validates all guest fields and persists only
        # the encounter flag before mutating guest state. No host result is
        # visible and no second part staged until that atomic step succeeds.
        guest=parts[2]
        try:
            session.solo.finish(2,dict(lease_id=self.lease_id,result=t['result'],**guest),session)
        except OSError as exc:
            raise CommandError('reverse victory durable progress write failed') from exc
        t['parts']=parts;t['final_bag_revision']=session.guest_bag.revision
        t['final_character_revision']=session.guest_character.revision
        self.phase='committed';self.last_offer={'id':self.offer['id'],'outcome':'committed'}
        return True
    def _owner_near(self,session,position=None):
        p=position if position is not None else session.players[2].pos
        return bool(p and self.origin and p['map_id']==self.origin[0] and abs(p['x']-self.origin[1])+abs(p['y']-self.origin[2])<=5)
    def _owner_stats(self,with_owner,alive=True):
        stats=self.observed.stats or {};rows=stats.get('actors',[])
        expected={self.owner_actor,self._host_actor()} if with_owner else {self._host_actor()}
        if (self.observed.state!='active' or self.observed.stats_seq!=self.observed.seq or len(rows)!=len(expected) or
                {r[0] for r in rows}!=expected or [r[0] for r in rows]!=([self.owner_actor,self._host_actor()] if with_owner else [self._host_actor()]) or
                [r[1] for r in rows]!=list(range(len(expected))) or alive and any(r[2]<=0 for r in rows) or not stats.get('enemies')):
            raise CommandError('fresh native owner transition roster required')
        return copy.deepcopy(stats)
    def _owner_transition_start(self,kind,stats,session,msg):
        if self.owner_generation>=2**53-1:raise CommandError('native owner transition generation exhausted')
        self.owner_generation+=1
        self.owner_transition={'id':self.owner_generation,'kind':kind,'created':self.clock(),
                               'seq':self.observed.seq,'stats':stats,'pos':copy.deepcopy(session.players[2].pos),
                               'intent':copy.deepcopy(self._transition_report(msg))}
    def owner_escape_intent(self,slot,msg,session):
        self._offer(msg,session);self._seq(msg)
        t=self.owner_transition
        if slot==2 and self.owner_escape_enabled and self.phase=='owner_escape_reserved' and t and t['kind']=='escape' and t['intent']==self._transition_report(msg):return False
        if (not self.owner_escape_enabled or slot!=2 or self.phase!='joined' or session.online()!={1,2} or
                self.input.pending or self.item_attempt is not None or self.escape_attempt is not None or self.partial_proof is not None or self.owner_transition or
                self.owner_departure or not session.players[2].position_confirmed or not self._owner_near(session) or
                not integer(msg.get('owner_actor'),self.owner_actor,self.owner_actor) or
                any(msg.get(k) is not True for k in ('native_input','safe_boundary','can_escape'))):
            raise CommandError('native owner escape intent unavailable')
        stats=self._owner_stats(True)
        if all(r[2]==0 for r in stats['enemies']):raise CommandError('native battle already won')
        self._owner_transition_start('escape',stats,session,msg)
        self.phase='owner_escape_reserved'
        return True
    @staticmethod
    def _transition_report(msg):
        return {k:v for k,v in msg.items() if k!='request_id'}
    def _owner_report_replay(self,msg):
        old=self.last_owner_transition
        if old and old.get('report')==self._transition_report(msg):return False
        raise CommandError('stale or conflicting native owner transition')
    def _owner_transition_check(self,slot,msg,session,kind,phase):
        self._offer(msg,session)
        if not self.owner_escape_enabled or slot!=2 or self.item_attempt is not None:raise CommandError('native owner transition authority unavailable')
        t=self.owner_transition
        if not t or self.phase!=phase or t['kind']!=kind:
            return None
        self._seq(msg)
        if (session.online()!={1,2} or not integer(msg.get('transition_id'),t['id'],t['id']) or
                not integer(msg.get('owner_actor'),self.owner_actor,self.owner_actor) or
                self.observed.seq!=t['seq'] or not session.players[2].pos or not t['pos'] or
                any(session.players[2].pos[k]!=t['pos'][k] for k in ('map_id','x','y'))):
            raise CommandError('native owner transition generation changed')
        return t
    def _same_host_enemies(self,before,after,host_index):
        old=next((r for r in before['actors'] if r[0]==self._host_actor()),None)
        new=next((r for r in after['actors'] if r[0]==self._host_actor()),None)
        return bool(old and new and new[1]==host_index and old[2:]==new[2:] and before['enemies']==after['enemies'])
    def _owner_transition_done(self,t,msg,outcome):
        self.last_owner_transition={'id':t['id'],'kind':t['kind'],'outcome':outcome,'report':copy.deepcopy(self._transition_report(msg))}
        self.owner_transition=None
    def owner_escape_report(self,slot,msg,session):
        t=self._owner_transition_check(slot,msg,session,'escape','owner_escape_reserved')
        if t is None:return self._owner_report_replay(msg)
        if type(msg.get('success')) is not bool or msg.get('native_escape') is not True:
            raise CommandError('native owner escape result proof required')
        stats=self._validate_encounter_stats(msg.get('stats'));rows=stats['actors'];success=msg['success']
        expected={self._host_actor()} if success else {self.owner_actor,self._host_actor()}
        if (len(rows)!=len(expected) or {r[0] for r in rows}!=expected or any(r[2]<=0 for r in rows) or
                not self._same_host_enemies(t['stats'],stats,0 if success else 1)):
            raise CommandError('native owner escape changed host or enemy roster/HP/AP')
        obs=copy.deepcopy(self.observed)
        if success:
            state={'bag':validate_bag(msg.get('bag')),'character':validate_character(msg.get('character'))}
            self._no_reward(state,session.guest_character.value,session.guest_bag.bag)
            owner=next(r for r in t['stats']['actors'] if r[0]==self.owner_actor)
            if state['character']['hp']!=owner[2] or state['character']['mp']!=owner[4]:
                raise CommandError('owner escape HP/MP differs from pre-roll native actor')
            obs.apply(dict(seq=obs.seq+1,event='host_leave'))
            obs.apply(dict(seq=obs.seq+1,event='stats',stats=stats))
            self.owner_departure={'id':t['id'],'state':state,'outside_seen':False,
                                  'position_seq':(session.players[2].pos or {}).get('seq',0)}
            self.phase='owner_departed'
        else:
            if any(k in msg for k in ('bag','character')):raise CommandError('failed owner escape cannot stage state')
            if next(r for r in rows if r[0]==self.owner_actor)[1]!=0:
                raise CommandError('owner actor index changed on failed escape')
            obs.apply(dict(seq=obs.seq+1,event='stats',stats=stats))
            self.phase='joined'
        self.observed=obs;self._owner_transition_done(t,msg,'escaped' if success else 'failed')
        return True
    def owner_position_allowed(self,slot,pos,session):
        if not self.owner_escape_enabled or slot!=2:return True
        self.sync(session)
        if self.phase in ('owner_escape_reserved','owner_rejoin_permitted') or self.phase=='held' and self.owner_transition:
            current=session.players[2].pos
            return bool(current and all(pos[k]==current[k] for k in ('map_id','x','y')))
        if self.owner_departure and self.phase!='retired':
            return bool(self.origin and pos['map_id']==self.origin[0])
        return True
    def owner_position_changed(self,slot,pos,session):
        if not self.owner_escape_enabled or slot!=2 or self.phase!='owner_departed' or not self.owner_departure:return
        d=self.owner_departure
        if pos['map_id']!=self.origin[0] or pos['seq']<=d['position_seq']:return
        d['position_seq']=pos['seq']
        if not self._owner_near(session,pos):d['outside_seen']=True
    def owner_rejoin_prepare(self,slot,msg,session):
        self._offer(msg,session);self._seq(msg)
        d=self.owner_departure;pos=session.players[2].pos;t=self.owner_transition
        if slot==2 and self.owner_escape_enabled and self.phase=='owner_rejoin_permitted' and t and t['kind']=='rejoin' and t['intent']==self._transition_report(msg):return False
        if (not self.owner_escape_enabled or slot!=2 or self.phase!='owner_departed' or session.online()!={1,2} or
                not d or not d['outside_seen'] or not session.players[2].position_confirmed or
                not self._owner_near(session) or not pos or pos.get('seq',0)!=d['position_seq'] or
                not integer(msg.get('departure_id'),d['id'],d['id']) or not integer(msg.get('owner_actor'),self.owner_actor,self.owner_actor) or
                self.input.pending or self.item_attempt is not None or self.escape_attempt is not None or self.owner_transition or self.owner_victory_proof or self.owner_terminal_proof or msg.get('safe_boundary') is not True):
            raise CommandError('native owner rejoin requires actual outside then nearby movement')
        state={'bag':validate_bag(msg.get('bag')),'character':validate_character(msg.get('character'))}
        if state!=d['state']:raise CommandError('departed owner state changed while walking')
        stats=self._owner_stats(False)
        if all(r[2]==0 for r in stats['enemies']):raise CommandError('native battle already won')
        self._owner_transition_start('rejoin',stats,session,msg)
        self.phase='owner_rejoin_permitted'
        return True
    def owner_rejoin_applied(self,slot,msg,session):
        t=self._owner_transition_check(slot,msg,session,'rejoin','owner_rejoin_permitted')
        if t is None:return self._owner_report_replay(msg)
        d=self.owner_departure
        if not d or not integer(msg.get('departure_id'),d['id'],d['id']) or msg.get('native_applied') is not True or not self._owner_near(session):
            raise CommandError('native owner rejoin proof required')
        stats=self._validate_encounter_stats(msg.get('stats'));rows=stats['actors']
        owner=next((r for r in rows if r[0]==self.owner_actor),None)
        if (len(rows)!=2 or {r[0] for r in rows}!={self.owner_actor,self._host_actor()} or any(r[2]<=0 for r in rows) or
                not owner or owner[1]!=0 or owner[2]!=d['state']['character']['hp'] or owner[4]!=d['state']['character']['mp'] or
                not self._same_host_enemies(t['stats'],stats,1)):
            raise CommandError('native owner rejoin changed host/enemy/owner state')
        obs=copy.deepcopy(self.observed)
        obs.apply(dict(seq=obs.seq+1,event='host_join'))
        obs.apply(dict(seq=obs.seq+1,event='stats',stats=stats))
        self.observed=obs;self.owner_departure=None;self.phase='joined'
        self._owner_transition_done(t,msg,'rejoined')
        return True
    def capture_host_only_proof(self,msg):
        d=self.owner_departure
        if (not self.owner_escape_enabled or self.phase!='owner_departed' or not d or self.owner_transition or self.item_attempt is not None or
                self.owner_victory_proof or self.owner_terminal_proof or self.escape_attempt or not integer(msg.get('seq'),self.observed.seq+1,self.observed.seq+1) or
                not integer(msg.get('seq'),1,2**53-1) or not integer(msg.get('departure_id'),d['id'],d['id']) or
                not integer(msg.get('host_actor'),self._host_actor(),self._host_actor()) or
                msg.get('native_victory') is not True or not integer(msg.get('native_event'),self.event_id,self.event_id)):
            raise CommandError('host-only native victory proof unavailable')
        stats=self._owner_stats(False)
        if any(r[2]!=0 for r in stats['enemies']):raise CommandError('host-only native victory requires defeated enemies')
        self.observed.seq=msg['seq'];self.owner_victory_proof={'proof_seq':msg['seq'],'departure_id':d['id']}
        self.input.cancel()
        return True
    def capture_host_only_defeat(self,msg):
        d=self.owner_departure
        if (not self.owner_terminal_enabled or self.phase!='owner_departed' or not d or self.owner_transition or
                self.item_attempt or self.escape_attempt or self.owner_victory_proof or self.owner_terminal_proof or
                not integer(msg.get('seq'),self.observed.seq+1,self.observed.seq+1) or
                not integer(msg.get('seq'),1,2**53-1) or not integer(msg.get('departure_id'),d['id'],d['id']) or
                not integer(msg.get('host_actor'),self._host_actor(),self._host_actor()) or
                msg.get('native_death') is not True or not integer(msg.get('native_event'),self.event_id,self.event_id)):
            raise CommandError('host-only native defeat proof unavailable')
        stats=self._owner_stats(False,alive=False)
        if stats['actors'][0][2]!=0 or all(r[2]==0 for r in stats['enemies']):
            raise CommandError('host-only native defeat requires exact dead host and surviving enemy')
        self.observed.seq=msg['seq']
        self.owner_terminal_proof={'result':2,'proof_seq':msg['seq'],'departure_id':d['id'],'stats':stats}
        self.input.cancel()
        return True
    def host_only_escape_report(self,slot,msg,session):
        self._offer(msg,session)
        if not self.owner_terminal_enabled or slot!=2:raise CommandError('host-only native escape unavailable')
        report=self._transition_report(msg)
        prior=self.last_host_only_escape
        if prior and prior['report']==report:return False
        d=self.owner_departure;a=self.escape_attempt
        if (self.phase!='owner_departed' or session.online()!={1,2} or not d or not a or not a.get('host_only') or
                self.owner_transition or self.owner_terminal_proof or self.item_attempt or type(msg.get('success')) is not bool or
                msg.get('native_escape') is not True or msg.get('native_abort') is not msg['success'] or
                any(k in msg for k in ('bag','character')) or
                not integer(msg.get('departure_id'),d['id'],d['id']) or not integer(msg.get('input_id'),a['input_id'],a['input_id']) or
                not integer(msg.get('host_actor'),a['actor'],a['actor']) or self.observed.seq!=a['seq']):
            raise CommandError('host-only native escape proof mismatch')
        self._seq(msg)
        stats=self._validate_encounter_stats(msg.get('stats'));rows=stats['actors'];before=a['stats'];old=before['actors'][0]
        if (len(rows)!=1 or rows[0][0:6]!=old[0:6] or rows[0][2]<=0 or stats['enemies']!=before['enemies']):
            raise CommandError('host-only escape changed native HP/MP or enemy roster')
        obs=copy.deepcopy(self.observed)
        obs.apply(dict(seq=obs.seq+1,event='stats',stats=stats))
        self.observed=obs;self.escape_attempt=None
        self.last_host_only_escape={'report':copy.deepcopy(report),'proof_seq':obs.seq,'success':msg['success'],'input_id':a['input_id'],'departure_id':d['id']}
        if msg['success']:
            self.owner_terminal_proof={'result':1,'proof_seq':obs.seq,'departure_id':d['id'],'input_id':a['input_id']}
        return True
    def host_only_result(self,slot,msg,session):
        t=self._settlement_proof(msg,session);proof=t.get('host_only')
        participant=1 if msg['type']=='reverse_host_only_finish' else 2
        expected_slot=1 if participant==1 and t['result']==2 else 2
        if (not self.owner_escape_enabled or t['result']!=0 and not self.owner_terminal_enabled or
                slot!=expected_slot or not proof or not integer(msg.get('result'),t['result'],t['result']) or
                not integer(msg.get('proof_seq'),proof['proof_seq'],proof['proof_seq']) or
                not integer(msg.get('departure_id'),proof['departure_id'],proof['departure_id'])):
            raise CommandError('host-only native terminal settlement unavailable')
        if participant==1:
            if t['result']==2 and (msg.get('native_recovery') is not True or not integer(msg.get('native_common_event'),11,11)):
                raise CommandError('dead actual host must attest own native common event 11')
            if t['result']!=2 and any(k in msg for k in ('native_recovery','native_common_event')):
                raise CommandError('living host cannot claim death recovery')
            part=self._part(msg,self.offer['character'],self._current_host_bag(),participant,t)
            if t['result']==1:self._no_reward(part,self.offer['character'],self._current_host_bag())

        else:
            if any(k in msg for k in ('native_recovery','native_common_event')):raise CommandError('departed owner must not recover or receive reward')
            part={'bag':validate_bag(msg.get('bag')),'character':validate_character(msg.get('character'))}
            if part!=t['departed_owner']:raise CommandError('departed owner must remain exact and receive no reward')
            self._part(msg,part['character'],part['bag'],participant,t)
        prior=t['parts'].get(participant)
        if prior is not None:
            if prior!=part:raise CommandError('conflicting host-only result replay')
            return False
        self._partial_baseline_active(t,session)
        if not t['parts']:
            t['parts'][participant]=part
            return True
        final=dict(t['parts']);final[participant]=part
        try:
            session.solo.finish(2,dict(lease_id=self.lease_id,result=t['result'],**final[2]),session)
        except OSError as exc:
            raise CommandError('host-only terminal durable commit failed') from exc
        t['parts']=final;t['final_bag_revision']=session.guest_bag.revision
        t['final_character_revision']=session.guest_character.revision
        self.phase='committed';self.last_offer={'id':self.offer['id'],'outcome':'committed'}
        return True
    def owner_status(self,session):
        self.sync(session)
        d=self.owner_departure or {};t=self.owner_transition or {};last=self.last_owner_transition or {}
        settlement=self.settlement or {};proof=settlement.get('host_only') or {}
        return {'type':'reverse_owner_status','enabled':self.owner_escape_enabled,'lease_id':self.lease_id,
                'offer_id':self.offer['id'] if self.offer else 0,'phase':self.phase,
                'owner_present':self.observed.state!='idle' and not self.observed.host_left,
                'transition_id':t.get('id',0),'transition_kind':t.get('kind','none'),
                'departure_id':d.get('id',0),'outside_seen':d.get('outside_seen',False),'position_seq':d.get('position_seq',0),
                'last_transition_id':last.get('id',0),'last_transition_outcome':last.get('outcome','none'),
                'host_only_proof_seq':proof.get('proof_seq',0),'host_only':bool(proof),
                'terminal_enabled':self.owner_terminal_enabled,'host_only_result':settlement.get('result',-1) if proof else -1,
                'host_only_escape_pending':(self.escape_attempt or {}).get('input_id',0) if (self.escape_attempt or {}).get('host_only') else 0,
                'host_only_escape_last':{k:v for k,v in (self.last_host_only_escape or {}).items() if k!='report'},
                'observation_seq':self.observed.seq,'host_staged':1 in settlement.get('parts',{}),'guest_staged':2 in settlement.get('parts',{})}
    def _partial_transaction(self,msg,session):
        t=self._settlement_proof(msg,session)
        proof=t.get('partial')
        if not self.partial_death_enabled or not proof or not integer(msg.get('proof_seq'),proof['proof_seq'],proof['proof_seq']) or not integer(msg.get('result'),0,0):
            raise CommandError('reverse partial victory proof unavailable')
        return t,proof
    def _partial_baseline_active(self,t,session):
        lease=session.solo.current()
        if (session.online()!={1,2} or self.phase!='settlement_required' or not lease or lease['phase']!='active' or
                lease['id']!=self.lease_id or any(session_revision!=t[key] or t[key]>=2**53-1 for key,session_revision in
                    (('bag_revision',session.guest_bag.revision),('character_revision',session.guest_character.revision))) or
                session.progress.revision!=self.offer['world_revision'] or session.progress.values.get(session.solo.flag()) is True):
            raise CommandError('partial victory baseline changed or peers unavailable')
    def partial_reward(self,slot,msg,session):
        t,proof=self._partial_transaction(msg,session)
        if slot!=2:raise CommandError('only native guest authority stages victory rewards')
        participant=1 if msg['type']=='reverse_partial_reward_host' else 2
        origin=self.offer['character'] if participant==1 else t['guest_baseline']
        origin_bag=self._current_host_bag() if participant==1 else t['guest_baseline_bag']
        part=self._part(msg,origin,origin_bag,participant,t)
        if participant==proof['dead_slot'] and part['character']['hp']!=1:
            raise CommandError('partial death intermediate must match native post-end 1 HP')
        frame=dict(type='reverse_partial_reward_result',lease_id=self.lease_id,offer_id=self.offer['id'],
                   observation_seq=t['ended_seq'],proof_seq=proof['proof_seq'],participant_slot=participant,
                   bag_revision=t['bag_revision'],character_revision=t['character_revision'],**part,request_id='X'*32)
        if len(json.dumps(frame,separators=(',',':'),ensure_ascii=False).encode())+1>MAX_FRAME:
            raise CommandError('partial reward exceeds one bounded frame')
        prior=t['reward_parts'].get(participant)
        if prior is not None:
            if prior!=part:raise CommandError('conflicting partial reward replay')
            return False
        self._partial_baseline_active(t,session)
        t['reward_parts'][participant]=part
        return True
    def partial_death_finish(self,slot,msg,session):
        t,proof=self._partial_transaction(msg,session)
        if (slot!=proof['dead_slot'] or msg.get('native_recovery') is not True or
                not integer(msg.get('native_common_event'),11,11) or set(t['reward_parts'])!={1,2}):
            raise CommandError('only dead actual player may recover after both victory rewards staged')
        intermediate=t['reward_parts'][slot]
        part={'bag':validate_bag(msg.get('bag')),'character':validate_character(msg.get('character'))}
        self._no_reward(part,intermediate['character'],intermediate['bag'],death=True)
        prior=t['death_part']
        if prior is not None:
            if prior!=part:raise CommandError('conflicting partial native death replay')
            return False
        self._partial_baseline_active(t,session)
        # Validate final frame bound without changing the postreward baseline.
        self._part(msg,intermediate['character'],intermediate['bag'],slot,t)
        final=dict(t['reward_parts']);final[slot]=part
        try:
            session.solo.finish(2,dict(lease_id=self.lease_id,result=0,**final[2]),session)
        except OSError as exc:
            raise CommandError('partial victory durable progress write failed') from exc
        t['death_part']=part;t['parts']=final
        t['final_bag_revision']=session.guest_bag.revision;t['final_character_revision']=session.guest_character.revision
        self.phase='committed';self.last_offer={'id':self.offer['id'],'outcome':'committed'}
        return True
    def partial_status(self,session):
        self.sync(session)
        t=self.settlement or {};proof=t.get('partial') or {};reward=t.get('reward_parts',{})
        final=self.phase in ('committed','retired')
        return {'type':'reverse_partial_status','enabled':self.partial_death_enabled,'lease_id':self.lease_id,
                'offer_id':self.offer['id'] if self.offer else 0,'observation_seq':t.get('ended_seq',0) if proof else 0,
                'phase':self.phase,'dead_slot':proof.get('dead_slot',0),'dead_actor':proof.get('dead_actor',0),
                'proof_seq':proof.get('proof_seq',0),'host_reward_staged':1 in reward,'guest_reward_staged':2 in reward,
                'death_staged':t.get('death_part') is not None,
                'bag_revision':t.get('final_bag_revision' if final else 'bag_revision',0) if proof else 0,
                'character_revision':t.get('final_character_revision' if final else 'character_revision',0) if proof else 0}
    def partial_reward_result(self,slot,msg,session):
        self._offer(msg,session)
        t=self.settlement or {};proof=t.get('partial')
        if (not self.partial_death_enabled or not proof or slot!=proof['dead_slot'] or
                not integer(msg.get('participant_slot'),slot,slot) or self.phase!='settlement_required' or
                set(t['reward_parts'])!={1,2} or not integer(msg.get('observation_seq'),t['ended_seq'],t['ended_seq']) or
                not integer(msg.get('proof_seq'),proof['proof_seq'],proof['proof_seq'])):
            raise CommandError('partial reward intermediate is available only to exact dead actual player')
        return dict(type='reverse_partial_reward_result',lease_id=self.lease_id,offer_id=self.offer['id'],
                    observation_seq=t['ended_seq'],proof_seq=proof['proof_seq'],participant_slot=slot,
                    bag_revision=t['bag_revision'],character_revision=t['character_revision'],
                    **copy.deepcopy(t['reward_parts'][slot]))
    def settle_ack(self,slot,msg,session):
        if slot not in (1,2):raise CommandError('reverse acknowledgement participant unavailable')
        t=self._settlement_proof(msg,session,committed=True)
        if slot in t['acks']:return False
        if self.phase!='committed':raise CommandError('reverse result already retired')
        lease=session.solo.current()
        if (not lease or lease['phase']!='finished' or lease['id']!=self.lease_id or
                lease['bag_revision']!=t['final_bag_revision'] or lease['character_revision']!=t['final_character_revision']):
            raise CommandError('reverse committed lease changed')
        if len(t['acks'])==1:
            session.solo.ack(1,{'lease_id':self.lease_id})
            self.phase='retired';self.last_offer={'id':self.offer['id'],'outcome':'retired'}
        t['acks'].add(slot)
        return True
    def settlement_status(self,session):
        self.sync(session)
        t=self.settlement or {};p=self.offer or {};committed=self.phase in ('committed','retired')
        return {'type':'reverse_settlement_status','lease_id':self.lease_id,'offer_id':p.get('id',0),
                'observation_seq':t.get('ended_seq',0),'phase':self.phase,
                'host_staged':1 in t.get('parts',{}),'guest_staged':2 in t.get('parts',{}),
                'host_ack':1 in t.get('acks',()),'guest_ack':2 in t.get('acks',()),
                'bag_revision':t.get('final_bag_revision' if committed else 'bag_revision',0),
                'character_revision':t.get('final_character_revision' if committed else 'character_revision',0)}
    def result(self,kind,msg,session):
        self._offer(msg,session);t=self.settlement
        if self.phase!='committed' or not t:raise CommandError('reverse committed result unavailable')
        if 'observation_seq' in msg and not integer(msg['observation_seq'],t['ended_seq'],t['ended_seq']):
            raise CommandError('stale reverse result observation')
        participant=1 if kind=='reverse_result_host' else 2
        return dict(type=kind,lease_id=self.lease_id,offer_id=self.offer['id'],observation_seq=t['ended_seq'],
                    result=t['result'],participant_slot=participant,bag_revision=t['final_bag_revision'],
                    character_revision=t['final_character_revision'],**copy.deepcopy(t['parts'][participant]))
    def command(self,slot,msg,session):
        kind=msg['type']
        if kind=='reverse_host_only_escape_report':return self.host_only_escape_report(slot,msg,session)
        if kind=='reverse_owner_escape_intent':return self.owner_escape_intent(slot,msg,session)
        if kind=='reverse_owner_escape_report':return self.owner_escape_report(slot,msg,session)
        if kind=='reverse_owner_rejoin_prepare':return self.owner_rejoin_prepare(slot,msg,session)
        if kind=='reverse_owner_rejoin_applied':return self.owner_rejoin_applied(slot,msg,session)
        if kind in ('reverse_host_only_owner_confirm','reverse_host_only_finish'):return self.host_only_result(slot,msg,session)
        if kind in ('reverse_partial_reward_host','reverse_partial_reward_guest'):return self.partial_reward(slot,msg,session)
        if kind=='reverse_partial_death_finish':return self.partial_death_finish(slot,msg,session)
        if kind=='reverse_item_used':return self.item_used(slot,msg,session)
        if kind=='reverse_escape_report':return self.escape_report(slot,msg,session)
        if kind=='reverse_escape_ack':return self.escape_ack(slot,msg,session)
        if kind in ('reverse_settle_host','reverse_settle_guest'):return self.settle_part(slot,msg,session)
        if kind=='reverse_settle_ack':return self.settle_ack(slot,msg,session)
        if kind=='reverse_observe':return self.observe(slot,msg,session)
        if kind=='reverse_offer':return self.offer_host(slot,msg,session)
        if kind=='reverse_offer_bag':return self.offer_bag(slot,msg,session)
        if kind=='reverse_cancel_offer':return self.cancel_offer(slot,msg,session)
        if kind=='reverse_ready':return self.ready(slot,msg,session)
        if kind=='reverse_join_applied':return self.join_applied(slot,msg,session)
        return self.input_command(slot,msg,session)
    def status(self,session):
        self.sync(session)
        p=self.offer or {};last=self.last_offer or {}
        origin=list(self.origin) if self.origin else [0,0,0]
        return {'type':'reverse_status','lease_id':self.lease_id,'phase':self.phase,
                'offer_id':p.get('id',0),'authority_slot':2,'controller_slot':1,
                'owner_actor':self.owner_actor,'host_actor':p.get('host_actor',0),
                'origin':origin,'event_id':self.event_id,'troop':self.troop,
                'observation_seq':self.observed.seq,'bag_ready':p.get('bag') is not None,
                'paused':(2 not in session.online()) if self.phase=='escape_committed' else (session.online()!={1,2} or self.phase=='held'),
                'last_offer_id':last.get('id',0),'last_outcome':last.get('outcome','none')}
    def query(self,slot,msg,session):
        if type(slot) is not int or slot not in (1,2):raise CommandError('reverse query requires authenticated peer')
        kind=msg['type']
        if kind=='reverse_owner_status':
            status=self.owner_status(session)
            if any(k in msg and not integer(msg[k],status[k],status[k]) for k in ('lease_id','offer_id','observation_seq')):
                raise CommandError('stale reverse owner status')
            return status
        if kind=='reverse_partial_status':
            status=self.partial_status(session)
            if any(k in msg and not integer(msg[k],status[k],status[k]) for k in ('lease_id','offer_id','observation_seq','proof_seq')):
                raise CommandError('stale reverse partial status')
            return status
        if kind=='reverse_partial_reward_result':return self.partial_reward_result(slot,msg,session)
        if kind=='reverse_item_status':
            if not self.item1_enabled:raise CommandError('native item ledger unavailable')
            p=self._offer(msg,session);pending=self.item_attempt or {};last=self.last_item_used or {}
            return dict(type=kind,lease_id=self.lease_id,offer_id=p['id'],observation_seq=self.observed.seq,item_revision=self.item_revision,
                        pending_input_id=pending.get('input_id',0),last_input_id=last.get('input_id',0),last_action_seq=last.get('action_seq',0))
        if kind=='reverse_current_bag':
            if not self.item1_enabled:raise CommandError('native item ledger unavailable')
            p=self._offer(msg,session)
            return dict(type=kind,lease_id=self.lease_id,offer_id=p['id'],item_revision=self.item_revision,bag=copy.deepcopy(self._current_host_bag()))
        if kind=='reverse_parity_status':return self.parity_status(session)
        if kind=='reverse_escape_result':
            self._offer(msg,session)
            if self.phase!='escape_committed' or not self.escape:raise CommandError('reverse escape result unavailable')
            result=self.escape['result']
            if not all(integer(msg.get(k),result[k],result[k]) for k in ('observation_seq','input_id')):
                raise CommandError('stale reverse escape result')
            return copy.deepcopy(result)
        if kind=='reverse_settlement_status':
            status=self.settlement_status(session)
            if any(k in msg and not integer(msg[k],status[k],status[k]) for k in ('lease_id','offer_id','observation_seq')):
                raise CommandError('stale reverse settlement status')
            return status
        if kind in ('reverse_result_host','reverse_result_guest'):return self.result(kind,msg,session)
        if kind=='reverse_status':
            if 'lease_id' in msg:self._lease(msg,session)
            return self.status(session)
        self._lease(msg,session)
        if kind=='reverse_observation':
            # Guest is logical authority slot1 only inside the reused
            # validator. Externally host_actor is always the remote clone.
            online={3-i for i in session.online()}
            value=self.observed.snapshot(online)
            if 'guest_actor' in value:value['host_actor']=value.pop('guest_actor')
            if self.phase=='held':value['paused']=True
            return {'type':kind,'lease_id':self.lease_id,'offer_id':self.offer['id'] if self.offer else 0,'observation':value}
        p=self._offer(msg,session)
        common={'type':kind,'lease_id':self.lease_id,'offer_id':p['id']}
        if kind=='reverse_bag_status':return dict(common,bag=copy.deepcopy(p['bag']))
        if kind=='reverse_character_status':return dict(common,character=copy.deepcopy(p['character']),fidelity=copy.deepcopy(p['fidelity']))
        if kind=='reverse_options':
            self._seq(msg)
            if self.phase not in ('joined','owner_departed'):raise CommandError('reverse options unavailable')
            result=self.input.page(msg)
            return dict(result,**common,observation_seq=self.observed.seq)
        if kind=='reverse_input':
            value=self.input.snapshot(session.online()) if self.phase in ('joined','owner_departed') else None
            return dict(common,observation_seq=self.observed.seq,input=value)
        raise CommandError('unknown reverse query')
