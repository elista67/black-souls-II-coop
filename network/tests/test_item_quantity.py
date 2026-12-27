import unittest
from battle_input_queue import BattleInputQueue,encode_input
from battle_observation import BattleObservation
from battle_command_ipc import parse_battle_command
from gameplay import CommandError
class ItemQuantityTest(unittest.TestCase):
    def test_quantity_and_host_validation(self):
        ob=BattleObservation();ob.apply({'seq':1,'event':'start','troop':1})
        q=BattleInputQueue()
        opening=parse_battle_command('battle_input_open',['1','201','skill:1:0;item:5:0,1:7'])
        self.assertEqual(opening['options'],[['skill',1,[0]],['item',5,[0,1],7]])
        for row in (['item',5,[0],0],['item',5,[0],True],['skill',5,[0],7]):
            with self.assertRaises(CommandError):q.open(1,dict(opening,options=[row]),ob,{1,2})
        q.open(1,opening,ob,{1,2})
        self.assertIn('O\titem\t5\t0,1\t7',encode_input({'battle_input':q.snapshot({1,2})},'online',2))
        self.assertEqual(q.page({'input_id':1,'cursor':1})['options'],[['item',5,[0,1],7]])
        msg={'input_id':1,'kind':'item','item':5,'target':1}
        with self.assertRaises(CommandError):q.choose(2,dict(msg,item=6),ob,{1,2})
        q.choose(2,msg,ob,{1,2})
        with self.assertRaises(CommandError):q.choose(2,msg,ob,{1,2})
