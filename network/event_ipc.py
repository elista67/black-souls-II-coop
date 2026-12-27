"""Bounded file grammar for guest event interactions; separate from combat IPC."""
import re
from protocol import integer
REQ=re.compile(r'[A-Za-z0-9]{1,32}\Z')
N=re.compile(r'[0-9]{1,16}\Z')
def read_fields(path,max_age=None):
    try:
        import time
        if max_age is not None and time.time()-path.stat().st_mtime>max_age:return None
        with path.open('rb') as f:raw=f.read(513)
        if not raw.endswith(b'\n') or len(raw)>512:return None
        parts=raw.decode('ascii').rstrip('\n').rstrip('\r').split('\t')
        return parts
    except (OSError,UnicodeError):return None
def numbers(parts,bounds):
    if len(parts)!=len(bounds) or not all(N.fullmatch(v) for v in parts):return None
    vals=[int(v) for v in parts]
    if not all(integer(v,*b) for v,b in zip(vals,bounds)):return None
    return vals
def read_report(path):
    p=read_fields(path,2.0)
    if not p:return None
    vals=numbers(p,[(1,999999),(1,999999),(0,99999),(0,99999)])
    if vals is None:return None
    return dict(zip(('map_id','event_id','x','y'),vals))
def read_batch(path):
    try:
        import time
        if time.time()-path.stat().st_mtime>2:return None
        with path.open('rb') as f:raw=f.read(2049)
        if len(raw)>2048 or not raw.endswith(b'\n'):return None
        header,*rows=raw.decode('ascii').splitlines()
        h=header.split('\t')
        if len(h)!=2 or h[0]!='B' or len(rows)>32:return None
        m=numbers(h[1:],[(1,999999)])
        if m is None:return None
        out=[]
        for row in rows:
            v=numbers(row.split('\t'),[(1,999999),(0,99999),(0,99999)])
            if v is None:return None
            out.append(v)
        return {'map_id':m[0],'targets':out}
    except (OSError,ValueError,UnicodeError):return None
def read_event_command(path):
    p=read_fields(path)
    if not p or len(p)!=4 or not REQ.fullmatch(p[0]):return None
    if p[1]=='request':
        vals=numbers(p[2:],[(1,999999),(1,999999)])
        if vals is not None:return dict(request_id=p[0],type='event_request',map_id=vals[0],event_id=vals[1])
    elif p[1]=='resolve':
        vals=numbers(p[2:3],[(1,2**53-1)])
        if vals and p[3] in ('0','1'):return dict(request_id=p[0],type='event_resolve',intent_id=vals[0],accepted=p[3]=='1')
def encode_event_status(status,slot,data=None):
    if status not in ('connecting','online','offline') or not integer(slot,0,2):raise ValueError('bad event status')
    rows=[f'BS2EVENT1\t{status}\t{slot}']
    if status=='online' and data:
        t=data.get('target');p=data.get('pending');r=data.get('result')
        targets=data.get('targets',[t] if t else [])
        if not isinstance(targets,list) or len(targets)>32:raise ValueError('bad target batch')
        for t in targets:
            vals=[t.get(k) for k in ('map_id','event_id','x','y')]
            if not all(integer(v,*b) for v,b in zip(vals,[(1,999999),(1,999999),(0,99999),(0,99999)])):raise ValueError('bad target')
            rows.append('T\t'+'\t'.join(map(str,vals)))
        if p:
            vals=[p.get(k) for k in ('id','map_id','event_id')]
            if not all(integer(v,*b) for v,b in zip(vals,[(1,2**53-1),(1,999999),(1,999999)])):raise ValueError('bad intent')
            rows.append('P\t'+'\t'.join(map(str,vals)))
        if r:
            if not integer(r.get('id'),1,2**53-1) or type(r.get('accepted')) is not bool:raise ValueError('bad result')
            rows.append('R\t'+str(r['id'])+'\t'+str(int(r['accepted'])))
    return '\n'.join(rows)+'\n'
