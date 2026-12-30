"""Read-only partner HUD telemetry; never participates in authoritative game state.

Messages carry only bounded numeric display data from the authenticated peer.
The server does not store peer vitals or add them to gameplay snapshots.
"""
import re
import time
from protocol import integer

MAX_STAT = 999999999
TTL = 2.5
MIN_SEND_INTERVAL = .4
FIELDS = ('map_id','x','y','hp','mhp','mp','mmp')

def validate(data):
    if not isinstance(data, dict) or set(data) != set(FIELDS):
        return None
    if not integer(data['map_id'],1,999999):
        return None
    if not all(integer(data[k],0,99999) for k in ('x','y')):
        return None
    if not integer(data['mhp'],1,MAX_STAT) or not integer(data['hp'],0,data['mhp']):
        return None
    if not integer(data['mmp'],0,MAX_STAT) or not integer(data['mp'],0,data['mmp']):
        return None
    return {k:data[k] for k in FIELDS}

def relay_report(msg, slot):
    # Role is assigned by the server, not trusted from a sender.
    if set(msg) != {'type','data'} or msg.get('type') != 'hud_report' or not integer(slot,1,2):
        return None
    data = validate(msg.get('data'))
    return {'type':'hud_peer','role':slot,'data':data} if data is not None else None

def file_stamp(path):
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None

def read_local(path, previous_stamp=None, now_ns=None):
    """Return one new, complete, recently written engine report, never a prior launch's row."""
    try:
        stat = path.stat()
        stamp = stat.st_mtime_ns
        age = (time.time_ns() if now_ns is None else now_ns) - stamp
        if stamp == previous_stamp or not 0 <= age < int(TTL*1e9) or not 1 <= stat.st_size <= 128:
            return None
        with path.open('rb') as f:
            raw=f.read(129)
        end=path.stat()
        if end.st_mtime_ns != stamp or end.st_size != stat.st_size or len(raw) != stat.st_size:
            return None
        if not re.fullmatch(rb'BS2HUDLOCAL1(?:\t[0-9]{1,9}){7}\n',raw):
            return None
        data=validate(dict(zip(FIELDS,map(int,raw.rstrip(b'\n').split(b'\t')[1:]))))
        return (stamp,data) if data is not None else None
    except (OSError,ValueError):
        return None

class PeerDisplay:
    """Bridge-local ephemeral cache with a monotonic expiry clock."""
    def __init__(self):
        self.peer_online=False
        self.peer_position_ready=False
        self.peer_map=None
        self.last=None
        self.received=None

    def presence(self,snapshot,role):
        peer=next((p for p in (snapshot or {}).get('players',[]) if p.get('id')==3-role),None) if role in (1,2) else None
        online=bool(peer and peer.get('online') is True)
        ready=bool(online and peer.get('position_ready') is not False)
        pos=peer.get('position') if ready else None
        new_map=pos.get('map_id') if isinstance(pos,dict) else None
        if not online or not self.peer_online or not ready:
            self.last=self.received=None
        elif new_map is not None and new_map!=self.peer_map and self.last and self.last['map_id']!=new_map:
            # Accepted native transition invalidates contradictory old map
            # vitals immediately rather than displaying them for a whole TTL.
            self.last=self.received=None
        self.peer_online=online
        self.peer_position_ready=ready
        self.peer_map=new_map

    def receive(self,msg,role,now=None):
        if (role not in (1,2) or not self.peer_online or not self.peer_position_ready or set(msg)!={'type','role','data'} or
                msg.get('type')!='hud_peer' or not integer(msg.get('role'),1,2) or msg['role']!=3-role):
            return False
        data=validate(msg.get('data'))
        # Reports and position snapshots arrive independently; never display
        # an old or early map against the accepted peer position.
        if data is None or (self.peer_map is not None and data['map_id'] != self.peer_map):
            return False
        self.last=data
        self.received=time.monotonic() if now is None else now
        return True

    def encode(self,bridge_status,role,now=None):
        if bridge_status not in ('connecting','online','offline') or not integer(role,0,2):
            raise ValueError('invalid HUD bridge state')
        status=bridge_status
        data=None
        if status=='online':
            if not self.peer_online:
                status='offline'
            elif self.received is None:
                status='waiting'
            elif not 0 <= (time.monotonic() if now is None else now)-self.received < TTL:
                status='stale'
            else:
                data=self.last
        header=f'BS2HUD1\t{status}\t{role}\n'
        return header+('\t'.join(str(data[k]) for k in FIELDS)+'\n' if data is not None else '')
