import unittest
import test_reverse_battle as base
from gameplay import CommandError
from server import Session

class ReverseItem1Tests(unittest.TestCase):
    def pair(self):
        f=base.ReverseBattleTests();f.setUp()
        f.s.reverse.strict_skill_enabled=True;f.s.reverse.item1_enabled=True
        f.joined()
        return f
    def attempt(self,f):
        f.inp(f.b,'open',input_id=1,actor=202,options=[['item',1,[1],3]])
        f.inp(f.a,'choose',input_id=1,kind='item',item=1,target=1)
        f.inp(f.b,'finish',input_id=1,accepted=True)
    def proof(self,f,**changes):
        a=f.s.reverse.item_attempt
        fields=dict(offer_id=1,observation_seq=f.s.reverse.observed.seq,input_id=1,actor=202,item=1,target=1,old_qty=3,new_qty=2,
                    action_seq=a['action_seq'],hp_before=80,hp_after=90,ap_before=900,ap_after=900,quick_count_before=0,quick_count_after=1,
                    native_item=True,native_quick=True)
        return f.cmd(f.b,'reverse_item_used',**(fields|changes)),fields
    def test_native_quick_item_escrow_exact_once(self):
        self.assertFalse(Session().reverse.item1_enabled)
        with self.assertRaises(ValueError):Session(reverse_item1=True)
        f=self.pair();self.attempt(f)
        with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=2,actor=202,options=[['skill',1,[0]]])
        with self.assertRaises(CommandError):f.obs('action',side='actor',subject=10,item=1)
        f.obs('action',side='actor',subject=202,item=1);f.stats(host=90)
        for changes in (dict(old_qty=2),dict(new_qty=3),dict(target=0),dict(hp_after=91),dict(ap_after=0),dict(quick_count_after=2),dict(native_quick=False)):
            with self.assertRaises(CommandError):self.proof(f,**changes)
        changed,fields=self.proof(f);self.assertTrue(changed)
        self.assertFalse(f.cmd(f.b,'reverse_item_used',**fields))
        result=f.s.world_query(dict(type='reverse_current_bag',lease_id=1,offer_id=1),slot=1)
        self.assertEqual(result['item_revision'],1);self.assertIn(['item',1,2],result['bag']['entries'])
        self.assertEqual(f.s.guest_bag.revision,1);self.assertEqual(f.s.guest_bag.bag,f.gbag)
        self.assertIn(['item',1,3],f.s.reverse.offer['bag']['entries'])
        status=f.s.world_query(dict(type='reverse_item_status',lease_id=1,offer_id=1),slot=1)
        self.assertEqual((status['item_revision'],status['pending_input_id'],status['last_input_id'],status['last_action_seq']),(1,0,1,fields['action_seq']))
    def test_only_wounded_self_and_current_quantity(self):
        f=self.pair()
        for opts in ([['item',1,[0],3]],[['item',1,[1],2]],[['item',2,[1],3]],[['item',1,[1]]]):
            with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=1,actor=202,options=opts)
        f.stats(host=100)
        with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=1,actor=202,options=[['item',1,[1],3]])
    def test_unproved_item_blocks_native_end(self):
        f=self.pair();self.attempt(f)
        with self.assertRaises(CommandError):f.obs('end',result=0)
        self.assertFalse(f.s.progress.values.get('ss.51.13.D'))
        self.assertEqual(f.s.reverse.item_revision,0)
