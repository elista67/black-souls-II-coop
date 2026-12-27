"""Initial guest character equipment and authoritative host-owned progression."""
from gameplay import CommandError
from protocol import integer
from time import monotonic
def validate_character(value):
    required={'template','class_id','level','exp','hp','mp','tp','equips'}
    if not isinstance(value,dict) or set(value)!=required:raise CommandError('invalid character shape')
    bounds={'template':(1,999999),'class_id':(1,999999),'level':(1,999),'exp':(0,2**53-1),'hp':(0,999999999),'mp':(0,999999999),'tp':(0,100)}
    if any(not integer(value[k],*limit) for k,limit in bounds.items()):raise CommandError('invalid character stats')
    rows=value['equips']
    if not isinstance(rows,list) or len(rows)>16:raise CommandError('invalid gear slots')
    out=[]
    for slot,row in enumerate(rows):
        if not isinstance(row,list) or len(row)!=3 or not integer(row[0],slot,slot) or row[1] not in ('weapon','armor','none'):
            raise CommandError('invalid gear slot')
        if not integer(row[2],0 if row[1]=='none' else 1,0 if row[1]=='none' else 999999):raise CommandError('invalid gear item')
        out.append(list(row))
    return {**{k:value[k] for k in bounds},'equips':out}
class GuestCharacter:
    def __init__(self):
        self.revision=0;self.value=None;self.equip_request=None;self.equip_result=None;self.last_request=0
    def offer(self,slot,msg,online):
        if slot!=2:raise CommandError('only guest offers initial character')
        if online!={1,2}:raise CommandError('both peers must be online')
        if self.value is not None:raise CommandError('character already initialized')
        self.value=validate_character(msg.get('character'));self.revision=1;return True
    def update(self,slot,msg):
        if slot!=1:raise CommandError('only host updates guest character')
        if self.value is None or not integer(msg.get('expected_revision'),1,2**53-1) or msg['expected_revision']!=self.revision:raise CommandError('stale character revision')
        value=validate_character(msg.get('character'))
        if value['template']!=self.value['template']:raise CommandError('guest template cannot change')
        if value==self.value:return False
        self.value=value;self.revision+=1;return True
    def seed(self,value):
        if self.value is not None:raise CommandError('character already initialized')
        self.value=validate_character(value);self.revision=1
    def _pending(self):
        if self.equip_request and monotonic()-self.equip_request['created']>20:
            self.equip_result={'id':self.equip_request['id'],'accepted':False}
            self.equip_request=None
        return self.equip_request
    def request_equip(self,slot,msg,bag,battle_active):
        if slot!=2:raise CommandError('only guest requests own equipment')
        if battle_active or self._pending():raise CommandError('equipment change unavailable')
        if not self.value or not integer(msg.get('expected_revision'),1,2**53-1) or msg['expected_revision']!=self.revision:
            raise CommandError('stale character revision')
        index,kind,item=msg.get('slot'),msg.get('kind'),msg.get('item')
        if not integer(index,0,len(self.value['equips'])-1) or kind not in ('weapon','armor','none') or not integer(item,0 if kind=='none' else 1,0 if kind=='none' else 999999):
            raise CommandError('invalid equipment request')
        if kind!='none' and self.value['equips'][index]!=[index,kind,item]:
            if bag is None or not any(r[0]==kind and r[1]==item and r[2]>0 for r in bag['entries']):
                raise CommandError('item not in guest bag')
        self.last_request+=1
        self.equip_request={'id':self.last_request,'slot':index,'kind':kind,'item':item,'created':monotonic()}
        return True
    def resolve_equip(self,slot,msg):
        if slot!=1:raise CommandError('only host resolves equipment')
        p=self._pending();accepted=msg.get('accepted')
        if not p or not integer(msg.get('intent_id'),1,2**53-1) or msg['intent_id']!=p['id'] or type(accepted) is not bool:
            raise CommandError('stale or invalid equipment result')
        if accepted and self.value['equips'][p['slot']]!=[p['slot'],p['kind'],p['item']]:
            raise CommandError('actual equipment not yet confirmed')
        self.equip_result={'id':p['id'],'accepted':accepted};self.equip_request=None
        return True
    def snapshot(self):
        p=self._pending()
        return {'type':'guest_character_status','revision':self.revision,
                'character':None if self.value is None else {**self.value,'equips':[list(r) for r in self.value['equips']]},
                'equip_request':{k:v for k,v in p.items() if k!='created'} if p else None,
                'equip_result':self.equip_result}
