"""Original synthetic co-op gameplay model, NOT the Black Souls II rules.

Server owns world state and battle outcomes. Later RGSS integration replaces
these placeholder rules and maps approved game events to stable identifiers.
"""
import copy
import json
import os
import re
import secrets
import tempfile
from pathlib import Path
from protocol import integer

MAX_FLAGS = 24
KEY = re.compile(r'[a-zA-Z0-9_.-]{1,32}\Z')
ENCOUNTER = 'prototype.training'

class CommandError(ValueError):
    pass

def key_ok(key):
    return isinstance(key,str) and bool(KEY.fullmatch(key))

def validate_world(world):
    if not isinstance(world,dict) or set(world)!={'schema','revision','flags','completed'}:
        raise CommandError('invalid save shape')
    if type(world['schema']) is not int or world['schema']!=1 or not integer(world['revision'],0,2**53-1):
        raise CommandError('unsupported save schema or revision')
    flags=world['flags']
    completed=world['completed']
    if not isinstance(flags,dict) or len(flags)>MAX_FLAGS or any(not key_ok(k) or type(v) is not bool for k,v in flags.items()):
        raise CommandError('invalid save flags')
    if not isinstance(completed,list) or len(completed)>1 or any(v!=ENCOUNTER for v in completed):
        raise CommandError('invalid completed encounters')
    return world

class World:
    def __init__(self,path=None):
        self.path=Path(path) if path else None
        self.state={'schema':1,'revision':0,'flags':{},'completed':[]}
        if self.path and self.path.exists():
            try:
                with self.path.open('rb') as f:
                    raw=f.read(8193)
                if len(raw)>8192:raise CommandError('save too large')
                self.state=validate_world(json.loads(raw))
            except (OSError,ValueError,UnicodeError) as e:
                raise CommandError(f'cannot load save; original left unchanged: {e}') from e

    def _commit(self,new):
        new=copy.deepcopy(new)
        new['revision']=self.state['revision']+1
        validate_world(new)
        if self.path is not None:
            tmp=None
            try:
                with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,
                                                 prefix=self.path.name+'.',suffix='.tmp',delete=False) as f:
                    tmp=Path(f.name)
                    json.dump(new,f,ensure_ascii=True,allow_nan=False,sort_keys=True)
                    f.write('\n');f.flush();os.fsync(f.fileno())
                os.replace(tmp,self.path)
            except OSError as e:
                raise CommandError('save failed; prior progress retained') from e
            finally:
                if tmp is not None and tmp.exists():
                    try:tmp.unlink()
                    except OSError:pass
        self.state=new

    def set_flag(self,key,value,expected):
        if not key_ok(key) or type(value) is not bool or not integer(expected,0,2**53-1):
            raise CommandError('invalid flag update')
        if expected!=self.state['revision']:
            raise CommandError('stale world revision')
        if key not in self.state['flags'] and len(self.state['flags'])>=MAX_FLAGS:
            raise CommandError('prototype flag limit reached')
        if self.state['flags'].get(key) is value:
            return False
        new=copy.deepcopy(self.state);new['flags'][key]=value
        self._commit(new)
        return True

    def complete(self,encounter):
        if encounter!=ENCOUNTER:
            raise CommandError('unknown encounter')
        if encounter in self.state['completed']:
            return False
        new=copy.deepcopy(self.state);new['completed'].append(encounter)
        self._commit(new)
        return True

class Battle:
    """Tiny turn barrier: living players each submit one action per round."""
    def __init__(self):
        self.id=secrets.token_hex(8)
        self.turn=1
        self.status='active'
        self.enemy_hp=36
        self.hp={1:30,2:30}
        self.actions={}
        self.last=[]

    def snapshot(self,online):
        return {'id':self.id,'encounter':ENCOUNTER,'turn':self.turn,'status':self.status,
                'paused':self.status=='active' and not all(i in online for i in (1,2)),
                'enemy_hp':self.enemy_hp,'players':[{'id':i,'hp':self.hp[i],
                    'ready':i in self.actions} for i in (1,2)],'last':self.last}

    def submit(self,slot,battle_id,turn,action,online):
        if self.status!='active' or battle_id!=self.id or type(turn) is not int or turn!=self.turn:
            raise CommandError('stale or inactive battle turn')
        if not all(i in online for i in (1,2)):
            raise CommandError('battle paused: both players must be online')
        if self.hp[slot]<=0:
            raise CommandError('defeated player cannot act')
        if slot in self.actions:
            if self.actions[slot]==action:
                return False
            raise CommandError('action already locked')
        if action not in ('attack','guard'):
            raise CommandError('unknown action')
        self.actions[slot]=action
        if not all(i in self.actions for i,hp in self.hp.items() if hp>0):
            return True
        self.last=[]
        for i in (1,2):
            if self.actions.get(i)=='attack' and self.enemy_hp>0:
                damage=min(12,self.enemy_hp);self.enemy_hp-=damage
                self.last.append({'actor':i,'damage':damage})
        if self.enemy_hp<=0:
            self.status='won'
        else:
            for i in (1,2):
                if self.hp[i]>0:
                    damage=min(2 if self.actions.get(i)=='guard' else 8,self.hp[i])
                    self.hp[i]-=damage;self.last.append({'target':i,'damage':damage})
            if all(hp<=0 for hp in self.hp.values()):
                self.status='lost'
        self.actions={}
        if self.status=='active':self.turn+=1
        return True
