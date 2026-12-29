import unittest
import test_reverse_battle as base
from gameplay import CommandError

class ReverseScopeSkillsTests(unittest.TestCase):
    def pair(self):
        f=base.ReverseBattleTests();f.setUp();f.s.reverse.strict_skill_enabled=True
        f.hfidelity['skills']=[1,2,14,15,25,33,34]
        f.hfidelity['learned']=[14,15,25,33,34]
        f.joined()
        return f
    def open(self,f,opts):
        return f.inp(f.b,'open',input_id=1,actor=202,options=opts)
    def test_exact_native_all_targets_no_explicit_index(self):
        f=self.pair()
        for opts in ([['skill',15,[0]]],[['skill',25,[0]]],[['skill',15,[0,1]]]):
            with self.assertRaises(CommandError):self.open(f,opts)
        self.assertTrue(self.open(f,[['skill',15,[-1]],['skill',25,[-1]]]))
    def test_all_living_heal_requires_actual_wounded_living_roster(self):
        f=self.pair();f.stats(host=100)
        with self.assertRaises(CommandError):self.open(f,[['skill',15,[-1]]])
        f.stats(host=80,guest=0)
        self.assertTrue(self.open(f,[['skill',15,[-1]],['skill',25,[-1]]]))
