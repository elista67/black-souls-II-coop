import json,unittest
import test_reverse_battle as base
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session

class ReversePartialTests(unittest.TestCase):
    def setUp(self):
        self.f=base.ReverseBattleTests();self.f.setUp();self.s=self.f.s
        self.s.reverse.parity_enabled=True;self.s.reverse.partial_death_enabled=True
    def final_stats(self,dead,enemy_hp=0):
        self.f.obs('stats',stats={'actors':[[10,0,0 if dead==2 else 90,100,3,10,0,0],
                                 [202,1,0 if dead==1 else 79,100,2,10,0,0]],
                                 'enemies':[[1,0,enemy_hp,100,0,0,0,0]]})
    def proof(self,dead,**changes):
        fields=dict(native_victory=True,native_event=13,host_actor=202,dead_actor=202 if dead==1 else 10)
        return self.f.obs('partial_victory_proof',**(fields|changes))
    def status(self):
        return self.s.world_query(dict(type='reverse_partial_status'),slot=1)
    def victory(self,dead):
        self.dead=dead;self.f.joined();self.final_stats(dead);self.proof(dead)
        self.proof_seq=self.s.reverse.observed.seq;self.f.obs('end',result=0)
        q=self.status();self.assertEqual(q['dead_slot'],dead);self.assertEqual(q['proof_seq'],self.proof_seq)
        self.assertEqual(q['phase'],'settlement_required')
    def fields(self):
        return dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,proof_seq=self.proof_seq,result=0,bag_revision=1,character_revision=1)
    def reward(self,participant,player=None,**changes):
        old=self.f.hchar if participant==1 else self.f.gchar
        oldbag=self.f.hbag if participant==1 else self.f.gbag
        value=dict(self.fields(),character=dict(old,hp=1 if participant==self.dead else 79,exp=180,level=old['level']+1),
                   bag=dict(oldbag,gold=oldbag['gold']+48,entries=oldbag['entries']+[['item',19,1]]))
        return self.f.cmd(player or self.f.b,'reverse_partial_reward_host' if participant==1 else 'reverse_partial_reward_guest',
                          **(value|changes))
    def intermediate(self,slot=None,**changes):
        slot=slot or self.dead
        fields={k:v for k,v in self.fields().items() if k in ('offer_id','observation_seq','proof_seq')}
        return self.s.world_query(dict(type='reverse_partial_reward_result',lease_id=1,participant_slot=self.dead,**(fields|changes)),slot=slot)
    def recover(self,player=None,**changes):
        intermediate=self.s.reverse.settlement['reward_parts'][self.dead]
        b=intermediate['bag'];entries=[list(r) for r in b['entries'] if r[:2]!=['item',17]]
        old=next((r[2] for r in b['entries'] if r[:2]==['item',17]),0);entries.append(['item',17,old+1])
        fields=dict(self.fields(),character=dict(intermediate['character'],hp=80),bag=dict(b,gold=0,entries=entries),
                    native_recovery=True,native_common_event=11)
        return self.f.cmd(player or (self.f.a if self.dead==1 else self.f.b),'reverse_partial_death_finish',**(fields|changes))
    def assert_final(self,dead):
        t=self.s.reverse.settlement
        self.assertEqual(self.f.status()['phase'],'committed')
        self.assertEqual(self.s.progress.revision,1);self.assertTrue(self.s.progress.values['ss.51.13.D'])
        self.assertEqual(self.s.guest_bag.revision,2);self.assertEqual(self.s.guest_character.revision,2)
        survivor=3-dead
        self.assertEqual(t['parts'][survivor],t['reward_parts'][survivor])
        self.assertEqual(t['parts'][dead]['bag']['gold'],0)
        self.assertEqual(t['parts'][dead]['character']['exp'],180)
        self.assertEqual(t['parts'][dead]['character']['level'],t['reward_parts'][dead]['character']['level'])
        self.assertEqual(t['parts'][2]['bag'],self.s.guest_bag.bag)
        self.assertEqual(t['parts'][2]['character'],self.s.guest_character.value)
        self.assertEqual(self.f.result('host'),dict(type='reverse_result_host',lease_id=1,offer_id=1,observation_seq=t['ended_seq'],
                            result=0,participant_slot=1,bag_revision=2,character_revision=2,**t['parts'][1]))
        self.f.ack(self.f.a);self.f.ack(self.f.b)
        self.assertIsNone(self.s.solo.current());self.assertEqual(self.f.status()['phase'],'retired')
        self.assertFalse(self.recover());self.assertFalse(self.reward(dead));self.assertEqual(self.s.progress.revision,1)
    def test_partial_host_dead_gets_native_victory_then_local_death(self):
        self.victory(1)
        self.reward(2);self.assertEqual(self.s.progress.revision,0)
        with self.assertRaises(CommandError):self.intermediate()
        self.reward(1);m=self.intermediate()
        self.assertEqual(m['bag']['gold'],123);self.assertEqual(m['character']['hp'],1)
        self.assertEqual(self.s.guest_bag.revision,1);self.assertEqual(self.s.progress.revision,0)
        with self.assertRaises(CommandError):self.intermediate(slot=2)
        with self.assertRaises(CommandError):self.f.part(1)
        with self.assertRaises(CommandError):self.s.command(self.f.b,dict(type='solo_finish',lease_id=1,result=0,bag=self.f.gbag,character=self.f.gchar))
        self.recover();self.assert_final(1)
        self.assertEqual(self.s.guest_bag.bag['gold'],148)
    def test_partial_owner_guest_dead_gets_native_victory_then_local_death(self):
        self.victory(2);self.reward(1);self.reward(2)
        m=self.intermediate()
        self.assertEqual(m['bag']['gold'],148);self.assertEqual(m['character']['hp'],1)
        self.recover();self.assert_final(2)
        self.assertEqual(self.s.reverse.settlement['parts'][1]['bag']['gold'],123)
    def test_partial_proof_requires_explicit_private_mode_fresh_one_dead_and_enemy_zero(self):
        self.assertFalse(Session().reverse.partial_death_enabled)
        with self.assertRaises(ValueError):Session(reverse_partial_death=True)
        self.f.joined()
        self.final_stats(1,enemy_hp=40)
        with self.assertRaises(CommandError):self.proof(1)
        self.final_stats(1);self.s.reverse.partial_death_enabled=False
        with self.assertRaises(CommandError):self.proof(1)
        self.s.reverse.partial_death_enabled=True
        for changes in (dict(native_victory=False),dict(native_event=14),dict(host_actor=303),dict(dead_actor=10)):
            with self.assertRaises(CommandError):self.proof(1,**changes)
        self.f.obs('action',side='actor',subject=10,item=1)
        with self.assertRaises(CommandError):self.proof(1)
        self.final_stats(1);self.proof(1)
        # A real Raise/action and living stats supersede the obsolete dead
        # marker; normal both-alive victory remains available.
        self.f.obs('action',side='actor',subject=10,item=33);self.final_stats(0);self.f.obs('end',result=0)
        self.assertEqual(self.status()['dead_slot'],0)
        self.f.part(1);self.f.part(2)
        self.assertEqual(self.s.progress.revision,1)
    def test_partial_wrong_role_generation_reward_conflict_and_death_gains_rejected(self):
        self.victory(1)
        for changes in (dict(player=self.f.a),dict(offer_id=2),dict(lease_id=2),dict(observation_seq=1),dict(proof_seq=1),
                        dict(bag_revision=2),dict(result=2),dict(character=dict(self.f.hchar,hp=0)),
                        dict(character=dict(self.f.hchar,hp=2)),dict(character=dict(self.f.hchar,hp=1,equips=[]))):
            with self.assertRaises(CommandError):self.reward(1,**changes)
        self.reward(1);self.assertFalse(self.reward(1));self.reward(2)
        with self.assertRaises(CommandError):self.reward(1,bag=dict(self.f.hbag,gold=100))
        mid=self.intermediate()
        for changes in (dict(player=self.f.b),dict(native_recovery=False),dict(native_common_event=10),dict(proof_seq=1),
                        dict(character=dict(mid['character'],hp=0)),dict(character=dict(mid['character'],exp=181)),
                        dict(bag=dict(mid['bag'],gold=124)),dict(bag={'gold':0,'entries':[['item',17,2]]}),
                        dict(bag={'gold':0,'entries':[['weapon',999,1]]})):
            with self.assertRaises(CommandError):self.recover(**changes)
        self.assertEqual(self.s.progress.revision,0);self.assertEqual(self.s.guest_bag.revision,1)
        self.assertFalse(self.status()['death_staged'])
        self.recover()
        with self.assertRaises(CommandError):self.recover(bag=dict(mid['bag'],gold=1))
        self.assertEqual(self.s.progress.revision,1)
    def test_partial_disconnect_and_progress_failure_replay_atomic(self):
        from unittest.mock import patch
        self.victory(2);self.reward(1);self.reward(2)
        self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.status()['phase'],'settlement_required')
        with self.assertRaises(CommandError):self.recover()
        self.f.a.writer=object()
        with patch.object(self.s.progress,'_persist',side_effect=OSError('simulated disk failure')):
            with self.assertRaises(CommandError):self.recover()
        self.assertEqual(self.s.progress.revision,0);self.assertEqual(self.s.guest_bag.revision,1)
        self.assertEqual(set(self.s.reverse.settlement['reward_parts']),{1,2})
        self.assertFalse(self.status()['death_staged'])
        self.recover();self.f.b.writer=None;self.s._disconnect_state(2)
        self.assertEqual(self.status()['phase'],'committed')
        self.assertEqual(self.f.result('host')['bag']['gold'],123)
        self.f.b.writer=object();self.assert_final(2)
    def test_partial_large_intermediate_and_result_separate(self):
        self.victory(1)
        bag={'gold':100,'entries':[['weapon',i,1] for i in range(1,2049)]}
        self.reward(1,bag=bag);self.reward(2)
        v=self.intermediate();self.assertEqual(len(v['bag']['entries']),2048)
        self.assertLessEqual(len(json.dumps(v,separators=(',',':')).encode())+40,MAX_FRAME)
        self.recover(bag=dict(bag,gold=0))
        v=self.f.result('host');self.assertEqual(len(v['bag']['entries']),2048)
        self.assertLessEqual(len(json.dumps(v,separators=(',',':')).encode())+40,MAX_FRAME)
        self.assertNotIn('reverse_partial_reward_result',self.s.snapshot())
    def test_owner_dead_keeps_living_host_control_and_dead_host_waits_for_revive(self):
        self.f.joined()
        self.f.stats(host=80,guest=0)
        with self.assertRaises(CommandError):self.f.obs('action',side='actor',subject=10,item=1)
        self.f.inp(self.f.b,'open',input_id=1,actor=202,options=[['skill',1,[0]]])
        self.f.inp(self.f.a,'choose',input_id=1,kind='skill',item=1,target=0)
        self.f.inp(self.f.b,'finish',input_id=1,accepted=True)
        self.f.obs('action',side='actor',subject=202,item=1)
        self.assertEqual(self.f.status()['phase'],'joined')
        # Other direction: dead host cannot open/choose; native Raise stats
        # can restore life and a fresh input epoch, never the pre-death one.
        self.f.stats(host=0,guest=90)
        with self.assertRaises(CommandError):self.f.obs('action',side='actor',subject=202,item=1)
        with self.assertRaises(CommandError):self.f.inp(self.f.b,'open',input_id=2,actor=202,options=[['skill',1,[0]]])
        self.f.obs('action',side='actor',subject=10,item=33)
        self.f.stats(host=50,guest=90)
        self.f.inp(self.f.b,'open',input_id=2,actor=202,options=[['skill',1,[0]]])
        self.f.inp(self.f.a,'choose',input_id=2,kind='skill',item=1,target=0)
        self.f.inp(self.f.b,'finish',input_id=2,accepted=True)
        self.assertEqual(self.s.progress.revision,0)
