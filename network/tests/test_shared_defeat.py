import unittest
from server import Session,Player
from gameplay import CommandError
from battle_command_ipc import parse_battle_command
from battle_observation import encode_observation
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES

class SharedDefeatTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES)
        self.a=Player(1,'Host','a',object(),dict(map_id=51,x=18,y=46))
        self.b=Player(2,'Guest','b',object(),dict(map_id=51,x=18,y=45))
        self.s.players={1:self.a,2:self.b}
        self.bag={'gold':48,'entries':[['item',17,2],['weapon',2,1]]}
        self.char={'template':10,'class_id':9,'level':4,'exp':150,'hp':1,'mp':3,'tp':0,'equips':[[0,'weapon',2]]}
        self.s.guest_bag.offer(2,{'bag':self.bag},self.s.online())
        self.s.guest_character.offer(2,{'character':self.char},self.s.online())
        self.observe('start',troop=1,location=[51,18,46],guest_actor=201)
        self.stats(0,0)
    def observe(self,event,**kwargs):
        return self.s.command(self.a,dict(type='battle_observe',seq=self.s.observed_battle.seq+1,event=event,**kwargs))
    def stats(self,host_hp,guest_hp):
        return self.observe('stats',stats={'actors':[[10,0,host_hp,100,10,10,0,0],[201,1,guest_hp,100,3,10,0,0]],'enemies':[[1,0,30,100,0,0,0,0]]})
    def proof(self):
        self.observe('defeat_proof',guest_actor=201)
    def end(self,result=2):
        self.observe('end',result=result)
    def request(self,**changes):
        return dict(type='solo_death_start',battle_seq=self.s.observed_battle.seq,guest_actor=201,bag_revision=1,character_revision=1,pre_end_dead=True)|changes
    def finish(self,**changes):
        return dict(type='solo_finish',lease_id=1,result=2,bag={'gold':0,'entries':[['item',17,3],['weapon',2,1]]},character=dict(self.char,hp=100,mp=10))|changes
    def test_exact_native_defeat_proof_survives_auto_one_hp_and_commits(self):
        self.proof()
        # Native process_defeat may report 1 HP before battle_end.
        self.stats(1,1);self.end()
        req=self.request()
        self.assertTrue(self.s.command(self.a,req))
        self.assertEqual(self.s.solo.current()['kind'],'death')
        self.assertIsNone(self.s.solo.flag())
        self.assertTrue(self.s.command(self.b,self.finish()))
        self.assertEqual(self.s.guest_bag.bag['gold'],0)
        self.assertEqual(self.s.guest_bag.bag['entries'],[['item',17,3],['weapon',2,1]])
        self.assertEqual(self.s.guest_character.value['exp'],150)
        self.assertEqual(self.s.progress.values,{})
        self.s.command(self.a,dict(type='solo_ack',lease_id=1))
        self.s.command(self.b,dict(type='solo_death_ack',lease_id=1,bag_revision=2,character_revision=2))
        self.assertEqual(self.s.solo.last_result['outcome'],'applied')
        with self.assertRaises(CommandError):self.s.command(self.a,dict(req,bag_revision=2,character_revision=2))
    def test_no_proof_or_wrong_ending_rejected(self):
        self.end()
        with self.assertRaises(CommandError):self.s.command(self.a,self.request())
    def test_marker_authority_roster_freshness_and_duplicate(self):
        seq=self.s.observed_battle.seq+1
        with self.assertRaises(CommandError):self.s.command(self.b,dict(type='battle_observe',seq=seq,event='defeat_proof',guest_actor=201))
        with self.assertRaises(CommandError):self.observe('defeat_proof',guest_actor=202)
        self.stats(50,0)
        with self.assertRaises(CommandError):self.proof()
        self.stats(0,0);self.proof()
        with self.assertRaises(CommandError):self.proof()
    def test_stale_stats_and_host_left_do_not_create_proof(self):
        self.observe('audio',name='',volume=80,pitch=100)
        with self.assertRaises(CommandError):self.proof()
        self.stats(0,0);self.observe('host_leave');self.stats(0,0)
        with self.assertRaises(CommandError):self.proof()
    def test_roster_change_clears_proof(self):
        self.proof();self.observe('leave',guest_actor=201)
        self.observe('join',guest_actor=201);self.stats(0,0);self.end()
        with self.assertRaises(CommandError):self.s.command(self.a,self.request())
    def test_final_state_and_revisions_still_exact(self):
        self.proof();self.end()
        for msg in [self.request(battle_seq=2),self.request(pre_end_dead=False),self.request(bag_revision=2),self.request(character_revision=0)]:
            with self.assertRaises(CommandError):self.s.command(self.a,msg)
        self.s.guest_character.value=dict(self.char,hp=100)
        with self.assertRaises(CommandError):self.s.command(self.a,self.request())
        self.s.guest_character.value=self.char;self.s.command(self.a,self.request())
        for msg in [self.finish(bag={'gold':49,'entries':[]}),self.finish(bag={'gold':0,'entries':[['item',17,4]]}),self.finish(character=dict(self.char,hp=100,exp=151))]:
            with self.assertRaises(CommandError):self.s.command(self.b,msg)
            self.assertEqual(self.s.guest_bag.bag,self.bag)
            self.assertEqual(self.s.guest_character.value,self.char)
            self.assertEqual(self.s.progress.values,{})
    def test_proof_invalidated_by_action_or_real_revival(self):
        self.proof();self.observe('action',side='actor',subject=10,item=33);self.end()
        with self.assertRaises(CommandError):self.s.command(self.a,self.request())
    def test_proof_invalidated_by_alive_statistics(self):
        self.proof();self.stats(50,1);self.end()
        with self.assertRaises(CommandError):self.s.command(self.a,self.request())
    def test_no_preview_release_for_defeat(self):
        self.proof();self.end()
        with self.assertRaises(CommandError):self.s.command(self.a,self.request(type='solo_death_release',pre_end_dead=False))
    def test_cancel_before_commit_unchanged_no_replay(self):
        self.proof();self.end();req=self.request();self.s.command(self.a,req)
        self.s.solo.disconnect(2)
        self.assertFalse(self.s.solo.locked())
        self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')
        self.assertEqual(self.s.guest_bag.bag,self.bag)
        self.assertEqual(self.s.guest_character.value,self.char)
        self.assertEqual(self.s.progress.values,{})
        with self.assertRaises(CommandError):self.s.command(self.b,self.finish())
        with self.assertRaises(CommandError):self.s.command(self.a,req)
    def test_proof_tsv_grammar_and_guest_view(self):
        self.assertEqual(parse_battle_command('battle_observe',['3','defeat_proof','201']),{'seq':3,'event':'defeat_proof','guest_actor':201})
        self.proof();self.stats(1,1);self.end()
        out=encode_observation({'battle_observation':self.s.observed_battle.snapshot({1,2})},'online',2)
        self.assertIn('D\t3\t201',out)
        self.assertIn('BS2OBS1\tonline\t2\t5\tended\t1\t2',out)
    def test_new_start_clears_previous_proof(self):
        self.proof();self.end();self.observe('start',troop=1,location=[51,18,46],guest_actor=201);self.stats(0,0);self.end()
        with self.assertRaises(CommandError):self.s.command(self.a,self.request())
