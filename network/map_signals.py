"""Ephemeral map signals. No save state, inventory, battle, or broadcast mutations."""
from collections import deque
from math import ceil
from time import monotonic
import re
from gameplay import CommandError
from protocol import integer

KINDS=frozenset(('here','danger','wait'))
TTL=8.0
COOLDOWN=2.0
ID_RE=re.compile(r'[a-zA-Z0-9]{1,32}',re.ASCII)


class MapSignals:
    def __init__(self,clock=monotonic):
        self.clock=clock
        self.active={}
        self.serial=0
        self.last_sent={}
        self.recent={1:deque(maxlen=32),2:deque(maxlen=32)}

    def clear_active(self):
        # Any map transition or disconnection removes both pending cues.
        # Preserve rate/replay protection across reconnects.
        self.active.clear()

    @staticmethod
    def same_map(slot,players):
        if slot not in (1,2):return False
        a,b=players.get(slot),players.get(3-slot)
        return bool(a and b and a.writer is not None and b.writer is not None
                    and a.pos is not None and b.pos is not None
                    and getattr(a,'position_confirmed',True) and getattr(b,'position_confirmed',True)
                    and a.pos['map_id']==b.pos['map_id'])

    def submit(self,slot,msg,players):
        if set(msg)!={'type','request_id','signal_id','signal_kind','map_id','x','y'}:
            raise CommandError('invalid map signal fields')
        sid,kind=msg['signal_id'],msg['signal_kind']
        req=msg['request_id']
        if (slot not in (1,2) or not isinstance(req,str) or not ID_RE.fullmatch(req)
            or not isinstance(sid,str) or not ID_RE.fullmatch(sid)
            or not isinstance(kind,str) or kind not in KINDS
            or not integer(msg['map_id'],1,999999)
            or not integer(msg['x'],0,99999) or not integer(msg['y'],0,99999)):
            raise CommandError('invalid map signal')
        if sid in self.recent[slot]:return False
        if not self.same_map(slot,players):raise CommandError('map signal needs both players on same map')
        p=players[slot].pos
        if any(msg[k]!=p[k] for k in ('map_id','x','y')):
            raise CommandError('map signal position changed')
        now=self.clock()
        if slot in self.last_sent and now-self.last_sent[slot]<COOLDOWN:
            raise CommandError('map signal rate limited')
        self.last_sent[slot]=now
        self.recent[slot].append(sid)
        # Sender-chosen dedup ID is never forwarded to the partner. This
        # prevents arbitrary alphanumeric content on the fixed-signal lane.
        self.serial=self.serial%999999999+1
        self.active[slot]=(now+TTL,dict(id=str(self.serial),kind=kind,map_id=p['map_id'],x=p['x'],y=p['y']))
        return True

    def status(self,slot,msg,players):
        if set(msg)!={'type','request_id'} or not isinstance(msg['request_id'],str) or not ID_RE.fullmatch(msg['request_id']):
            raise CommandError('invalid map signal query')
        now=self.clock()
        for k,(deadline,_) in list(self.active.items()):
            if deadline<=now:del self.active[k]
        pair=self.active.get(3-slot) if self.same_map(slot,players) else None
        value=None
        if pair and players[slot].pos['map_id']==pair[1]['map_id']:
            deadline,signal=pair
            value=dict(signal,remaining_ms=min(8000,max(1,ceil((deadline-now)*1000))))
        return {'type':'signal_status','signal':value}
