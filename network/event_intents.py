"""Host-authoritative guest interaction candidate. No arbitrary event execution."""
from dataclasses import dataclass
from time import monotonic
from gameplay import CommandError
from protocol import integer
from pickup_rules import PICKUP_POSITIONS

MAX_DISTANCE=2
TTL=20.0
MAX_EVENT_TARGETS=32

@dataclass(frozen=True)
class EventTarget:
    map_id:int
    event_id:int
    x:int
    y:int

class EventIntents:
    def __init__(self,allowed,clock=monotonic):
        self.allowed=frozenset(allowed)
        self.clock=clock
        self.last_id=0
        self.target=None
        self.targets={}
        self.target_time=0
        self.pending=None
        self.last_result=None
    def _active(self):
        if self.pending and self.clock()-self.pending['created']>TTL:
            self.last_result={'id':self.pending['id'],'accepted':False}
            self.pending=None
        return self.pending
    def report(self,slot,msg,players,battle_active):
        if slot!=1:raise CommandError('only host reports world event targets')
        if battle_active:raise CommandError('battle active')
        m,e,x,y=(msg.get(k) for k in ('map_id','event_id','x','y'))
        if not all(integer(k,1,999999) for k in (m,e)) or not all(integer(k,0,99999) for k in (x,y)):
            raise CommandError('invalid event target')
        if (m,e) not in self.allowed:raise CommandError('event not allowlisted')
        host=players.get(1)
        if not host or host['map_id']!=m:raise CommandError('host on different map')
        current=EventTarget(m,e,x,y)
        changed=self.targets!={(m,e):current}
        self.target=current
        self.targets={(m,e):current}
        self.target_time=self.clock()
        return changed
    def report_batch(self,slot,msg,players,battle_active):
        if slot!=1:raise CommandError('only host reports world event targets')
        if battle_active:raise CommandError('battle active')
        m=msg.get('map_id');rows=msg.get('targets')
        if not integer(m,1,999999) or not isinstance(rows,list) or len(rows)>MAX_EVENT_TARGETS:
            raise CommandError('invalid event target batch')
        host=players.get(1)
        if not host or host['map_id']!=m:raise CommandError('host on different map')
        clean={}
        for row in rows:
            if not isinstance(row,list) or len(row)!=3:raise CommandError('bad event target row')
            e,x,y=row
            if not integer(e,1,999999) or not all(integer(k,0,99999) for k in (x,y)) or (m,e) not in self.allowed or (m,e) in clean:
                raise CommandError('invalid or duplicate event target')
            clean[(m,e)]=EventTarget(m,e,x,y)
        changed=clean!=self.targets
        self.targets=clean
        self.target=next(iter(clean.values()),None)
        self.target_time=self.clock()
        return changed
    def fresh_targets(self):
        return list(self.targets.values()) if self.clock()-self.target_time<=TTL else []
    def lookup(self,m,e):
        if not integer(m,1,999999) or not integer(e,1,999999) or self.clock()-self.target_time>TTL:return None
        return self.targets.get((m,e))
    def request(self,slot,msg,players,battle_active):
        if slot!=2:raise CommandError('only guest requests shared event')
        if battle_active or self._active():raise CommandError('interaction unavailable')
        m,e=msg.get('map_id'),msg.get('event_id')
        host,guest=players.get(1),players.get(2)
        if not host or not guest or not integer(m,1,999999) or not integer(e,1,999999):
            raise CommandError('event unavailable')
        remote=host['map_id']!=guest['map_id']
        if remote:
            pos=PICKUP_POSITIONS.get((m,e)) if (m,e) in self.allowed else None
            if pos is None:raise CommandError('players must be together except for reviewed pickups')
            target=EventTarget(m,e,*pos)
        else:
            target=self.lookup(m,e)
            if not target:raise CommandError('no fresh host event target')
        if guest['map_id']!=target.map_id:raise CommandError('guest on different map')
        if abs(guest['x']-target.x)+abs(guest['y']-target.y)>MAX_DISTANCE:
            raise CommandError('guest too far from event')
        self.last_id+=1
        self.pending={'id':self.last_id,'map_id':target.map_id,'event_id':target.event_id,'created':self.clock(),'remote':remote}
        return True
    def resolve(self,slot,msg,players,battle_active):
        if slot!=1:raise CommandError('only host resolves interaction')
        p=self._active()
        if not p or not integer(msg.get('intent_id'),1,2**53-1) or msg['intent_id']!=p['id']:
            raise CommandError('stale interaction')
        accepted=msg.get('accepted')
        if type(accepted) is not bool:raise CommandError('invalid interaction result')
        if accepted:
            if p['remote']:
                target=EventTarget(p['map_id'],p['event_id'],*PICKUP_POSITIONS[p['map_id'],p['event_id']])
            else:
                target=self.lookup(p['map_id'],p['event_id'])
            if battle_active or not target:raise CommandError('event target changed')
            host,guest=players.get(1),players.get(2)
            if not host or not guest or (not p['remote'] and host['map_id']!=p['map_id']) or guest['map_id']!=p['map_id'] or abs(guest['x']-target.x)+abs(guest['y']-target.y)>MAX_DISTANCE:
                raise CommandError('players moved away')
        self.last_result={'id':p['id'],'accepted':accepted}
        self.pending=None
        return True
    def snapshot(self):
        p=self._active()
        return {k:v for k,v in p.items() if k not in ('created','remote')} if p else None
