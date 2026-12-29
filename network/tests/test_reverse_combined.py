import unittest
import test_reverse_owner_departed as owner
import test_reverse_item1 as item
from gameplay import CommandError
from guest_bag import validate_bag

class ReverseCombinedTests(unittest.TestCase):
    def setUp(self):
        self.o=owner.ReverseOwnerDepartureTests();self.o.setUp();self.f=self.o.f;self.s=self.o.s
        self.s.reverse.strict_skill_enabled=True;self.s.reverse.item1_enabled=True;self.s.reverse.partial_death_enabled=True
        self.i=item.ReverseItem1Tests()
        self.o.joined()
    def spend(self):
        self.i.attempt(self.f)
        self.f.obs('action',side='actor',subject=202,item=1)
        self.f.stats(host=90,guest=70)
        changed,fields=self.i.proof(self.f);self.assertTrue(changed)
        self.assertFalse(self.f.cmd(self.f.b,'reverse_item_used',**fields))
        return fields
    def bag(self):
        return self.s.world_query(dict(type='reverse_current_bag',lease_id=1,offer_id=1),slot=1)
    def depart(self):
        self.o.intent();value=self.o.report();self.f.cmd(self.f.b,'reverse_owner_escape_report',**value)
    def rejoin(self):
        self.o.move(51,24,46,2);self.o.move(51,23,46,3)
        self.o.prepare();self.f.cmd(self.f.b,'reverse_owner_rejoin_applied',**self.o.applied())
    def test_pending_item_rejects_all_native_transitions_and_end(self):
        self.i.attempt(self.f)
        for operation in (self.o.intent,lambda:self.o.prepare(),
                          lambda:self.f.obs('end',result=0),
                          lambda:self.f.obs('defeat_proof',native_death=True,native_event=13,host_actor=202),
                          lambda:self.f.obs('partial_victory_proof',dead_actor=10,host_actor=202,native_event=13,native_victory=True),
                          lambda:self.f.obs('host_only_victory_proof',host_actor=202,departure_id=1,native_event=13,native_victory=True)):
            with self.assertRaises(CommandError):operation()
        self.assertEqual(self.o.status()['phase'],'joined')
        self.assertEqual(self.bag()['item_revision'],0)
        self.assertEqual(self.s.progress.revision,0)
    def test_item_ledger_preserved_owner_departure_rejoin_then_host_escape(self):
        self.s.reverse.strict_skill_enabled=True
        proof=self.spend()
        current=self.bag();self.assertIn(['item',1,2],current['bag']['entries'])
        self.depart()
        self.assertEqual(self.bag(),current)
        for opts in ([['item',1,[0],2]],[['escape',0,[-1]]],[['skill',33,[0]]]):
            with self.assertRaises(CommandError):self.f.inp(self.f.b,'open',input_id=2,actor=202,options=opts)
        self.f.inp(self.f.b,'open',input_id=2,actor=202,options=[['skill',1,[0]]])
        self.f.inp(self.f.b,'finish',input_id=2,accepted=False)
        self.rejoin()
        self.assertEqual(self.bag(),current)
        self.assertFalse(self.f.cmd(self.f.b,'reverse_item_used',**proof))
        with self.assertRaises(CommandError):self.f.inp(self.f.b,'open',input_id=3,actor=202,options=[['item',1,[1],3]])
        self.f.inp(self.f.b,'open',input_id=3,actor=202,options=[['escape',0,[-1]]])
        self.f.inp(self.f.a,'choose',input_id=3,kind='escape',item=0,target=-1)
        self.f.inp(self.f.b,'finish',input_id=3,accepted=True)
        args=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,input_id=3,host_actor=202,native_escape=True,success=True,
                  stats={'actors':[[10,0,70,100,3,10,0,0]],'enemies':[[1,0,40,100,0,0,0,800]]},
                  character=dict(self.f.hchar,hp=90))
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_escape_report',**args,bag=self.f.hbag)
        self.f.cmd(self.f.b,'reverse_escape_report',**args,bag=current['bag'])
        self.assertEqual(self.s.reverse.escape['result']['bag'],current['bag'])
        self.assertEqual(self.s.progress.revision,0)
    def test_host_only_reward_uses_current_ledger_and_generic_settlement_blocked(self):
        self.spend();current=self.bag();self.depart()
        self.f.obs('stats',stats={'actors':[[202,0,79,100,2,10,0,0]],'enemies':[[1,0,0,100,0,0,0,0]]})
        self.f.obs('host_only_victory_proof',host_actor=202,departure_id=1,native_event=13,native_victory=True)
        self.o.proof_seq=self.s.reverse.observed.seq;self.f.obs('end',result=0)
        reward=dict(current['bag'],gold=123,entries=current['bag']['entries']+[['item',19,1]])
        with self.assertRaises(CommandError):self.f.part(1)
        self.o.part(1,bag=reward);self.assertEqual(self.s.progress.revision,0)
        self.o.part(2)
        self.assertEqual(self.f.result('host')['bag'],validate_bag(reward))
        self.assertEqual(self.f.result('guest')['bag'],self.o.owner_state['bag'])
        self.f.ack(self.f.a);self.f.ack(self.f.b)
        self.assertEqual(self.s.progress.revision,1)
    def test_disconnect_pending_item_retains_safe_hold(self):
        self.i.attempt(self.f)
        self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.o.status()['phase'],'held')
        self.f.a.writer=object()
        self.assertEqual(self.o.status()['phase'],'held')
        self.assertEqual(self.bag()['item_revision'],0)
        self.assertEqual(self.s.reverse.item_attempt['input_id'],1)
        with self.assertRaises(CommandError):self.o.intent()
        self.assertEqual(self.s.progress.revision,0)
