"""Host-authoritative observation of real-engine ATB events.
This mirrors reported events only; it does not calculate damage or control the game.
"""
from collections import deque
from gameplay import CommandError
from protocol import integer
from battle_stats import validate_stats,validate_icons

MAX_HISTORY=8
# Only the two original map encounters containing troop4's exact native
# enemy5<->7 turn-ending transformation are eligible for a transform lane.
HOST_TRANSFORM_CONTEXTS=frozenset({(51,16,4),(53,19,4)})
HOST_TRANSFORM_IDS=frozenset({5,7})

class BattleObservation:
    def __init__(self):
        self.seq=0
        self.state='idle'
        self.troop=0
        self.result=-1
        self.actions=deque(maxlen=MAX_HISTORY)
        self.stats=None
        self.icons=None
        self.stats_seq=0
        self.defeat_proof=None
        self.actor_death_seq={}
        self.location=None
        self.guest_actor=0
        self.escape_result=None
        self.host_left=False
        self.bgm=None
        self.transform_event=None
        self.transform_enemy_id=None
        self.enemy_roster_seq=0
        self.transform_start_seq=0

    def transform_stats_ready(self):
        if self.transform_event is None:return True
        return bool(self.stats is not None and self.stats_seq>=self.enemy_roster_seq and
                    [(row[0],row[1]) for row in self.stats['enemies']]==[(self.transform_enemy_id,0)])

    def transform_snapshot(self):
        if self.transform_event is None:return None
        return {'event_id':self.transform_event,'battle_seq':self.transform_start_seq,'seq':self.enemy_roster_seq,
                'index':0,'enemy_id':self.transform_enemy_id}

    def apply(self,msg):
        seq=msg.get('seq')
        if not integer(seq,1,2**53-1) or seq!=self.seq+1:
            raise CommandError('battle observation sequence mismatch')
        event=msg.get('event')
        if event=='start':
            if self.state=='active' or not integer(msg.get('troop'),1,999999):
                raise CommandError('invalid observed battle start')
            location=msg.get('location')
            actor=msg.get('guest_actor',0)
            if location is not None and (not isinstance(location,list) or len(location)!=3 or not integer(location[0],1,999999) or any(not integer(v,0,99999) for v in location[1:]) or not integer(actor,0,999999)):
                raise CommandError('invalid battle location or guest')
            if location is None and actor!=0:raise CommandError('guest requires battle location')
            absent=msg.get('host_left',False)
            if type(absent) is not bool or absent and (location is None or actor==0):raise CommandError('invalid initial host participation')
            transform_event=msg.get('transform_event')
            if 'transform_event' in msg and (location is None or not integer(transform_event,1,999999) or
                    (location[0],transform_event,msg['troop']) not in HOST_TRANSFORM_CONTEXTS):
                raise CommandError('unreviewed host transform encounter')
            self.transform_event=transform_event
            self.transform_enemy_id=5 if transform_event is not None else None
            self.enemy_roster_seq=seq if transform_event is not None else 0
            self.transform_start_seq=self.enemy_roster_seq
            self.location=list(location) if location is not None else None
            self.guest_actor=actor
            self.escape_result=None
            self.host_left=absent
            self.bgm=None
            self.state='active'
            self.troop=msg['troop']
            self.result=-1
            self.actions.clear()
            self.stats=None
            self.icons=None
            self.stats_seq=0
            self.defeat_proof=None
            self.actor_death_seq.clear()
        elif event=='join':
            actor=msg.get('guest_actor')
            if self.state!='active' or self.location is None or self.guest_actor or not integer(actor,1,999999):raise CommandError('invalid guest battle join')
            self.guest_actor=actor
            self.defeat_proof=None
        elif event=='audio':
            name,volume,pitch=msg.get('name'),msg.get('volume'),msg.get('pitch')
            if self.state!='active' or not isinstance(name,str) or len(name.encode('utf-8'))>40 or (name and not name.isprintable()) or any(x in name for x in ('/',chr(92),':','..',chr(34))) or not integer(volume,0,100) or not integer(pitch,50,150):
                raise CommandError('invalid local battle audio cue')
            self.bgm=[name,volume,pitch]
        elif event=='host_join':
            if self.state!='active' or self.location is None or not self.guest_actor or not self.host_left:raise CommandError('invalid host join')
            self.host_left=False
            self.defeat_proof=None
        elif event=='host_leave':
            if self.state!='active' or self.location is None or not self.guest_actor or self.host_left:raise CommandError('invalid host escape')
            self.host_left=True
            self.defeat_proof=None
        elif event in ('leave','escape_failed'):
            actor=msg.get('guest_actor')
            if self.state!='active' or self.location is None or not integer(actor,1,999999) or self.guest_actor!=actor:raise CommandError('guest is not participating')
            self.escape_result=[seq,actor,event=='leave']
            if event=='leave':self.guest_actor=0
            self.defeat_proof=None
        elif event=='action':
            if self.state!='active' or msg.get('side') not in ('actor','enemy'):
                raise CommandError('invalid observed action')
            if not integer(msg.get('subject'),0,999999) or not integer(msg.get('item'),1,999999):
                raise CommandError('invalid observed actor or item')
            self.actions.append({'seq':seq,'side':msg['side'],'subject':msg['subject'],'item':msg['item']})
            self.defeat_proof=None
        elif event=='transform':
            index,before,after=(msg.get(k) for k in ('index','from_enemy','to_enemy'))
            if (self.state!='active' or self.transform_event is None or self.location is None or
                    (self.location[0],self.transform_event,self.troop) not in HOST_TRANSFORM_CONTEXTS or
                    not integer(index,0,0) or not integer(before,1,999999) or not integer(after,1,999999) or
                    before!=self.transform_enemy_id or {before,after}!=HOST_TRANSFORM_IDS or
                    not self.transform_stats_ready()):
                raise CommandError('unreviewed or stale enemy transform proof')
            # Only an explicit native transform observation may change the
            # identity. A subsequent exact stats packet is required before
            # any menu opens, including late join and reconnect.
            self.transform_enemy_id=after
            self.enemy_roster_seq=seq
            self.stats=None
            self.icons=None
            self.stats_seq=0
            self.defeat_proof=None
        elif event=='stats':
            if self.state!='active':raise CommandError('battle stats outside active observation')
            stats=validate_stats(msg.get('stats'))
            if self.transform_event is not None and [(row[0],row[1]) for row in stats['enemies']]!=[(self.transform_enemy_id,0)]:
                raise CommandError('host transform stats lack matching native roster proof')
            icons=validate_icons(msg['icons'],stats) if 'icons' in msg else None
            self.stats=stats
            self.icons=icons
            self.stats_seq=seq
            actor_ids={row[0] for row in self.stats['actors']}
            if self.guest_actor:actor_ids.add(self.guest_actor)
            # Bound remembered IDs to the current native roster plus guest.
            self.actor_death_seq={actor:death for actor,death in self.actor_death_seq.items() if actor in actor_ids}
            for row in self.stats['actors']:
                if row[2]==0:self.actor_death_seq[row[0]]=seq
            if self.defeat_proof:
                rows=self.stats['actors']
                # Native process_defeat may auto-revive all actors to 1 HP
                # after proof; any other roster/life change invalidates it.
                if (set(row[0] for row in rows)!=self.defeat_proof['actors'] or
                        len(rows)!=len(self.defeat_proof['actors']) or any(row[2]>1 for row in rows)):
                    self.defeat_proof=None
        elif event=='defeat_proof':
            actor=msg.get('guest_actor')
            rows=(self.stats or {}).get('actors',[])
            ids={row[0] for row in rows}
            if (self.state!='active' or self.location is None or self.host_left or self.defeat_proof is not None or
                    not integer(actor,1,999999) or actor!=self.guest_actor or self.stats_seq!=seq-1 or
                    len(rows)<2 or len(ids)!=len(rows) or actor not in ids or any(row[2]!=0 for row in rows)):
                raise CommandError('shared defeat proof requires fresh all-dead shared native roster')
            self.defeat_proof={'seq':seq,'guest_actor':actor,'actors':ids,'end_seq':None}
        elif event=='end':
            if self.state!='active' or not integer(msg.get('result'),0,2):
                raise CommandError('invalid observed battle result')
            self.state='ended'
            self.result=msg['result']
            if self.defeat_proof:
                if self.result==2 and self.guest_actor==self.defeat_proof['guest_actor'] and not self.host_left:
                    self.defeat_proof['end_seq']=seq
                else:self.defeat_proof=None
        else:
            raise CommandError('unknown observed battle event')
        self.seq=seq
        return True

    def actor_dead(self,actor):
        return bool(self.stats and any(row[0]==actor and row[2]==0 for row in self.stats['actors']))

    def snapshot(self,online):
        value={'seq':self.seq,'state':self.state,'troop':self.troop,'result':self.result,
                'paused':self.state=='active' and 1 not in online,
                'actions':[dict(a) for a in self.actions], 'stats':self.stats}
        if self.state=='active' and self.icons is not None:value['icons']=self.icons
        if self.location is not None:value.update(location=list(self.location),guest_actor=self.guest_actor)
        transform=self.transform_snapshot()
        if transform is not None:value['transform']=transform
        if self.escape_result is not None:value['escape_result']=list(self.escape_result)
        if self.host_left:value['host_left']=True
        if self.bgm is not None:value['bgm']=list(self.bgm)
        if self.defeat_proof:value['defeat_proof']=[self.defeat_proof['seq'],self.defeat_proof['guest_actor']]
        return value

def encode_observation(snapshot,status,player_id):
    if status not in ('connecting','online','offline') or not integer(player_id,0,2):
        raise ValueError('bad observation status')
    obs=(snapshot or {}).get('battle_observation')
    if not obs or status!='online':
        return f'BS2OBS1\t{status}\t{player_id}\t0\tidle\t0\t-1\t0\n'
    if not integer(obs.get('seq'),0,2**53-1) or obs.get('state') not in ('idle','active','ended'):
        raise ValueError('invalid observation header')
    if not integer(obs.get('troop'),0,999999) or not integer(obs.get('result'),-1,2) or type(obs.get('paused')) is not bool:
        raise ValueError('invalid observation metadata')
    rows=[f"BS2OBS1\t{status}\t{player_id}\t{obs['seq']}\t{obs['state']}\t{obs['troop']}\t{obs['result']}\t{int(obs['paused'])}"]
    loc=obs.get('location')
    if loc is not None:
        actor=obs.get('guest_actor')
        if not isinstance(loc,list) or len(loc)!=3 or not integer(loc[0],1,999999) or any(not integer(v,0,99999) for v in loc[1:]) or not integer(actor,0,999999):raise ValueError('bad battle participation')
        rows.append('P\t'+'\t'.join(map(str,loc+[actor])))
    transform=obs.get('transform')
    if transform is not None:
        if (not isinstance(transform,dict) or set(transform)!={'event_id','battle_seq','seq','index','enemy_id'} or
                loc is None or not integer(transform['event_id'],1,999999) or
                (loc[0],transform['event_id'],obs['troop']) not in HOST_TRANSFORM_CONTEXTS or
                not integer(transform['seq'],1,obs['seq']) or
                not integer(transform['battle_seq'],1,transform['seq']) or not integer(transform['index'],0,0) or
                not integer(transform['enemy_id'],1,999999) or transform['enemy_id'] not in HOST_TRANSFORM_IDS):
            raise ValueError('bad native transform marker')
        rows.append('T\t'+'\t'.join(str(transform[k]) for k in ('event_id','battle_seq','seq','index','enemy_id')))
    if obs.get('host_left') is True:rows.append('H\t1')
    proof=obs.get('defeat_proof')
    if proof is not None:
        if (not isinstance(proof,list) or len(proof)!=2 or not integer(proof[0],1,obs['seq']) or
                not integer(proof[1],1,999999) or proof[1]!=obs.get('guest_actor') or obs.get('host_left') or
                (obs['state']!='active' and not (obs['state']=='ended' and obs['result']==2 and proof[0]<obs['seq']))):
            raise ValueError('bad shared defeat proof')
        rows.append(f'D\t{proof[0]}\t{proof[1]}')
    cue=obs.get('bgm')
    if cue is not None:
        name,volume,pitch=cue
        rows.append(f'M\t{name.encode("utf-8").hex()}\t{volume}\t{pitch}')
    escaped=obs.get('escape_result')
    if escaped is not None:
        if not isinstance(escaped,list) or len(escaped)!=3 or not integer(escaped[0],1,obs['seq']) or not integer(escaped[1],1,999999) or type(escaped[2]) is not bool:raise ValueError('bad escape result')
        rows.append(f'R\t{escaped[0]}\t{escaped[1]}\t{int(escaped[2])}')
    actions=obs.get('actions')
    if not isinstance(actions,list) or len(actions)>MAX_HISTORY:
        raise ValueError('invalid action history')
    for a in actions:
        if not integer(a.get('seq'),1,obs['seq']) or a.get('side') not in ('actor','enemy') or not integer(a.get('subject'),0,999999) or not integer(a.get('item'),1,999999):
            raise ValueError('invalid action record')
        rows.append(f"A\t{a['seq']}\t{a['side']}\t{a['subject']}\t{a['item']}")
    return '\n'.join(rows)+'\n'

