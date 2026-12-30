import json
import unittest
from server import Session,Player
from gameplay import Battle,MAX_FLAGS
from protocol import SNAPSHOT_FRAME
from battle_input_queue import MAX_OPTIONS,MAX_TARGETS
from battle_observation import MAX_HISTORY

class SnapshotResumeBudgetTest(unittest.TestCase):
    def test_maximum_bounded_observation_and_input_with_both_unconfirmed_fit_frame(self):
        s=Session()
        for i in (1,2):
            p=Player(i,'A'*24,'internal',writer=object(),pos={'map_id':999999,'x':99999,'y':99999,'direction':8,'seq':9007199254740991})
            p.position_confirmed=False
            p.avatar={'actor':999999,'class_id':999999,'level':999,'name':'A'*40,'graphic':'B'*40,'index':7}
            s.players[i]=p
        for i in range(MAX_FLAGS):
            s.world.state['flags'][f'flag{i:02d}'+('x'*26)]=True
        s.world.state['revision']=9007199254740991
        s.revision=9007199254740991
        s.battle=Battle()
        s.observed_battle.apply({'seq':1,'event':'start','troop':999999,'location':[999999,99999,99999],'guest_actor':999999,'host_left':True})
        for i in range(2,2+MAX_HISTORY):
            s.observed_battle.apply({'seq':i,'event':'action','side':'enemy','subject':999999,'item':999999})
        seq=2+MAX_HISTORY
        s.observed_battle.apply({'seq':seq,'event':'stats','stats':{'actors':[[999999-i,i,999999999,999999999,999999999,999999999,100,1000] for i in range(4)],'enemies':[[999999-i,i,999999999,999999999,999999999,999999999,100,1000] for i in range(8)]}})
        s.observed_battle.apply({'seq':seq+1,'event':'escape_failed','guest_actor':999999})
        s.observed_battle.apply({'seq':seq+2,'event':'audio','name':'B'*40,'volume':100,'pitch':150})
        options=[['skill',999999-i,list(range(56,56+MAX_TARGETS))] for i in range(MAX_OPTIONS)]
        s.battle_input.open(1,{'input_id':1,'actor':999999,'options':options},s.observed_battle,{1,2})
        s.battle_input.choose(2,{'input_id':1,'kind':'skill','item':999999,'target':63},s.observed_battle,{1,2})
        raw=json.dumps(s.snapshot(),ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')+b'\n'
        self.assertEqual(raw.count(b'"position_ready":false'),2)
        self.assertLessEqual(len(raw),SNAPSHOT_FRAME,len(raw))
        print('Worst representative bounded snapshot bytes:',len(raw))


