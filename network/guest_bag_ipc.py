"""Dedicated bounded ASCII IPC for separate guest inventory."""
import re
from guest_bag import validate_bag,MAX_BAG_ENTRIES
from gameplay import CommandError
from protocol import integer
KEY={'I':'item','W':'weapon','A':'armor'}
REV={v:k for k,v in KEY.items()}
def read_bag_command(path,update):
    try:
        with path.open('rb') as f:raw=f.read(65537)
        if len(raw)>65536 or not raw.endswith(b'\n'):return
        header,*rows=raw.decode('ascii').splitlines()
        h=header.split('\t')
        if len(h)!=(3 if update else 2) or not re.fullmatch(r'[A-Za-z0-9]{1,32}',h[0]):return
        gold=int(h[-1]);entries=[]
        for row in rows:
            k,i,n=row.split('\t')
            if k not in KEY:return
            entries.append([KEY[k],int(i),int(n)])
        data=validate_bag({'gold':gold,'entries':entries})
        result={'type':'guest_bag_update' if update else 'guest_bag_offer','request_id':h[0],'bag':data}
        if update:
            rev=int(h[1])
            if not integer(rev,1,2**53-1):return
            result['expected_revision']=rev
        return result
    except (OSError,ValueError,UnicodeError,CommandError):return
def encode_bag(status,slot,data=None):
    if status not in ('connecting','online','offline') or not integer(slot,0,2):raise ValueError('bad bag header')
    data=data or {}
    rev=data.get('revision',0)
    if not integer(rev,0,2**53-1):raise ValueError('bad bag revision')
    bag=data.get('bag') if status=='online' else None
    if bag is None:return f'BS2BAG1\t{status}\t{slot}\t0\t0\n'
    bag=validate_bag(bag)
    rows=[f"BS2BAG1\t{status}\t{slot}\t{rev}\t{bag['gold']}"]
    rows += [f'{REV[k]}\t{i}\t{n}' for k,i,n in bag['entries']]
    return '\n'.join(rows)+'\n'
