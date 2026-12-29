import unittest
import test_reverse_battle as base
from gameplay import CommandError
from server import Session

class ReverseStrictSkillTests(unittest.TestCase):
    def setup_pair(self,learned=True,parity=False):
        f=base.ReverseBattleTests();f.setUp()
        f.s.reverse.strict_skill_enabled=True
        f.s.reverse.parity_enabled=parity
        f.hfidelity['skills']=[1,2,14,33,34,99]
        f.hfidelity['learned']=[14,33,34,99] if learned else [33,34,99]
        f.joined()
        return f
    def open(self,f,opts):
        return f.inp(f.b,'open',input_id=1,actor=202,options=opts)
    def test_strict_skill_opt_in_and_native_skill14(self):
        self.assertFalse(Session().reverse.strict_skill_enabled)
        f=self.setup_pair()
        self.assertTrue(self.open(f,[['skill',1,[0]],['skill',2,[-1]],['skill',14,[0]]]))
        self.assertTrue(f.inp(f.a,'choose',input_id=1,kind='skill',item=14,target=0))
    def test_strict_reject_unreviewed_or_wrong_scope_and_unlearned(self):
        f=self.setup_pair()
        for opts in ([['skill',99,[0]]],[['skill',14,[-1]]],[['skill',14,[1]]],[['skill',2,[0]]],[['item',1,[0]]],[['skill',33,[0]]],[['skill',34,[-1]]]):
            with self.assertRaises(CommandError):self.open(f,opts)
        g=self.setup_pair(False)
        with self.assertRaises(CommandError):self.open(g,[['skill',14,[0]]])
    def test_raise_only_current_dead_ally_and_escape_only_parity(self):
        f=self.setup_pair(parity=True);f.stats(host=80,guest=0)
        self.assertTrue(self.open(f,[['skill',33,[0]],['skill',34,[-1]],['escape',0,[-1]]]))
        g=self.setup_pair()
        with self.assertRaises(CommandError):self.open(g,[['escape',0,[-1]]])
