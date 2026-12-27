"""Scalable typed, allowlisted host-world state for future real event replication."""
import json
import os
import re
import tempfile
from collections import deque
from pathlib import Path
from gameplay import CommandError
from protocol import integer

MAX_KEYS=4096
MAX_PATCH=16
MAX_PAGE=32
MAX_DELTAS=128
KEY=re.compile(r'(?:s\.[1-9][0-9]{0,5}|v\.[1-9][0-9]{0,5}|ss\.[1-9][0-9]{0,5}\.[1-9][0-9]{0,5}\.[ABCD])\Z')
VALUE_MIN=-1000000000
VALUE_MAX=1000000000

class ProgressStore:
    """Optional durable standalone state. Rules are fixed for the tested build."""
    def __init__(self,rules,path=None):
        if not isinstance(rules,dict) or len(rules)>MAX_KEYS:
            raise CommandError('invalid progress rules')
        for k,t in rules.items():
            if not isinstance(k,str) or not KEY.fullmatch(k) or t not in ('bool','int'):
                raise CommandError('invalid progress key or type')
            if (k.startswith('v.') and t!='int') or (not k.startswith('v.') and t!='bool'):
                raise CommandError('key type mismatch')
        self.rules=dict(rules)
        self.path=Path(path) if path is not None else None
        self.revision=0;self.values={};self.deltas=deque(maxlen=MAX_DELTAS)
        if self.path is not None and self.path.exists():
            try:
                with self.path.open('rb') as f:raw=f.read(262145)
                if len(raw)>262144:raise CommandError('progress save too large')
                state=json.loads(raw)
                if not isinstance(state,dict) or set(state)!={'schema','revision','values'} or type(state['schema']) is not int or state['schema']!=1:
                    raise CommandError('bad progress save schema')
                if not integer(state['revision'],0,2**53-1) or not isinstance(state['values'],dict):
                    raise CommandError('bad progress save revision or values')
                for k,v in state['values'].items():self._validate(k,v)
                self.revision=state['revision'];self.values=dict(state['values'])
            except (OSError,ValueError,TypeError) as e:
                raise CommandError('progress save rejected; original preserved') from e

    def _validate(self,key,value):
        if not isinstance(key,str) or key not in self.rules:raise CommandError('progress key not allowed')
        if self.rules[key]=='bool':
            if type(value) is not bool:raise CommandError('expected boolean switch')
        elif not integer(value,VALUE_MIN,VALUE_MAX):raise CommandError('expected bounded integer variable')

    def _persist(self,revision,values):
        if self.path is None:return
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,
                                             prefix=self.path.name+'.',suffix='.tmp',delete=False) as f:
                temp=Path(f.name)
                json.dump({'schema':1,'revision':revision,'values':values},f,ensure_ascii=True,allow_nan=False,sort_keys=True)
                f.write('\n');f.flush();os.fsync(f.fileno())
            os.replace(temp,self.path)
        except OSError as e:
            raise CommandError('progress commit failed; previous state retained') from e
        finally:
            if temp is not None and temp.exists():
                try:temp.unlink()
                except OSError:pass

    def patch(self,expected,changes):
        if not integer(expected,0,2**53-1) or expected!=self.revision:raise CommandError('stale progress revision')
        if not isinstance(changes,list) or not 1<=len(changes)<=MAX_PATCH:raise CommandError('invalid patch count')
        clean={};changed=[]
        for row in changes:
            if not isinstance(row,list) or len(row)!=2:raise CommandError('invalid patch row')
            key,value=row
            self._validate(key,value)
            if key in clean:raise CommandError('duplicate progress key')
            clean[key]=value
            if key not in self.values or self.values[key]!=value:changed.append([key,value])
        if not changed:return {'changed':False,'revision':self.revision,'entries':[]}
        revision=self.revision+1
        if not integer(revision,0,2**53-1):raise CommandError('revision exhausted')
        new=dict(self.values);new.update(dict(changed))
        self._persist(revision,new)
        self.revision=revision;self.values=new
        delta={'revision':revision,'entries':changed}
        self.deltas.append(delta)
        return {'changed':True,'revision':revision,'entries':[list(e) for e in changed]}

    def page(self,revision,cursor=0,limit=MAX_PAGE):
        if not integer(revision,0,2**53-1) or revision!=self.revision:raise CommandError('page revision changed; restart snapshot')
        if not integer(cursor,0,len(self.values)) or not integer(limit,1,MAX_PAGE):raise CommandError('invalid page cursor or size')
        rows=sorted(self.values.items())[cursor:cursor+limit]
        following=cursor+len(rows)
        return {'revision':revision,'entries':[[k,v] for k,v in rows],
                'next_cursor':following if following<len(self.values) else None}

    def after(self,revision,limit=16):
        if not integer(revision,0,self.revision) or not integer(limit,1,16):raise CommandError('invalid delta request')
        if revision==self.revision:return []
        if not self.deltas or revision<self.deltas[0]['revision']-1:
            raise CommandError('delta history expired; request paged snapshot')
        return [{'revision':d['revision'],'entries':[list(e) for e in d['entries']]} for d in self.deltas if d['revision']>revision][:limit]
