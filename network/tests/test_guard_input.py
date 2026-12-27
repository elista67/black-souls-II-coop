import unittest
from battle_input_queue import BattleInputQueue,encode_input
from battle_observation import BattleObservation
from battle_command_ipc import parse_battle_command
from gameplay import CommandError
class GuardInputTest(unittest.TestCase):
    def test_guard_has_no_target_and_exactly_once(self):
        ob=BattleObservation()
        ob.apply({'seq':1,'event':'start','troop':1})
        q=BattleInputQueue()
        opening=parse_battle_command('battle_input_open',['1','201','skill:1:0,1;skill:2:-1'])
        self.assertEqual(opening['options'],[['skill',1,[0,1]],['skill',2,[-1]]])
        q.open(1,opening,ob,{1,2})
        guard=parse_battle_command('battle_input_choose',['1','skill','2','-1'])
        with self.assertRaises(CommandError):q.choose(2,dict(guard,target=0),ob,{1,2})
        with self.assertRaises(CommandError):q.choose(1,guard,ob,{1,2})
        self.assertTrue(q.choose(2,guard,ob,{1,2}))
        self.assertIn('S\tskill\t2\t-1',encode_input({'battle_input':q.snapshot({1,2})},'online',1))
        with self.assertRaises(CommandError):q.choose(2,guard,ob,{1,2})
        q.finish(1,{'input_id':1,'accepted':True},ob,{1,2})
        self.assertIsNone(q.pending)
