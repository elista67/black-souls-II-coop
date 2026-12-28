import unittest
from battle_observation import BattleObservation
from battle_input_queue import BattleInputQueue
from gameplay import CommandError

class DeathSpectatorTests(unittest.TestCase):
    def setUp(self):
        self.obs=BattleObservation()
        self.q=BattleInputQueue()
        self.obs.apply({'seq':1,'event':'start','troop':1,'guest_actor':201,'location':[51,18,46]})
        self.offer={'input_id':1,'actor':201,'options':[['skill',1,[0]],['skill',33,[0]]]}
        self.choose={'input_id':1,'kind':'skill','item':1,'target':0}
    def stats(self,host_hp,guest_hp):
        self.obs.apply({'seq':self.obs.seq+1,'event':'stats','stats':{
            'actors':[[10,0,host_hp,100,10,10,0,0],[201,1,guest_hp,100,10,10,0,0]],
            'enemies':[[1,0,100,100,0,0,0,0]]}})
    def test_guest_dead_cannot_open_input_and_remains_participant(self):
        self.stats(100,0)
        self.assertEqual(self.obs.state,'active')
        self.assertEqual(self.obs.guest_actor,201)
        with self.assertRaises(CommandError):self.q.open(1,self.offer,self.obs,{1,2})
        self.stats(100,25)
        self.q.open(1,self.offer,self.obs,{1,2})
        self.q.choose(2,self.choose,self.obs,{1,2})
    def test_death_during_pending_input_rejects_stale_choice_and_allows_host_cancel(self):
        self.stats(100,100)
        self.q.open(1,self.offer,self.obs,{1,2})
        self.stats(100,0)
        with self.assertRaises(CommandError):self.q.choose(2,self.choose,self.obs,{1,2})
        self.q.finish(1,{'input_id':1,'accepted':False},self.obs,{1,2})
        self.stats(100,40)
        self.q.open(1,dict(self.offer,input_id=2),self.obs,{1,2})
        with self.assertRaises(CommandError):self.q.choose(2,self.choose,self.obs,{1,2})
        self.q.choose(2,dict(self.choose,input_id=2),self.obs,{1,2})
    def test_dead_guest_selected_before_death_cannot_commit_after_death(self):
        self.stats(100,100);self.q.open(1,self.offer,self.obs,{1,2});self.q.choose(2,self.choose,self.obs,{1,2})
        self.stats(100,0)
        with self.assertRaises(CommandError):self.q.finish(1,{'input_id':1,'accepted':True},self.obs,{1,2})
        self.q.finish(1,{'input_id':1,'accepted':False},self.obs,{1,2})
    def test_predeath_request_remains_invalid_after_revive(self):
        self.stats(100,100);self.q.open(1,self.offer,self.obs,{1,2})
        self.stats(100,0);self.stats(100,35)
        with self.assertRaises(CommandError):self.q.choose(2,self.choose,self.obs,{1,2})
        self.q.finish(1,{'input_id':1,'accepted':False},self.obs,{1,2})
        self.q.open(1,dict(self.offer,input_id=2),self.obs,{1,2})
        self.q.choose(2,dict(self.choose,input_id=2),self.obs,{1,2})
    def test_dead_host_does_not_block_guest_or_native_raise(self):
        self.stats(0,100)
        self.q.open(1,self.offer,self.obs,{1,2})
        self.q.choose(2,dict(self.choose,item=33),self.obs,{1,2})
        self.q.finish(1,{'input_id':1,'accepted':True},self.obs,{1,2})
        self.stats(35,100)
        self.assertEqual(self.obs.state,'active')
        self.assertFalse(self.obs.host_left)
    def test_both_dead_does_not_synthesize_new_battle_result(self):
        self.stats(0,0);self.assertEqual(self.obs.state,'active')
        self.obs.apply({'seq':self.obs.seq+1,'event':'end','result':2})
        self.assertEqual(self.obs.state,'ended');self.assertEqual(self.obs.result,2)
