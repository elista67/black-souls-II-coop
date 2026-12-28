import tempfile,unittest
from pathlib import Path
from server import Session,Player
from gameplay import CommandError
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES
from solo_ipc import read_solo_command,encode_solo

class SharedDeathTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES)
        self.a=Player(1,'Host','a',object(),dict(map_id=51,x=18,y=46))
        self.b=Player(2,'Guest','b',object(),dict(map_id=51,x=18,y=45))
        self.s.players={1:self.a,2:self.b}
        self.bag={'gold':148,'entries':[['item',1,3],['weapon',2,1]]}
        self.char={'template':10,'class_id':9,'level':4,'exp':150,'hp':0,'mp':3,'tp':0,'equips':[[0,'weapon',2]]}
        self.s.guest_bag.offer(2,{'bag':self.bag},self.s.online())
        self.s.guest_character.offer(2,{'character':self.char},self.s.online())
        self.observe(1,'start',troop=1,location=[51,18,46],guest_actor=201)
        self.observe(2,'stats',stats={'actors':[[10,0,50,100,10,10,0,0],[201,1,0,100,3,10,0,0]],'enemies':[[1,0,0,100,0,0,0,0]]})
        self.observe(3,'end',result=0)
        self.req=dict(type='solo_death_start',battle_seq=3,guest_actor=201,bag_revision=1,character_revision=1,pre_end_dead=True)
        self.valid=dict(type='solo_finish',lease_id=1,result=2,bag={'gold':0,'entries':[['item',1,2],['weapon',2,1]]},character=dict(self.char,hp=100,mp=10))
    def observe(self,seq,event,**kwargs):return self.s.command(self.a,dict(type='battle_observe',seq=seq,event=event,**kwargs))
    def start(self):
        self.assertTrue(self.s.command(self.a,self.req))
        self.assertEqual(self.s.solo.current()['kind'],'death')
    def assert_original(self):
        self.assertEqual(self.s.guest_bag.bag,self.bag)
        self.assertEqual(self.s.guest_character.value,self.char)
        self.assertEqual((self.s.guest_bag.revision,self.s.guest_character.revision),(1,1))
        self.assertEqual(self.s.progress.values,{})
    def test_exact_host_authority_and_ended_context(self):
        for player,msg in [(self.b,self.req),(self.a,dict(self.req,battle_seq=2)),(self.a,dict(self.req,battle_seq=True)),(self.a,dict(self.req,guest_actor=10)),(self.a,dict(self.req,bag_revision=2)),(self.a,dict(self.req,character_revision=0))]:
            with self.assertRaises(CommandError):self.s.command(player,msg)
        self.assertFalse(self.s.solo.locked());self.assert_original()
        self.start();self.assertIsNone(self.s.solo.flag())
        self.assertEqual(self.s.solo.current()['battle_seq'],3)
        self.assertEqual(self.s.solo.current()['phase'],'active')
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
    def test_revived_final_character_and_unverified_result_rejected(self):
        self.s.guest_character.value=dict(self.char,hp=2)
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
        self.s.guest_character.value=self.char
        self.s.observed_battle.result=2
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
        self.s.observed_battle.result=1
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
        self.s.observed_battle.result=0
        self.s.observed_battle.stats['actors'][1][2]=50
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
    def test_post_victory_native_one_hp_is_death_only_with_pre_end_zero_proof(self):
        self.s.guest_character.value=dict(self.char,hp=1)
        for msg in [dict(self.req,pre_end_dead=False),{k:v for k,v in self.req.items() if k!='pre_end_dead'}]:
            with self.assertRaises(CommandError):self.s.command(self.a,msg)
        self.s.observed_battle.stats['actors'][1][2]=1
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
        self.s.observed_battle.stats['actors'][1][2]=0
        self.start();self.assertTrue(self.s.command(self.b,self.valid))
    def test_explicit_release_only_after_alive_pre_end_and_final_state(self):
        release=dict(self.req,type='solo_death_release',pre_end_dead=False)
        with self.assertRaises(CommandError):self.s.command(self.a,release)
        self.s.observed_battle.stats['actors'][1][2]=40
        with self.assertRaises(CommandError):self.s.command(self.a,release)
        self.s.guest_character.value=dict(self.char,hp=40);self.s.guest_character.revision=2
        with self.assertRaises(CommandError):self.s.command(self.a,release)
        release['character_revision']=2
        self.s.observed_battle.actor_death_seq.clear()
        with self.assertRaises(CommandError):self.s.command(self.a,release)
        self.s.observed_battle.actor_death_seq[201]=2
        self.assertTrue(self.s.command(self.a,release))
        self.assertTrue(self.s.solo.locked())
        self.assertEqual(self.s.solo.current()['phase'],'finished')
        self.assertEqual(self.s.solo.current()['battle_result'],-1)
        self.assertTrue(self.s.solo.current()['host_applied'])
        self.assertEqual(self.s.guest_character.value['hp'],40)
        self.s.command(self.b,dict(type='solo_death_ack',lease_id=1,bag_revision=1,character_revision=2))
        self.assertFalse(self.s.solo.locked())
        self.assertEqual(self.s.solo.last_result['outcome'],'not_needed')
        self.assertEqual((self.s.guest_bag.revision,self.s.guest_character.revision),(1,2))
        fields=encode_solo('online',2,self.s.solo.snapshot()).strip().split('\t')
        self.assertEqual(fields[8:10],['1','2'])
        self.assertEqual(fields[11:13],['1','not_needed'])
        self.assertEqual(fields[14:],['death','3','0'])
        with self.assertRaises(CommandError):self.s.command(self.a,release)
    def test_both_dead_or_absent_survivor_not_eligible_for_partial_victory(self):
        self.s.observed_battle.stats['actors'][0][2]=0
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
        self.s.observed_battle.stats['actors'][0][2]=50
        self.s.observed_battle.host_left=True
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
        self.s.observed_battle.host_left=False;self.s.observed_battle.guest_actor=0
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
    def test_active_lease_blocks_new_shared_battle_and_competing_state_writes(self):
        self.start()
        for msg in [dict(type='guest_bag_update',expected_revision=1,bag=self.bag),dict(type='guest_character_update',expected_revision=1,character=self.char),dict(type='battle_observe',seq=4,event='start',troop=1,location=[51,18,46],guest_actor=201)]:
            with self.assertRaises(CommandError):self.s.command(self.a,msg)
        with self.assertRaises(CommandError):self.s.command(self.b,dict(type='guest_equip_request',expected_revision=1,slot=0,kind='none',item=0))
        self.observe(4,'start',troop=1,location=[51,18,46],guest_actor=0)
        self.assertEqual(self.s.observed_battle.state,'active')
        self.assert_original()
    def test_atomic_reject_bad_reward_or_identity_then_commit_and_dual_ack(self):
        self.start()
        bad=[dict(self.valid,lease_id=2),dict(self.valid,result=0),dict(self.valid,bag=dict(self.bag,gold=149)),
            dict(self.valid,bag={'gold':0,'entries':[['item',1,100]]}),
            dict(self.valid,bag={'gold':0,'entries':[['item',17,2]]}),
            dict(self.valid,bag={'gold':0,'entries':[['item',99,1]]}),
            dict(self.valid,character=dict(self.valid['character'],exp=151)),
            dict(self.valid,character=dict(self.valid['character'],level=5)),
            dict(self.valid,character=dict(self.valid['character'],equips=[[0,'none',0]])),
            dict(self.valid,character=dict(self.valid['character'],hp=0))]
        for msg in bad:
            with self.assertRaises(CommandError):self.s.command(self.b,msg)
            self.assert_original()
        with self.assertRaises(CommandError):self.s.command(self.a,self.valid)
        self.assertTrue(self.s.command(self.b,self.valid))
        self.assertEqual(self.s.solo.current()['phase'],'finished')
        self.assertEqual(self.s.guest_bag.bag,self.valid['bag'])
        self.assertEqual(self.s.guest_character.value,self.valid['character'])
        self.assertEqual((self.s.guest_bag.revision,self.s.guest_character.revision),(2,2))
        self.assertEqual(self.s.progress.values,{})
        with self.assertRaises(CommandError):self.s.command(self.b,self.valid)
        guest_ack=dict(type='solo_death_ack',lease_id=1,bag_revision=2,character_revision=2)
        with self.assertRaises(CommandError):self.s.command(self.b,guest_ack)
        with self.assertRaises(CommandError):self.s.command(self.b,dict(type='solo_ack',lease_id=1))
        self.assertTrue(self.s.command(self.a,dict(type='solo_ack',lease_id=1)))
        self.assertTrue(self.s.solo.current()['host_applied'])
        self.assertFalse(self.s.command(self.a,dict(type='solo_ack',lease_id=1)))
        with self.assertRaises(CommandError):self.s.command(self.b,dict(guest_ack,bag_revision=1))
        self.assertTrue(self.s.command(self.b,guest_ack));self.assertFalse(self.s.solo.locked())
        self.assertEqual(self.s.solo.last_result['outcome'],'applied')
        with self.assertRaises(CommandError):self.s.command(self.a,dict(self.req,bag_revision=2,character_revision=2))
    def test_cancel_expiry_and_disconnect_before_commit_rollback_no_replay(self):
        now=[1.0];self.s.solo.clock=lambda:now[0]
        self.start();now[0]+=241
        self.assertFalse(self.s.solo.locked());self.assert_original()
        self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')
        with self.assertRaises(CommandError):self.s.command(self.b,self.valid)
        with self.assertRaises(CommandError):self.s.command(self.a,self.req)
    def test_disconnect_host_cancels_active_but_committed_not_rolled_back(self):
        self.start();self.s.solo.disconnect(1)
        self.assertFalse(self.s.solo.locked());self.assert_original()
        # A new observed battle has a different end sequence.
        self.observe(4,'start',troop=1,location=[51,18,46],guest_actor=201)
        self.observe(5,'stats',stats={'actors':[[10,0,50,100,10,10,0,0],[201,1,0,100,3,10,0,0]],'enemies':[[1,0,0,100,0,0,0,0]]})
        self.observe(6,'end',result=0)
        self.s.command(self.a,dict(self.req,battle_seq=6))
        self.s.command(self.b,dict(self.valid,lease_id=2));self.s.solo.disconnect(2);self.s.solo.disconnect(1)
        self.assertEqual(self.s.solo.current()['phase'],'finished')
        self.assertEqual(self.s.guest_bag.bag,self.valid['bag'])
        self.assertEqual(self.s.guest_character.value,self.valid['character'])
    def test_revision_drift_cannot_commit_partial_bag_or_character(self):
        self.start();self.s.guest_bag.revision+=1
        with self.assertRaises(CommandError):self.s.command(self.b,self.valid)
        self.assertEqual(self.s.guest_bag.bag,self.bag)
        self.assertEqual(self.s.guest_character.value,self.char)
        self.assertEqual(self.s.guest_character.revision,1)
        self.assertEqual(self.s.solo.current()['phase'],'active')
    def test_typed_ipc_grammar_and_previous_solo_status_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'command.tsv';p.write_text('D1\tdeath_start\t3\t201\t1\t1\t1\n',encoding='ascii')
            self.assertEqual(read_solo_command(p),dict(self.req,request_id='D1'))
            p.write_text('D2\tdeath_ack\t1\t2\t2\n',encoding='ascii')
            self.assertEqual(read_solo_command(p),dict(type='solo_death_ack',request_id='D2',lease_id=1,bag_revision=2,character_revision=2))
            p.write_text('D3\tdeath_start\t3\t201\t1\t1\t1\nB\tI\t2\t1\n',encoding='ascii')
            self.assertIsNone(read_solo_command(p))
        self.start()
        fields=encode_solo('online',2,self.s.solo.snapshot()).strip().split('\t')
        self.assertEqual(fields[:8],['BS2SOLO2','online','2','active','1','0','0','0'])
        self.assertEqual(fields[14:],['death','3','0'])
        self.s.command(self.a,dict(type='solo_cancel',lease_id=1))
        fields=encode_solo('online',2,self.s.solo.snapshot()).strip().split('\t')
        self.assertEqual(fields[:4],['BS2SOLO2','online','2','idle'])
        self.assertEqual(fields[11:13],['1','cancelled'])
        self.assertEqual(fields[14:],['death','3','0'])

    def test_native_death_refills_and_one_reviewed_death_item(self):
        self.start()
        self.assertTrue(self.s.command(self.b,dict(self.valid,bag={'gold':0,'entries':[['item',1,6],['item',2,3],['item',17,1],['weapon',2,1]]})))
        self.assertEqual(self.s.guest_bag.bag['gold'],0)
        self.assertIn(['item',17,1],self.s.guest_bag.bag['entries'])
