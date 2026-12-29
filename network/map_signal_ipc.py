"""Strict bounded map-signal file bridge. Server remains the authority."""
from pathlib import Path
import os
import time
from protocol import integer
from map_signals import KINDS, ID_RE


def read_signal_command(path, now=None):
    now=time.time() if now is None else now
    try:
        with Path(path).open('rb') as f:
            raw=f.read(161)
            modified=os.fstat(f.fileno()).st_mtime
        if not 0<=now-modified<=2 or len(raw)>160 or not raw.endswith(b'\n'):return None
        version,sid,kind,m,x,y=raw[:-1].decode('ascii').split('\t')
        if version!='BS2SIGNAL1' or not ID_RE.fullmatch(sid) or kind not in KINDS:return None
        if any(not v.isascii() or not v.isdecimal() or len(v)>6 for v in (m,x,y)):return None
        m,x,y=map(int,(m,x,y))
        if not integer(m,1,999999) or not integer(x,0,99999) or not integer(y,0,99999):return None
        return dict(signal_id=sid,signal_kind=kind,map_id=m,x=x,y=y)
    except (OSError,ValueError,UnicodeError):return None


def encode_signals(status,role,reply=None):
    if status not in ('connecting','offline','online') or not integer(role,0,2):raise ValueError('invalid signal status')
    header=f'BS2SIGNAL1\t{status}\t{role}\n'
    if status!='online' or role not in (1,2) or not isinstance(reply,dict) or reply.get('type')!='signal_status':return header
    row=reply.get('signal')
    if not isinstance(row,dict) or set(row)!={'id','kind','map_id','x','y','remaining_ms'}:return header
    if (not isinstance(row['id'],str) or not row['id'].isascii() or not row['id'].isdecimal() or not 1<=len(row['id'])<=9
        or not isinstance(row['kind'],str) or row['kind'] not in KINDS
        or not integer(row['map_id'],1,999999) or not integer(row['x'],0,99999)
        or not integer(row['y'],0,99999) or not integer(row['remaining_ms'],1,8000)):return header
    return header+'\t'.join(str(row[k]) for k in ('id','kind','map_id','x','y','remaining_ms'))+'\n'
