"""Candidate skill 28 (reviewed single-enemy MP6) strict protocol tests."""
import unittest
import test_reverse_battle as base
from gameplay import CommandError

class ReverseSkill28Tests(unittest.TestCase):
    def pair(self, learned=True):
        f=base.ReverseBattleTests();f.setUp();f.s.reverse.strict_skill_enabled=True
        f.hfidelity['skills']=[1,2,14,28,33,99]
        f.hfidelity['learned']=[14,28,33,99] if learned else [14,33,99]
        f.joined()
        return f

    def stats(self,f,mp=6,host_hp=80,guest_hp=100,enemy_hp=40):
        f.obs('stats',stats={'actors':[[10,0,guest_hp,100,3,10,0,800],
                                     [202,1,host_hp,100,mp,10,0,900]],
                             'enemies':[[1,0,enemy_hp,100,0,0,0,800]]})

    def open(self,f,options=None):
        return f.inp(f.b,'open',input_id=1,actor=202,options=options or [['skill',28,[0]]])

    def choose(self,f,target=0):
        return f.inp(f.a,'choose',input_id=1,kind='skill',item=28,target=target)

    def test_exact_native_target_and_resolution(self):
        f=self.pair();self.stats(f)
        self.assertTrue(self.open(f,[['skill',1,[0]],['skill',14,[0]],['skill',28,[0]]]))
        self.assertTrue(self.choose(f))
        self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
        f.obs('action',side='actor',subject=202,item=28)
        self.assertEqual(f.s.reverse.observed.actions[-1]['item'],28)

    def test_wrong_scope_forgery_duplicate_and_unlearned(self):
        f=self.pair();self.stats(f)
        for options in ([['skill',28,[-1]]],[['skill',28,[1]]],[['skill',28,[0,0]]],
                        [['skill',28,[0]],['skill',28,[0]]],[['skill',99,[0]]]):
            with self.subTest(options=options),self.assertRaises(CommandError):self.open(f,options)
            self.assertIsNone(f.s.reverse.input.pending)
        g=self.pair(False);self.stats(g)
        with self.assertRaises(CommandError):self.open(g)

    def test_insufficient_mp_dead_caster_or_no_alive_enemy(self):
        for change in (dict(mp=5),dict(host_hp=0),dict(enemy_hp=0)):
            with self.subTest(change=change):
                f=self.pair();self.stats(f,**change)
                with self.assertRaises(CommandError):self.open(f)
                self.assertIsNone(f.s.reverse.input.pending)

    def test_fresh_observation_needed_even_after_valid_roster(self):
        f=self.pair();self.stats(f)
        f.obs('action',side='actor',subject=10,item=1)
        with self.assertRaises(CommandError):self.open(f)
        self.stats(f)
        self.assertTrue(self.open(f))
        with self.assertRaises(CommandError):self.choose(f,-1)
        self.assertTrue(self.choose(f))

    def test_live_seen_target_mp_revalidated_at_choice_and_acceptance(self):
        for change in (dict(mp=5),dict(enemy_hp=0)):
            with self.subTest(change=change):
                f=self.pair();self.stats(f);self.open(f)
                self.stats(f,**change)
                with self.assertRaises(CommandError):self.choose(f)
                self.assertIsNone(f.s.reverse.input.pending['choice'])
                self.stats(f);self.choose(f);self.stats(f,**change)
                with self.assertRaises(CommandError):f.inp(f.b,'finish',input_id=1,accepted=True)
                self.assertEqual(f.s.reverse.input.pending['choice'],['skill',28,0])
                self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=False))

    def test_guest_dead_does_not_remove_living_host_spell(self):
        f=self.pair();self.stats(f,guest_hp=0)
        self.assertTrue(self.open(f))

    def test_owner_departure_excludes_new_skill_only(self):
        import test_reverse_owner_departed as dep
        d=dep.ReverseOwnerDepartureTests();d.setUp();f=d.f
        f.s.reverse.strict_skill_enabled=True
        f.hfidelity['skills']=[1,2,14,28,33];f.hfidelity['learned']=[14,28,33]
        d.depart()
        f.obs('stats',stats={'actors':[[202,0,80,100,6,10,0,900]],
                             'enemies':[[1,0,40,100,0,0,0,800]]})
        with self.assertRaises(CommandError):self.open(f)
        self.assertTrue(self.open(f,[['skill',14,[0]]]))
