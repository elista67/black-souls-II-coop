"""Hex-encoded local text IPC, bounded and never interpreted as Ruby code."""
from protocol import integer
def _parse_report(raw):
    try:
        if len(raw)>8192 or not raw.endswith(b'\n'):return
        header,*rows=raw.decode('ascii').splitlines()
        h=header.split('\t')
        if len(h)!=8 or h[0]!='BS2DIALOGUE1' or h[3] not in ('0','1'):return
        seq,m,active=int(h[1]),int(h[2]),h[3]=='1'
        result={'seq':seq,'map_id':m,'active':active}
        if not active:return result if not rows else None
        result.update(background=int(h[4]),position=int(h[5]),face=bytes.fromhex(h[6]).decode('utf-8'),face_index=int(h[7]),texts=[],choices=[])
        for row in rows:
            kind,value=row.split('\t',1)
            if kind not in ('T','C'):return None
            result['texts' if kind=='T' else 'choices'].append(bytes.fromhex(value).decode('utf-8'))
        return result
    except (ValueError,UnicodeError):return None
def read_report(path):
    try:
        with path.open('rb') as f:return _parse_report(f.read(8193))
    except OSError:return None
def read_decision(path):
    """Atomic local choice outbox record; report and OK bind one native epoch."""
    try:
        with path.open('rb') as f:raw=f.read(8257)
        if len(raw)>8256 or not raw.endswith(b'\n'):return None
        head,body=raw.split(b'\n',1)
        magic,s,i=head.decode('ascii').split('\t')
        seq,index=int(s),int(i)
        if magic!='BS2DIALOGUE_DECISION1' or not integer(seq,1,2**53-1) or not integer(index,0,7):return None
        report=_parse_report(body)
        if not report or not report['active'] or report['seq']!=seq or index>=len(report['choices']):return None
        return {'report':report,'cursor':{'seq':seq,'index':index,'confirmed':True}}
    except (OSError,ValueError,UnicodeError):return None
def encode_status(status,slot,data=None):
    if status not in ('connecting','online','offline') or not integer(slot,0,2):raise ValueError('bad dialogue header')
    data=data or {};seq=data.get('seq',0);v=data.get('dialogue')
    if not integer(seq,0,2**53-1):raise ValueError('bad dialogue sequence')
    if status!='online' or v is None:row=[f'BS2DIALOGUE1\t{status}\t{slot}\t{seq}\t0\t0\t0\t0\t\t0']
    else:
        row=[f"BS2DIALOGUE1\t{status}\t{slot}\t{seq}\t{v['map_id']}\t1\t{v['background']}\t{v['position']}\t{v['face'].encode('utf-8').hex()}\t{v['face_index']}"]
        row+=['T\t'+x.encode('utf-8').hex() for x in v['texts']]
        row+=['C\t'+x.encode('utf-8').hex() for x in v['choices']]
        cursor=data.get('cursor')
        if integer(cursor,0,7):row.append(f'I\t{cursor}')
    if status=='online':
        # Existing R row, repeated for bounded recent confirmations. Match by
        # exact sequence; a later selection never replaces the open old one.
        last=data.get('last_choice')
        recent=data.get('recent_choices',[])
        if not isinstance(recent,list):recent=[]
        seen=set()
        for choice in recent[-4:]+[last]:
            if isinstance(choice,dict) and integer(choice.get('seq'),1,2**53-1) and integer(choice.get('index'),0,7) and choice['seq'] not in seen:
                row.append(f"R\t{choice['seq']}\t{choice['index']}")
                seen.add(choice['seq'])
    return '\n'.join(row)+'\n'

def read_cursor(path):
    try:
        with path.open('rb') as f:raw=f.read(129)
        if len(raw)>128 or not raw.endswith(b'\n'):return
        seq,index,confirmed=raw.decode('ascii').strip().split('\t')
        seq=int(seq);index=int(index)
        if integer(seq,1,2**53-1) and integer(index,0,7) and confirmed in ('0','1'):
            return {'seq':seq,'index':index,'confirmed':confirmed=='1'}
    except (OSError,ValueError,UnicodeError):return None
