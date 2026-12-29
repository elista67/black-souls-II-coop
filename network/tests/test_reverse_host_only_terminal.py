import copy,unittest
import test_reverse_combined as combined
from gameplay import CommandError
from server import Session

class ReverseHostOnlyTerminalTests(unittest.TestCase):
    def setUp(self):
        self.c=combined.ReverseCombinedTests();self.c.setUp()
        self.f=self.c.f;self.s=self.c.s;self.o=self.c.o
        self.s.reverse.owner_terminal_enabled=True
        self.c.spend()
        self.c.depart()
    def proof(self,**changes):
        return self.f.obs('host_only_defeat_proof',**(dict(host_actor=202,departure_id=1,native_event=13,native_death=True)|changes))
    def dead(self,hp=0):
        self.f.obs('stats',stats={'actors':[[202,0,hp,100,3,10,0,0]],'enemies':[[1,0,40,100,0,0,0,800]]})
    def part(self,participant,result,player=None,**changes):
        proof=self.s.reverse.settlement['host_only']
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,departure_id=1,proof_seq=proof['proof_seq'],
                    result=result,bag_revision=1,character_revision=1)
        if participant==2:fields.update(copy.deepcopy(self.o.owner_state))
        else:
            fields.update(character=dict(self.f.hchar,hp=90),bag=copy.deepcopy(self.c.bag()['bag']))
            if result==2:fields.update(native_recovery=True,native_common_event=11,bag=dict(fields['bag'],gold=0))
        return self.f.cmd(player or (self.f.a if participant==1 and result==2 else self.f.b),
                          'reverse_host_only_finish' if participant==1 else 'reverse_host_only_owner_confirm',**(fields|changes))
    def escape_input(self,rid):
        self.f.inp(self.f.b,'open',input_id=rid,actor=202,options=[['escape',0,[-1]]])
        self.f.inp(self.f.a,'choose',input_id=rid,kind='escape',item=0,target=-1)
        self.f.inp(self.f.b,'finish',input_id=rid,accepted=True)
    def report(self,rid,success,**changes):
        a=self.s.reverse.escape_attempt
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,input_id=rid,host_actor=202,departure_id=1,
                    native_escape=True,native_abort=success,success=success,stats=copy.deepcopy(a['stats']))
        fields.update(changes)
        return fields
    def test_default_gate_and_fresh_exact_dead_proof(self):
        self.assertFalse(Session().reverse.owner_terminal_enabled)
        with self.assertRaises(ValueError):Session(reverse_owner_terminal=True)
        with self.assertRaises(CommandError):self.proof()
        self.dead();self.s.reverse.owner_terminal_enabled=False
        with self.assertRaises(CommandError):self.proof()
        self.s.reverse.owner_terminal_enabled=True
        for changes in (dict(departure_id=2),dict(native_event=14),dict(native_death=False),dict(host_actor=10)):
            with self.assertRaises(CommandError):self.proof(**changes)
        self.proof()
        with self.assertRaises(CommandError):self.dead(2)
        with self.assertRaises(CommandError):self.f.obs('action',side='actor',subject=202,item=1)
        self.dead(1)
        with self.assertRaises(CommandError):self.dead(1)
        self.f.obs('end',result=2)
        self.assertEqual(self.o.status()['host_only_result'],2)
    def test_host_only_defeat_exact_both_parts_no_world_change_and_both_ack(self):
        self.dead();self.proof();self.dead(1);self.f.obs('end',result=2)
        with self.assertRaises(CommandError):self.part(1,2,player=self.f.b)
        with self.assertRaises(CommandError):self.part(1,2,native_common_event=10)
        with self.assertRaises(CommandError):self.part(1,2,bag=dict(self.c.bag()['bag'],gold=76))
        with self.assertRaises(CommandError):self.part(2,2,native_recovery=True,native_common_event=11)
        with self.assertRaises(CommandError):self.part(2,2,bag=dict(self.o.owner_state['bag'],gold=0))
        self.part(2,2);self.assertEqual(self.s.guest_bag.revision,1)
        self.part(1,2)
        self.assertEqual(self.f.result('host')['result'],2)
        self.assertEqual(self.f.result('guest')['bag'],self.o.owner_state['bag'])
        self.assertEqual(self.s.progress.revision,0)
        self.assertFalse(self.part(1,2))
        self.f.ack(self.f.a);self.f.ack(self.f.b)
        self.assertEqual(self.o.status()['phase'],'retired')
        self.assertFalse(self.part(2,2))
        self.assertEqual(self.s.guest_bag.revision,2);self.assertEqual(self.s.guest_character.revision,2)
    def test_escape_failure_then_success_exact_native_end_and_current_bag(self):
        self.escape_input(2);a=self.s.reverse.escape_attempt
        self.assertTrue(a['host_only'])
        with self.assertRaises(CommandError):self.f.obs('end',result=1)
        with self.assertRaises(CommandError):self.o.prepare()
        bad=self.report(2,False,native_abort=True)
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_host_only_escape_report',**bad)
        failure=self.report(2,False);failure['stats']['actors'][0][7]=0
        self.f.cmd(self.f.b,'reverse_host_only_escape_report',**failure)
        self.assertFalse(self.f.cmd(self.f.b,'reverse_host_only_escape_report',**failure))
        self.assertEqual(self.o.status()['phase'],'owner_departed')
        self.assertEqual(self.s.reverse.observed.stats['actors'][0][7],0)
        self.escape_input(3)
        success=self.report(3,True)
        bad=copy.deepcopy(success);bad['stats']['enemies'][0][2]-=1
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_host_only_escape_report',**bad)
        self.f.cmd(self.f.b,'reverse_host_only_escape_report',**success)
        self.assertFalse(self.f.cmd(self.f.b,'reverse_host_only_escape_report',**success))
        self.f.obs('end',result=1)
        self.assertEqual(self.o.status()['host_only_result'],1)
        with self.assertRaises(CommandError):self.part(1,1,bag=self.f.hbag)
        with self.assertRaises(CommandError):self.part(1,1,player=self.f.a)
        self.part(1,1);self.part(2,1)
        self.assertEqual(self.f.result('host')['bag'],self.c.bag()['bag'])
        self.assertEqual(self.f.result('guest')['bag'],self.o.owner_state['bag'])
        self.assertEqual(self.s.progress.revision,0)
        self.f.ack(self.f.a);self.f.ack(self.f.b);self.assertEqual(self.o.status()['phase'],'retired')
    def test_wrong_native_end_held_and_no_fake_settlement(self):
        self.dead();self.proof();self.f.obs('end',result=0)
        self.assertEqual(self.o.status()['phase'],'held');self.assertIsNone(self.s.reverse.settlement)
        self.assertEqual(self.s.progress.revision,0)
    def test_disconnect_pending_escape_and_after_terminal_commit(self):
        self.escape_input(2);report=self.report(2,True)
        self.f.a.writer=None;self.s._disconnect_state(1);self.f.a.writer=object()
        self.assertEqual(self.o.status()['phase'],'held')
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_host_only_escape_report',**report)
        self.assertEqual(self.s.progress.revision,0)
        self.setUp();self.dead();self.proof();self.f.obs('end',result=2);self.part(1,2)
        self.f.a.writer=None;self.s._disconnect_state(1)
        with self.assertRaises(CommandError):self.part(2,2)
        self.f.a.writer=object();self.part(2,2)
        self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.o.status()['phase'],'committed')
        self.assertEqual(self.f.result('host')['bag']['gold'],0)
        self.assertEqual(self.s.guest_bag.revision,2)
