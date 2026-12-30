"""Reviewed native certain-hit #9 all-target reverse action; no caller draws."""
import unittest
import test_reverse_battle as base
import test_reverse_multienemy as multi
import test_reverse_owner_departed as departure
from gameplay import CommandError
from battle_input_queue import BattleInputQueue
from battle_observation import BattleObservation

class ReverseCertainHitTests(unittest.TestCase):
    def pair(self,troop=None,learned=True):
        if troop is None:
            f=base.ReverseBattleTests();f.setUp();f.s.reverse.strict_skill_enabled=True
        else:
            f=multi.Fixture().configure(troop=troop,tier=2 if troop in (68,69,70) else 1)
        f.hfidelity['skills']=[1,2,8,9,14,25,28,30,58,61,62,99]
        f.hfidelity['learned']=[8,9,14,25,28,30,58,61,62,99] if learned else [8,14,25,28,30,58,62,99]
        f.joined();self.stats(f)
        return f
    def stats(self,f,host_hp=80,guest_hp=100,hp=None):
        troop=getattr(f,'troop',None)
        enemies=multi.enemy_rows(troop,hp) if troop else [[1,0,40 if hp is None else hp[0],100,0,0,0,800]]
        f.obs('stats',stats={'actors':[[10,0,guest_hp,100,3,10,0,800],[202,1,host_hp,100,0,10,0,900]],'enemies':enemies})
    def open(self,f,skill,opts=None):
        return f.inp(f.b,'open',input_id=1,actor=202,options=opts if opts is not None else [['skill',skill,[-1]]])
    def choose(self,f,skill,target=-1,**extra):
        return f.inp(f.a,'choose',input_id=1,kind='skill',item=skill,target=target,**extra)
    def test_single_live_zero_mp_native_token_only(self):
        for skill in (9,):
            with self.subTest(skill=skill):
                f=self.pair()
                for bad in ([0],[0,0,0],[-1,0],[-1,-1],[-1,-1,-1],[0,1,2]):
                    with self.assertRaises(CommandError):self.open(f,skill,[['skill',skill,bad]])
                    self.assertIsNone(f.s.reverse.input.pending)
                self.assertTrue(self.open(f,skill))
                with self.assertRaises(CommandError):self.choose(f,skill,0)
                self.assertTrue(self.choose(f,skill,random_targets=[0,0,0],seed=123))
                self.assertEqual(f.s.reverse.input.pending['choice'],['skill',skill,-1])
                self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
                self.assertTrue(f.obs('action',side='actor',subject=202,item=skill))
    def test_multi_and_partial_dead_roster_native_token(self):
        for skill in (9,):
            for troop,hp in ((66,[300,300]),(67,[0,300,300]),(69,[300,300]),(69,[0,300]),(70,[0,300,300])):
                with self.subTest(skill=skill,troop=troop):
                    f=self.pair(troop);self.stats(f,hp=hp)
                    with self.assertRaises(CommandError):self.open(f,skill,[['skill',skill,[1]]])
                    self.assertTrue(self.open(f,skill));self.assertTrue(self.choose(f,skill));self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
    def test_fidelity_and_no_reference_or_other_scope(self):
        f=self.pair(learned=False)
        for skill in (9,):
            with self.assertRaises(CommandError):self.open(f,skill)
        for sid in (8,58,61,62,99):
            with self.assertRaises(CommandError):self.open(f,sid)
        self.assertIsNone(f.s.reverse.input.pending)
        learned=self.pair()
        with self.assertRaises(CommandError):self.open(learned,61)
    def test_no_living_enemy_or_dead_caster_at_open(self):
        for skill in (9,):
            for change in (dict(hp=[0,0]),dict(host_hp=0)):
                with self.subTest(skill=skill,change=change):
                    f=self.pair(66);self.stats(f,**change)
                    with self.assertRaises(CommandError):self.open(f,skill)
    def test_fresh_roster_at_open_choice_finish_and_cancel(self):
        for skill in (9,):
            with self.subTest(skill=skill):
                f=self.pair(66);f.obs('action',side='actor',subject=10,item=1)
                with self.assertRaises(CommandError):self.open(f,skill)
                self.stats(f);self.open(f,skill);self.stats(f,hp=[0,0])
                with self.assertRaises(CommandError):self.choose(f,skill)
                self.assertIsNone(f.s.reverse.input.pending['choice'])
                self.stats(f,hp=[0,300]);self.assertTrue(self.choose(f,skill))
                self.stats(f,hp=[0,0])
                with self.assertRaises(CommandError):f.inp(f.b,'finish',input_id=1,accepted=True)
                self.assertEqual(f.s.reverse.input.pending['choice'],['skill',skill,-1])
                self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=False))
    def test_guest_dead_does_not_remove_living_host_and_departure_excluded(self):
        for skill in (9,):
            with self.subTest(skill=skill):
                f=self.pair(67);self.stats(f,guest_hp=0,hp=[0,0,300]);self.assertTrue(self.open(f,skill))
                d=departure.ReverseOwnerDepartureTests();d.setUp();f=d.f;f.s.reverse.strict_skill_enabled=True
                f.hfidelity['skills']=[1,2,9,14,61];f.hfidelity['learned']=[9,14,61]
                d.depart();f.obs('stats',stats={'actors':[[202,0,80,100,0,10,0,900]],'enemies':[[1,0,40,100,0,0,0,800]]})
                with self.assertRaises(CommandError):self.open(f,skill)
                self.assertTrue(self.open(f,14,[['skill',14,[0]]]))
    def test_ordinary_native_authority_wire_accepts_only_offered_no_selection(self):
        # Original host-native path already exposes scope2 as [-1].
        # The guest peer cannot replace the token by explicit indices or draws.
        for skill in (9,):
            q=BattleInputQueue();ob=BattleObservation()
            ob.apply({'seq':1,'event':'start','troop':1})
            self.assertTrue(q.open(1,{'input_id':1,'actor':7,'options':[['skill',skill,[-1]]]},ob,{1,2}))
            for bad in (0,1,True,[0,1,2]):
                with self.assertRaises(CommandError):
                    q.choose(2,{'input_id':1,'kind':'skill','item':skill,'target':bad},ob,{1,2})
            self.assertTrue(q.choose(2,{'input_id':1,'kind':'skill','item':skill,'target':-1,'seed':100,'random_targets':[1,1,1]},ob,{1,2}))
            self.assertEqual(q.pending['choice'],['skill',skill,-1])
            self.assertTrue(q.finish(1,{'input_id':1,'accepted':True},ob,{1,2}))

if __name__=='__main__':unittest.main()
