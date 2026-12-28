"""Host-authoritative transient dialogue snapshot. No script evaluation."""
import json
from collections import deque
from gameplay import CommandError
from protocol import integer,SMALL_FRAME
class Dialogue:
    def __init__(self):
        self.seq=0;self.value=None;self.cursor=None;self.last_choice=None
        self.recent_choices=deque(maxlen=4)
    def report(self,slot,msg,players):
        if slot!=1:raise CommandError('only host reports dialogue')
        seq=msg.get('seq');map_id=msg.get('map_id');active=msg.get('active')
        if not integer(seq,1,2**53-1) or seq<=self.seq:raise CommandError('stale dialogue sequence')
        if not integer(map_id,1,999999) or type(active) is not bool:raise CommandError('bad dialogue location')
        host=players.get(1)
        if not host or host['map_id']!=map_id:raise CommandError('host on different map')
        value=None
        if active:
            bg,pos,face,index=(msg.get(k) for k in ('background','position','face','face_index'))
            texts,choices=msg.get('texts'),msg.get('choices')
            if not integer(bg,0,2) or not integer(pos,0,2) or not integer(index,0,7):raise CommandError('bad message appearance')
            if not isinstance(face,str) or len(face.encode('utf-8'))>80 or any(c in face for c in ('/','\\',':','..','\0')):raise CommandError('bad local face name')
            if not isinstance(texts,list) or not isinstance(choices,list) or len(texts)>8 or len(choices)>8 or not (texts or choices):raise CommandError('bad message lines')
            for line in texts+choices:
                if not isinstance(line,str) or len(line.encode('utf-8'))>600 or '\x00' in line:raise CommandError('bad message text')
            if sum(len(x.encode('utf-8')) for x in texts+choices)>1800:raise CommandError('message exceeds safe size')
            value={'map_id':map_id,'background':bg,'position':pos,'face':face,'face_index':index,'texts':list(texts),'choices':list(choices)}
            if len(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode('utf-8'))>SMALL_FRAME-440:raise CommandError('message would exceed frame limit')
        self.seq=seq;self.value=value
        self.cursor=0 if value and value["choices"] else None
        return True
    def select(self,slot,msg):
        if slot!=1:raise CommandError('only host decides dialogue')
        seq=msg.get('seq');index=msg.get('index');confirmed=msg.get('confirmed')
        if not self.value or not self.value['choices'] or not integer(seq,1,2**53-1) or seq!=self.seq:
            raise CommandError('dialogue choice changed')
        if not integer(index,0,len(self.value['choices'])-1) or type(confirmed) is not bool:
            raise CommandError('invalid dialogue choice')
        if self.last_choice and self.last_choice['seq']==seq:
            if confirmed and self.last_choice['index']==index:return False
            raise CommandError('dialogue already decided')
        changed=self.cursor!=index
        self.cursor=index
        if confirmed:
            self.last_choice={'seq':seq,'index':index}
            self.recent_choices.append(dict(self.last_choice))
            changed=True
        return changed
    def snapshot(self,online,host_map=None):
        value=self.value if 1 in online else None
        if value is not None and host_map is not None and value['map_id']!=host_map:value=None
        return {'type':'dialogue_status','seq':self.seq,'dialogue':value,'cursor':self.cursor if value is not None else None,'last_choice':self.last_choice,'recent_choices':list(self.recent_choices)}
