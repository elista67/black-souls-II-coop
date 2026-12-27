"""Character equipment and progression IPC, numeric metadata only."""
import re
from guest_character import validate_character
from gameplay import CommandError
from protocol import integer
KINDS={'W':'weapon','A':'armor','N':'none'}
REV={v:k for k,v in KINDS.items()}
FIELDS=('template','class_id','level','exp','hp','mp','tp')
def read_character_command(path,update):
    try:
        with path.open('rb') as f:raw=f.read(2049)
        if len(raw)>2048 or not raw.endswith(b'\n'):return
        header,*rows=raw.decode('ascii').splitlines()
        h=header.split('\t')
        if len(h)!=(9 if update else 8) or not re.fullmatch(r'[A-Za-z0-9]{1,32}',h[0]):return
        values=list(map(int,h[2:] if update else h[1:]))
        equips=[]
        for row in rows:
            slot,k,i=row.split('\t')
            if k not in KINDS:return
            equips.append([int(slot),KINDS[k],int(i)])
        state=validate_character(dict(zip(FIELDS,values),equips=equips))
        cmd={'type':'guest_character_update' if update else 'guest_character_offer','request_id':h[0],'character':state}
        if update:
            rev=int(h[1])
            if not integer(rev,1,2**53-1):return
            cmd['expected_revision']=rev
        return cmd
    except (OSError,ValueError,UnicodeError,CommandError):return
def encode_character(status,slot,data=None):
    if status not in ('connecting','online','offline') or not integer(slot,0,2):raise ValueError('bad character header')
    data=data or {};rev=data.get('revision',0)
    if not integer(rev,0,2**53-1):raise ValueError('bad character revision')
    value=data.get('character') if status=='online' else None
    if value is None:return f'BS2CHAR1\t{status}\t{slot}\t0\n'
    value=validate_character(value)
    rows=[f'BS2CHAR1\t{status}\t{slot}\t{rev}\t'+'\t'.join(str(value[k]) for k in FIELDS)]
    rows += [f'{slot}\t{REV[k]}\t{i}' for slot,k,i in value['equips']]
    request=data.get('equip_request')
    if request:
        rows.append(f"P\t{request['id']}\t{request['slot']}\t{REV[request['kind']]}\t{request['item']}")
    result=data.get('equip_result')
    if result:rows.append(f"R\t{result['id']}\t{int(result['accepted'])}")
    return '\n'.join(rows)+'\n'

def read_equip_command(path):
    try:
        with path.open('rb') as f:raw=f.read(513)
        if len(raw)>512 or not raw.endswith(b'\n'):return
        h=raw.decode('ascii').strip().split('\t')
        if len(h)<2 or not re.fullmatch(r'[A-Za-z0-9]{1,32}',h[0]):return
        if h[1]=='request' and len(h)==6 and h[4] in KINDS:
            return dict(type='guest_equip_request',request_id=h[0],expected_revision=int(h[2]),slot=int(h[3]),kind=KINDS[h[4]],item=int(h[5]))
        if h[1]=='resolve' and len(h)==4 and h[3] in ('0','1'):
            return dict(type='guest_equip_resolve',request_id=h[0],intent_id=int(h[2]),accepted=h[3]=='1')
    except (OSError,ValueError,UnicodeError):return None
