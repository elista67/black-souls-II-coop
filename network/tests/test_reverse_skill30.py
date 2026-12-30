"""Candidate original skill30 (element10 MP12 all living enemies)."""
import unittest
import test_reverse_multienemy as multi
import test_reverse_owner_departed as departure
from gameplay import CommandError

class ReverseSkill30Tests(unittest.TestCase):
    def pair(self,troop=66,learned=True):
        f=multi.Fixture().configure(troop=troop)
        f.hfidelity['skills']=[1,2,14,25,28,30,33,99]
        f.hfidelity['learned']=[14,25,28,30,33,99] if learned else [14,25,28,33,99]
        f.hfidelity['params'][1]=120
        f.joined();self.stats(f)
        return f

    def stats(self,f,mp=12,host_hp=80,guest_hp=100,hp=None):
        f.obs('stats',stats={'actors':[[10,0,guest_hp,100,3,10,0,800],
                                     [202,1,host_hp,100,mp,120,0,900]],
                             'enemies':multi.enemy_rows(f.troop,hp)})

    def open(self,f,opts=None):
        return f.inp(f.b,'open',input_id=1,actor=202,options=opts if opts is not None else [['skill',30,[-1]]])

    def choose(self,f,target=-1):
        return f.inp(f.a,'choose',input_id=1,kind='skill',item=30,target=target)

    def test_native_all_enemies_token_not_index_list(self):
        for troop,alive in ((66,[300,300]),(67,[0,300,300])):
            with self.subTest(troop=troop):
                f=self.pair(troop);self.stats(f,hp=alive)
                for invalid in ([0],[1],[0,1],[-1,0],[-1,-1]):
                    with self.assertRaises(CommandError):self.open(f,[['skill',30,invalid]])
                    self.assertIsNone(f.s.reverse.input.pending)
                self.assertTrue(self.open(f))
                for target in (0,1):
                    with self.assertRaises(CommandError):self.choose(f,target)
                self.assertTrue(self.choose(f))
                self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
                self.assertTrue(f.obs('action',side='actor',subject=202,item=30))
                self.assertEqual(f.s.reverse.observed.actions[-1]['item'],30)

    def test_learned_effective_fidelity_and_unreviewed_scope(self):
        f=self.pair(learned=False)
        with self.assertRaises(CommandError):self.open(f)
        with self.assertRaises(CommandError):self.open(f,[['skill',99,[-1]]])
        f=self.pair();self.assertTrue(self.open(f,[['skill',25,[-1]],['skill',30,[-1]]]))

    def test_insufficient_mp_dead_caster_and_no_living_enemy(self):
        for change in (dict(mp=11),dict(host_hp=0),dict(hp=[0,0])):
            with self.subTest(change=change):
                f=self.pair();self.stats(f,**change)
                with self.assertRaises(CommandError):self.open(f)
                self.assertIsNone(f.s.reverse.input.pending)

    def test_revalidate_fresh_mana_and_alive_targets_at_choose_finish(self):
        for change in (dict(mp=11),dict(hp=[0,0])):
            with self.subTest(change=change):
                f=self.pair();self.open(f);self.stats(f,**change)
                with self.assertRaises(CommandError):self.choose(f)
                self.assertIsNone(f.s.reverse.input.pending['choice'])
                self.stats(f);self.assertTrue(self.choose(f));self.stats(f,**change)
                with self.assertRaises(CommandError):f.inp(f.b,'finish',input_id=1,accepted=True)
                self.assertEqual(f.s.reverse.input.pending['choice'],['skill',30,-1])
                self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=False))

    def test_fresh_stats_and_living_host_even_if_guest_dead(self):
        f=self.pair();f.obs('action',side='actor',subject=10,item=1)
        with self.assertRaises(CommandError):self.open(f)
        self.stats(f,guest_hp=0,hp=[0,300]);self.assertTrue(self.open(f))

    def test_remaining_enemy_after_offered_roster_change_uses_native_token(self):
        f=self.pair(67);self.open(f)
        self.stats(f,hp=[0,0,300]);self.assertTrue(self.choose(f))
        self.stats(f,hp=[0,0,200]);self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))

    def test_owner_departure_excludes_new_skill_only(self):
        d=departure.ReverseOwnerDepartureTests();d.setUp();f=d.f
        f.s.reverse.strict_skill_enabled=True
        f.hfidelity['skills']=[1,2,14,25,30,33];f.hfidelity['learned']=[14,25,30,33]
        f.hfidelity['params'][1]=120
        d.depart();f.obs('stats',stats={'actors':[[202,0,80,100,12,120,0,900]],
                                      'enemies':[[1,0,40,100,0,0,0,800]]})
        with self.assertRaises(CommandError):self.open(f)
        self.assertTrue(self.open(f,[['skill',14,[0]]]))
