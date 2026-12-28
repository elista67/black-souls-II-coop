import unittest
from battle_observation import BattleObservation,encode_observation
from battle_command_ipc import parse_battle_command
from battle_input_queue import BattleInputQueue
from gameplay import CommandError
class BattleParticipationTests(unittest.TestCase):
    def test_solo_then_join_and_input(self):
        obs=BattleObservation();q=BattleInputQueue()
        start=parse_battle_command('battle_observe',['1','start','4','51','20','30','0']);obs.apply(start)
        self.assertIn('P\t51\t20\t30\t0',encode_observation({'battle_observation':obs.snapshot({1,2})},'online',2))
        choice={'input_id':1,'actor':201,'options':[['skill',1,[0]]]}
        with self.assertRaises(CommandError):q.open(1,choice,obs,{1,2})
        obs.apply(parse_battle_command('battle_observe',['2','join','201']))
        q.open(1,choice,obs,{1,2});self.assertEqual(q.pending['actor'],201)
        self.assertIn('P\t51\t20\t30\t201',encode_observation({'battle_observation':obs.snapshot({1,2})},'online',2))
        with self.assertRaises(CommandError):obs.apply({'seq':3,'event':'join','guest_actor':202})
        obs.apply({'seq':3,'event':'end','result':0});obs.apply({'seq':4,'event':'start','troop':4,'location':[51,20,30],'guest_actor':201})
        self.assertEqual(obs.guest_actor,201)
        with self.assertRaises(CommandError):obs.apply({'seq':5,'event':'join','guest_actor':202})
    def test_invalid_origin_rejected(self):
        obs=BattleObservation()
        for loc in ([0,1,1],[51,-1,1],[51,1], 'bad'):
            with self.assertRaises(CommandError):obs.apply({'seq':1,'event':'start','troop':1,'location':loc,'guest_actor':0})
        self.assertEqual(obs.seq,0)

    def test_guest_escape_option_and_independent_leave(self):
        obs=BattleObservation();q=BattleInputQueue()
        obs.apply({'seq':1,'event':'start','troop':1,'location':[51,25,61],'guest_actor':201})
        opts={'input_id':1,'actor':201,'options':[['escape',0,[-1]],['skill',1,[0]]]}
        parsed=parse_battle_command('battle_input_open',['1','201','escape:0:-1;skill:1:0'])
        self.assertEqual(parsed,opts)
        q.open(1,opts,obs,{1,2})
        with self.assertRaises(CommandError):q.choose(2,{'input_id':1,'kind':'escape','item':0,'target':0},obs,{1,2})
        q.choose(2,{'input_id':1,'kind':'escape','item':0,'target':-1},obs,{1,2})
        q.finish(1,{'input_id':1,'accepted':True},obs,{1,2})
        obs.apply({'seq':2,'event':'escape_failed','guest_actor':201})
        self.assertEqual(obs.guest_actor,201)
        self.assertIn('R\t2\t201\t0',encode_observation({'battle_observation':obs.snapshot({1,2})},'online',2))
        obs.apply({'seq':3,'event':'leave','guest_actor':201})
        self.assertEqual(obs.state,'active');self.assertEqual(obs.guest_actor,0)
        self.assertIn('P\t51\t25\t61\t0',encode_observation({'battle_observation':obs.snapshot({1,2})},'online',2))
        obs.apply({'seq':4,'event':'join','guest_actor':201})
        self.assertEqual(obs.guest_actor,201)

    def test_host_escape_preserves_guest_battle_and_input(self):
        obs=BattleObservation();q=BattleInputQueue()
        obs.apply({'seq':1,'event':'start','troop':1,'location':[51,25,61],'guest_actor':0})
        with self.assertRaises(CommandError):obs.apply({'seq':2,'event':'host_leave'})
        obs.apply({'seq':2,'event':'join','guest_actor':201})
        obs.apply(parse_battle_command('battle_observe',['3','host_leave']))
        self.assertTrue(obs.host_left);self.assertEqual(obs.state,'active');self.assertEqual(obs.guest_actor,201)
        q.open(1,{'input_id':1,'actor':201,'options':[['skill',1,[0]]]},obs,{1,2})
        q.choose(2,{'input_id':1,'kind':'skill','item':1,'target':0},obs,{1,2})
        self.assertIn('H\t1',encode_observation({'battle_observation':obs.snapshot({1,2})},'online',2))
        obs.apply({'seq':4,'event':'end','result':0});obs.apply({'seq':5,'event':'start','troop':1,'location':[51,25,61],'guest_actor':0})
        self.assertFalse(obs.host_left)

    def test_guest_solo_start_and_host_late_join(self):
        obs=BattleObservation()
        msg=parse_battle_command('battle_observe',['1','start','4','51','18','46','201','1'])
        obs.apply(msg);self.assertEqual(obs.guest_actor,201);self.assertTrue(obs.host_left)
        obs.apply(parse_battle_command('battle_observe',['2','host_join']))
        self.assertFalse(obs.host_left);self.assertEqual(obs.state,'active')
        with self.assertRaises(CommandError):obs.apply({'seq':3,'event':'host_join'})

    def test_audio_metadata_is_only_bounded_local_cue(self):
        obs=BattleObservation();obs.apply({'seq':1,'event':'start','troop':1})
        cmd=parse_battle_command('battle_observe',['2','audio','5465737442676d','80','100']);obs.apply(cmd)
        self.assertIn('M\t5465737442676d\t80\t100',encode_observation({'battle_observation':obs.snapshot({1,2})},'online',2))
        for name in ['../bad','C:/bad','x'*41]:
            with self.assertRaises(CommandError):obs.apply({'seq':3,'event':'audio','name':name,'volume':80,'pitch':100})
