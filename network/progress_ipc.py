"""Dedicated shared progress IPC: separate from battle commands and snapshots."""
import re
from protocol import integer
from world_progress_store import KEY,MAX_KEYS,MAX_PATCH,VALUE_MIN,VALUE_MAX

def encode_progress(status,slot,revision,values):
    if status not in ('connecting','online','offline') or not integer(slot,0,2) or not integer(revision,-1,2**53-1):
        raise ValueError('bad progress header')
    if not isinstance(values,dict) or len(values)>MAX_KEYS:
        raise ValueError('bad progress count')
    result=[f'BS2PROGRESS1\t{status}\t{slot}\t{revision}']
    if status=='online':
        for k,v in sorted(values.items()):
            if not isinstance(k,str) or not KEY.fullmatch(k):
                raise ValueError('bad progress key')
            if k.startswith('v.') and integer(v,VALUE_MIN,VALUE_MAX):
                result.append(f'V\t{k}\t{v}')
            elif not k.startswith('v.') and type(v) is bool:
                result.append(f'F\t{k}\t{int(v)}')
            else:raise ValueError('bad progress value')
    return '\n'.join(result)+'\n'

def read_patch(path):
    try:
        with path.open('rb') as f:raw=f.read(4097)
        if len(raw)>4096 or not raw.endswith(b'\n'):return
        header,*rows=raw.decode('ascii').splitlines()
        req,rev=header.split('\t')
        if not re.fullmatch(r'[A-Za-z0-9]{1,32}',req) or not 1<=len(rows)<=MAX_PATCH:return
        rev=int(rev)
        if not integer(rev,0,2**53-1):return
        entries=[];seen=set()
        for row in rows:
            key,val=row.split('\t')
            if not KEY.fullmatch(key) or key in seen:return
            seen.add(key)
            if key.startswith('v.'):
                val=int(val)
                if not integer(val,VALUE_MIN,VALUE_MAX):return
            elif val in ('0','1'):val=val=='1'
            else:return
            entries.append([key,val])
        return {'type':'world_patch','request_id':req,'expected_revision':rev,'entries':entries}
    except (OSError,ValueError,UnicodeError):
        return
