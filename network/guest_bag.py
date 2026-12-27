"""Separate guest-owned inventory, host-authoritative after one initial import."""
from gameplay import CommandError
from protocol import integer
MAX_BAG_ENTRIES=2048
MAX_COUNT=999999
MAX_GOLD=999999999
KINDS=('item','weapon','armor')
def validate_bag(value):
    if not isinstance(value,dict) or set(value)!={'gold','entries'} or not integer(value['gold'],0,MAX_GOLD):raise CommandError('invalid bag gold or shape')
    entries=value['entries']
    if not isinstance(entries,list) or len(entries)>MAX_BAG_ENTRIES:raise CommandError('invalid bag size')
    seen=set();rows=[]
    for row in entries:
        if not isinstance(row,list) or len(row)!=3:raise CommandError('bad bag entry')
        k,i,n=row
        if k not in KINDS or not integer(i,1,999999) or not integer(n,1,MAX_COUNT):raise CommandError('bad bag item or quantity')
        if (k,i) in seen:raise CommandError('duplicate bag entry')
        seen.add((k,i));rows.append([k,i,n])
    return {'gold':value['gold'],'entries':sorted(rows)}
class GuestBag:
    def __init__(self):
        self.revision=0;self.bag=None
    def offer(self,slot,msg,online):
        if slot!=2:raise CommandError('only guest offers initial bag')
        if online!={1,2}:raise CommandError('both peers must be online')
        if self.bag is not None:raise CommandError('guest bag already initialized')
        self.bag=validate_bag(msg.get('bag'));self.revision=1
        return True
    def update(self,slot,msg):
        if slot!=1:raise CommandError('only host may update guest bag')
        if self.bag is None:raise CommandError('guest bag not initialized')
        if not integer(msg.get('expected_revision'),1,2**53-1) or msg['expected_revision']!=self.revision:raise CommandError('stale bag revision')
        value=validate_bag(msg.get('bag'))
        if value==self.bag:return False
        self.bag=value;self.revision+=1
        return True
    def seed(self,value):
        if self.bag is not None:raise CommandError('bag already initialized')
        self.bag=validate_bag(value);self.revision=1
    def snapshot(self):
        return {'type':'guest_bag_status','revision':self.revision,
                'bag':None if self.bag is None else {'gold':self.bag['gold'],'entries':[list(v) for v in self.bag['entries']]}}
