import unittest
import test_reverse_battle as base
from gameplay import CommandError
from server import Session

class ReverseParityTests(unittest.TestCase):
    def setUp(self):
        self.f=base.ReverseBattleTests();self.f.setUp()
        self.s=self.f.s
        self.s.reverse.parity_enabled=True
    def escape_input(self,finish=True):
        self.f.joined()
        self.f.inp(self.f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        self.f.inp(self.f.a,'choose',input_id=1,kind='escape',item=0,target=-1)
        if finish:self.f.inp(self.f.b,'finish',input_id=1,accepted=True)
    def escape_report(self,player=None,success=True,**changes):
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,input_id=1,host_actor=202,native_escape=True,success=success)
        if success:
            fields.update(stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':[[1,0,40,100,0,0,0,800]]},
                character=dict(self.f.hchar,hp=79),bag=dict(self.f.hbag,gold=70))
        return self.f.cmd(player or self.f.b,'reverse_escape_report',**(fields|changes))
    def escape_status(self):
        return self.s.world_query(dict(type='reverse_parity_status'),slot=1)
    def escape_result(self):
        v=self.escape_status()['escape_result']
        return self.s.world_query(dict(type='reverse_escape_result',lease_id=v['lease_id'],offer_id=v['offer_id'],
                               observation_seq=v['observation_seq'],input_id=v['input_id']),slot=1)
    def escape_ack(self,**changes):
        v=self.escape_status()['escape_result'] or self.escape_status()['last_escape']
        fields={k:v[k] for k in ('offer_id','observation_seq','input_id')}
        return self.f.cmd(self.f.a,'reverse_escape_ack',**(fields|changes))
    def test_default_disabled_no_gameplay_activation(self):
        self.assertFalse(Session().reverse.parity_enabled)
        self.s.reverse.parity_enabled=False;self.f.joined()
        with self.assertRaises(CommandError):self.f.inp(self.f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        self.f.stats(host=0,guest=0)
        with self.assertRaises(CommandError):self.f.obs('defeat_proof',native_death=True,native_event=13,host_actor=202)
    def test_escape_failure_keeps_two_participants_and_reopens_input(self):
        self.escape_input()
        seq=self.s.reverse.observed.seq
        self.escape_report(success=False,request_id='F1')
        self.assertEqual(self.f.status()['phase'],'joined')
        self.assertEqual(self.s.reverse.observed.guest_actor,202)
        self.assertFalse(self.escape_report(success=False,observation_seq=seq,request_id='F2'))
        self.f.inp(self.f.b,'open',input_id=2,actor=202,options=[['skill',1,[0]]])
        self.assertIsNone(self.escape_status()['escape_attempt'])
    def test_escape_success_exact_native_proof_no_reward_and_rejoin(self):
        self.escape_input();seq=self.s.reverse.observed.seq
        with self.assertRaises(CommandError):self.f.inp(self.f.b,'open',input_id=2,actor=202,options=[['skill',1,[0]]])
        for changes in (dict(player=self.f.a),dict(input_id=2),dict(observation_seq=seq-1),dict(native_escape=False),
                        dict(bag=dict(self.f.hbag,gold=76)),dict(bag={'gold':70,'entries':[['item',17,1]]}),
                        dict(character=dict(self.f.hchar,exp=151)),dict(character=dict(self.f.hchar,hp=0)),
                        dict(stats={'actors':[[10,0,0,100,0,0,0,0]],'enemies':[]})):
            with self.assertRaises(CommandError):self.escape_report(**changes)
        self.assertEqual(self.s.reverse.observed.seq,seq)
        self.escape_report(request_id='S1')
        self.assertFalse(self.escape_report(observation_seq=seq,request_id='S2'))
        self.assertEqual(self.f.status()['phase'],'escape_committed')
        self.assertEqual(self.s.reverse.observed.guest_actor,0)
        self.assertEqual(self.escape_result()['bag']['gold'],70)
        self.assertEqual(self.s.guest_bag.revision,1);self.assertEqual(self.s.progress.revision,0)
        self.f.obs('action',side='actor',subject=10,item=1)
        with self.assertRaises(CommandError):self.f.obs('action',side='actor',subject=202,item=1)
        with self.assertRaises(CommandError):self.escape_ack(input_id=2)
        self.assertTrue(self.escape_ack())
        self.assertFalse(self.escape_ack())
        self.assertFalse(self.s.reverse.host_locked(self.s))
        self.assertEqual(self.f.status()['phase'],'watching')
        self.f.offer(character=dict(self.f.hchar,hp=79))
        self.assertEqual(self.f.status()['offer_id'],2)
        self.assertFalse(self.escape_ack())
        self.assertEqual(self.f.status()['phase'],'offered')
    def test_escape_report_after_host_disconnect_allows_owner_victory(self):
        self.escape_input();self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.f.status()['phase'],'held')
        self.escape_report()
        self.assertEqual(self.f.status()['phase'],'escape_committed')
        self.assertFalse(self.f.status()['paused'])
        self.f.obs('stats',stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':[[1,0,0,100,0,0,0,0]]})
        self.f.obs('end',result=0)
        self.s.command(self.f.b,dict(type='solo_finish',lease_id=1,result=0,bag=self.f.gbag,character=self.f.gchar))
        self.assertEqual(self.s.progress.revision,1)
        self.assertTrue(self.s.progress.values['ss.51.13.D'])
        self.assertEqual(self.f.status()['phase'],'escape_committed')
        with self.assertRaises(CommandError):self.f.obs('action',side='actor',subject=10,item=1)
        self.f.a.writer=object()
        self.assertEqual(self.escape_result()['bag']['gold'],70)
        with self.assertRaises(CommandError):self.s.command(self.f.a,dict(type='solo_ack',lease_id=1))
        self.escape_ack()
        self.s.command(self.f.a,dict(type='solo_ack',lease_id=1))
        self.assertIsNone(self.s.solo.current())
        self.assertEqual(self.f.status()['phase'],'escape_retired')
        self.assertFalse(self.escape_ack())
        self.assertEqual(self.s.progress.revision,1)
    def test_disconnect_without_accepted_native_escape_does_not_detach(self):
        self.escape_input(finish=False)
        self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.f.status()['phase'],'held')
        with self.assertRaises(CommandError):self.escape_report()
        self.assertEqual(self.s.reverse.observed.guest_actor,202)
        with self.assertRaises(CommandError):self.s.command(self.f.b,dict(type='solo_finish',lease_id=1,result=0,bag=self.f.gbag,character=self.f.gchar))
    def test_owner_escape_without_authority_transfer_stays_held(self):
        self.f.joined();self.f.obs('end',result=1)
        self.assertIsNone(self.s.reverse.settlement)
        with self.assertRaises(CommandError):self.s.command(self.f.b,dict(type='solo_finish',lease_id=1,result=1,bag=self.f.gbag,character=self.f.gchar))
        self.assertEqual(self.s.progress.revision,0)
    def defeat(self):
        self.f.joined();self.f.stats(host=0,guest=0)
        self.f.obs('defeat_proof',native_death=True,native_event=13,host_actor=202)
        self.f.stats(host=1,guest=1)
        self.f.obs('end',result=2)
        self.assertEqual(self.escape_status()['settlement_result'],2)
    def death_part(self,participant,player=None,**changes):
        old=self.f.hchar if participant==1 else self.f.gchar
        bag={'gold':0,'entries':[['item',1,5],['item',17,1 if participant==1 else 2]]}
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,result=2,bag_revision=1,character_revision=1,
                    character=dict(old,hp=old['hp']),bag=bag,native_recovery=True,native_common_event=11)
        return self.f.cmd(player or (self.f.a if participant==1 else self.f.b),
                          'reverse_settle_host' if participant==1 else 'reverse_settle_guest',**(fields|changes))
    def test_dual_death_independent_local_recovery_atomic_no_progress(self):
        self.defeat()
        for changes in (dict(player=self.f.b),dict(native_recovery=False),dict(native_common_event=10),
                        dict(character=dict(self.f.hchar,exp=151)),dict(bag={'gold':0,'entries':[['item',17,2]]}),
                        dict(bag={'gold':76,'entries':[]}),dict(bag={'gold':0,'entries':[['weapon',99,1]]})):
            with self.assertRaises(CommandError):self.death_part(1,**changes)
        self.death_part(1);self.assertFalse(self.death_part(1))
        self.assertEqual(self.s.guest_bag.revision,1)
        with self.assertRaises(CommandError):self.f.result('host')
        self.f.b.writer=None;self.s._disconnect_state(2)
        self.assertEqual(self.f.status()['phase'],'settlement_required')
        with self.assertRaises(CommandError):self.death_part(2)
        self.f.b.writer=object();self.death_part(2)
        self.assertEqual(self.f.status()['phase'],'committed')
        self.assertEqual(self.s.progress.revision,0);self.assertEqual(self.s.progress.values,{})
        self.assertEqual(self.f.result('host')['result'],2)
        self.assertEqual(self.f.result('guest')['bag']['gold'],0)
        self.assertEqual(self.s.guest_bag.revision,2)
        self.f.ack(self.f.a);self.f.ack(self.f.b)
        self.assertIsNone(self.s.solo.current())
        self.assertFalse(self.death_part(2))
    def test_dual_death_requires_fresh_real_predefeat_proof_and_no_revival(self):
        self.f.joined()
        with self.assertRaises(CommandError):self.f.obs('defeat_proof',native_death=True,native_event=13,host_actor=202)
        self.f.stats(host=0,guest=0)
        with self.assertRaises(CommandError):self.f.obs('defeat_proof',native_death=True,native_event=99,host_actor=202)
        self.f.obs('defeat_proof',native_death=True,native_event=13,host_actor=202)
        self.f.stats(host=10,guest=1)
        self.f.obs('end',result=2)
        self.assertIsNone(self.s.reverse.settlement)
        with self.assertRaises(CommandError):self.death_part(1)
    def test_escape_large_bounded_result_and_wrong_read_generation(self):
        import json
        from protocol import MAX_FRAME
        self.f.hbag={'gold':75,'entries':[['weapon',i,999999] for i in range(1,2049)]}
        self.escape_input()
        self.escape_report(bag=self.f.hbag)
        value=self.escape_result();self.assertEqual(len(value['bag']['entries']),2048)
        self.assertLessEqual(len(json.dumps(value,separators=(',',':')).encode())+40,MAX_FRAME)
        with self.assertRaises(CommandError):self.s.world_query(dict(type='reverse_escape_result',lease_id=1,offer_id=1,observation_seq=1,input_id=1),slot=1)
    def test_dual_death_proof_invalidated_by_intervening_action(self):
        self.f.joined();self.f.stats(host=0,guest=0)
        self.f.obs('defeat_proof',native_death=True,native_event=13,host_actor=202)
        self.f.obs('action',side='enemy',subject=1,item=1)
        self.f.obs('end',result=2)
        self.assertIsNone(self.s.reverse.settlement)
        with self.assertRaises(CommandError):self.death_part(1)
