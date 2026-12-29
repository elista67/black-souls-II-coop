"""Conservative, short-lived native-idle evidence for opt-in co-op saving.

Only an existing authenticated player may report idle. The server uses its
monotonic clock, never a remote wall clock. No durable state or game data.
"""
import re
import time
from gameplay import CommandError

FRESH=.9
STABLE=4.0
_HEARTBEAT=re.compile(rb"BS2CHECKPOINTIDLE1\t([1-9][0-9]{0,15})\t([01])\n")

def read_native_idle(path):
    """Bounded local IPC, invalid/future/stale input is unavailable."""
    try:
        age=time.time()-path.stat().st_mtime
        if not 0<=age<=FRESH:return None
        with path.open('rb') as f:raw=f.read(65)
        match=_HEARTBEAT.fullmatch(raw)
        if match is None:return None
        return int(match[1]),match[2]==b'1'
    except OSError:return None

class NativeIdle:
    def __init__(self,clock=time.monotonic):
        self.clock=clock
        self.rows={}
    def report(self,slot,idle):
        if slot not in (1,2) or type(idle) is not bool:raise CommandError('invalid native idle report')
        now=self.clock()
        prior=self.rows.get(slot)
        since=(prior[1] if prior is not None and prior[0] and 0<=now-prior[2]<=FRESH else now) if idle else None
        self.rows[slot]=(idle,since,now)
    def disconnect(self,slot):
        self.rows.pop(slot,None)
    def ready(self):
        now=self.clock()
        return all(slot in self.rows and self.rows[slot][0] and
                   0<=now-self.rows[slot][2]<=FRESH and
                   now-self.rows[slot][1]>=STABLE for slot in (1,2))
