"""Bounded solo battle IPC. Only reviewed numeric data, no serialized engine objects."""
import re
from guest_bag import validate_bag
from guest_character import validate_character
from guest_bag_ipc import KEY as BAG_KINDS
from guest_character_ipc import KINDS,FIELDS
from gameplay import CommandError

def read_solo_command(path):
    try:
        with path.open('rb') as f:raw=f.read(65537)
        if len(raw)>65536 or not raw.endswith(b'\n'):return None
        header,*rows=raw.decode('ascii').splitlines();h=header.split('\t')
        if len(h)<3 or not re.fullmatch(r'[A-Za-z0-9]{1,32}',h[0]):return None
        ident,kind=h[:2];msg={'type':'solo_'+kind,'request_id':ident}
        if kind=='request' and len(h)==7 and not rows:
            msg.update(dict(zip(('map_id','event_id','troop','bag_revision','character_revision'),map(int,h[2:]))))
        elif kind in ('death_start','death_release') and len(h)==7 and h[6] in ('0','1') and not rows:
            msg.update(dict(zip(('battle_seq','guest_actor','bag_revision','character_revision'),map(int,h[2:6]))),pre_end_dead=h[6]=='1')
        elif kind=='death_ack' and len(h)==5 and not rows:
            msg.update(dict(zip(('lease_id','bag_revision','character_revision'),map(int,h[2:]))))
        elif kind=='approve' and len(h)==6 and h[3] in ('0','1') and not rows:msg.update(lease_id=int(h[2]),accepted=h[3]=='1',bag_revision=int(h[4]),character_revision=int(h[5]))
        elif kind in ('ack','cancel') and len(h)==3 and not rows:msg.update(lease_id=int(h[2]))
        elif kind=='finish' and len(h)==12:
            lease,result,gold=map(int,h[2:5]);values=list(map(int,h[5:]));entries=[];equips=[]
            for row in rows:
                tag,a,b,c=row.split('\t')
                if tag=='B':entries.append([BAG_KINDS[a],int(b),int(c)])
                elif tag=='C':equips.append([int(a),KINDS[b],int(c)])
                else:return None
            msg.update(lease_id=lease,result=result,bag=validate_bag({'gold':gold,'entries':entries}),character=validate_character(dict(zip(FIELDS,values),equips=equips)))
        else:return None
        return msg
    except (OSError,ValueError,UnicodeError,KeyError,CommandError):return None

def encode_solo(status,slot,data=None):
    data=data or {};r=data.get('lease') if status=='online' else None;last=data.get('result') or {}
    fields=[r[k] for k in ('phase','id','map_id','event_id','troop','bag_revision','character_revision','battle_result')] if r else ['idle',0,0,0,0,0,0,-1]
    # Legacy encounter lease retains its exact original grammar. Death-only
    # lease has explicit kind plus ended sequence and host import ACK bit.
    death=(r if r is not None else last) if status=='online' else None
    header=['BS2SOLO1',status,slot]+fields+[last.get('id',0),last.get('outcome','none'),data.get('tier',-1) if status=='online' else -1]
    if death and death.get('kind')=='death':
        header[0]='BS2SOLO2'
        if r is None:
            header[8]=death.get('bag_revision',0);header[9]=death.get('character_revision',0)
        header+=['death',death['battle_seq'],int(death.get('host_applied',death.get('outcome')=='applied'))]
    return '\t'.join(map(str,header))+'\n'
