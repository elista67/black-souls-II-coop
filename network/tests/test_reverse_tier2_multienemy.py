"""Narrow reviewed map37/e8 tier2 fixed native roster candidate."""
from pathlib import Path
import unittest
from gameplay import CommandError
from reverse_battle import REVERSE_MULTI_ENEMY_TROOPS, REVERSE_EVENTS
import test_reverse_multienemy as multi
import test_reverse_battle as base

class ReverseTier2MultiEnemyTests(unittest.TestCase):
    def make(self,troop=69,**extra):return multi.Fixture().configure(troop=troop,tier=2,**extra)
    def test_exact_tier2_scope_and_solo_fallback(self):
        for troop,count in ((68,1),(69,2),(70,3)):
            f=self.make(troop)
            self.assertEqual(REVERSE_MULTI_ENEMY_TROOPS[(37,8,troop)],(41,)*count)
            f.start();self.assertEqual(f.status()['phase'],'watching')
            self.assertEqual([(r[0],r[1]) for r in f.s.reverse.observed.stats['enemies']],[(41,i) for i in range(count)])
        for troop in (68,69,70):
            bad=multi.Fixture()
            with self.assertRaises(CommandError):bad.configure(troop=troop,tier=1)
            self.assertIsNone(bad.s.solo.current())
        for troop,event in ((68,31),(69,31),(70,31)):
            f=self.make(troop,event=event)
            self.assertEqual(f.status()['phase'],'unavailable')
            self.assertEqual(f.s.solo.current()['phase'],'active')
        f=self.make(enabled=False)
        with self.assertRaises(CommandError):f.status()
        self.assertEqual(f.s.solo.current()['phase'],'active')
    def test_unreviewed_t70_other_event_cannot_start_reverse_or_mutate_solo_state(self):
        f=self.make(70,event=31)
        self.assertNotIn((37,31,70),REVERSE_EVENTS)
        before=(f.s.reverse.observed.seq,f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision,f.s.solo.current().copy())
        for action in (lambda:f.obs('start',troop=70,location=[37,1,9],owner_actor=10),
                       lambda:f.stats(enemies=[[41,i,300,300,400,400,0,500] for i in range(3)]),
                       lambda:f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',9,[-1]]]),
                       lambda:f.inp(f.a,'choose',input_id=1,kind='skill',item=9,target=-1),
                       lambda:f.obs('end',result=0),lambda:f.part(1),lambda:f.part(2)):
            with self.assertRaises(CommandError):action()
        self.assertEqual((f.s.reverse.observed.seq,f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision,f.s.solo.current()),before)
        self.assertEqual(f.status()['phase'],'unavailable')
        self.assertEqual(f.s.solo.current()['phase'],'active')
    def test_exact_enemy41_identity_not_legacy40_and_complete_dead_rows(self):
        for troop in (68,69,70):
            f=self.make(troop);f.start()
            original=multi.enemy_rows(troop);seq=f.s.reverse.observed.seq
            wrong=[list(r) for r in original];wrong[0][0]=40
            transformed=[list(r) for r in original];transformed[0][0]=42
            for rows in (original[:-1],wrong,transformed,original+[list(original[0])]):
                with self.assertRaises(CommandError):f.stats(enemies=rows)
                self.assertEqual(f.s.reverse.observed.seq,seq)
                self.assertEqual(f.s.reverse.observed.stats['enemies'],original)
            hp=[0]+[300]*(len(original)-1)
            f.stats(enemies=multi.enemy_rows(troop,hp))
            with self.assertRaises(CommandError):f.obs('action',side='enemy',subject=40,item=49)
            self.assertTrue(f.obs('action',side='enemy',subject=41,item=49))
    def test_exact_living_target_and_all_enemy_options(self):
        for troop,hp,living in ((69,[0,300],[1]),(70,[0,300,200],[1,2])):
            with self.subTest(troop=troop):
                f=self.make(troop);f.joined()
                f.stats(host=80,enemies=multi.enemy_rows(troop,hp))
                for options in ([['skill',1,[0]]],[['skill',14,[0,1,2]]],[['skill',25,[2]]]):
                    with self.assertRaises(CommandError):
                        f.inp(f.b,'open',input_id=1,actor=202,options=options)
                self.assertTrue(f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',1,living],['skill',14,living],['skill',25,[-1]]]))
                with self.assertRaises(CommandError):
                    f.inp(f.a,'choose',input_id=1,kind='skill',item=14,target=0)
                self.assertTrue(f.inp(f.a,'choose',input_id=1,kind='skill',item=14,target=living[-1]))
    def test_complete_zero_roster_required_for_single_atomic_victory(self):
        for troop,count in ((68,1),(69,2),(70,3)):
            f=self.make(troop);f.joined()
            with self.assertRaises(CommandError):
                f.stats(host=80,enemies=multi.enemy_rows(troop,[0]*count)[:-1])
            f.stats(host=80,enemies=multi.enemy_rows(troop,[0]*count))
            f.obs('end',result=0)
            gain=300*count
            host=dict(f.hbag,gold=f.hbag['gold']+gain);guest=dict(f.gbag,gold=f.gbag['gold']+gain)
            self.assertTrue(f.part(1,bag=host));self.assertEqual(f.s.progress.revision,0)
            self.assertTrue(f.part(2,bag=guest))
            self.assertFalse(f.part(2,bag=guest))
            self.assertEqual(f.s.progress.revision,1)
            self.assertEqual(f.status()['phase'],'committed')
            self.assertEqual(f.s.progress.values,{'ss.37.8.D':True})
            self.assertEqual(f.result('host')['bag'],host)
            self.assertEqual(f.result('guest')['bag'],guest)
    def test_escape_report_cannot_drop_duplicate_same_db_id(self):
        for troop in (69,70):
            with self.subTest(troop=troop):
                f=self.make(troop);f.joined()
                f.inp(f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
                f.inp(f.a,'choose',input_id=1,kind='escape',item=0,target=-1)
                f.inp(f.b,'finish',input_id=1,accepted=True)
                seq=f.s.reverse.observed.seq
                stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':multi.enemy_rows(troop)}
                report=dict(offer_id=1,observation_seq=seq,input_id=1,host_actor=202,native_escape=True,success=True,
                            character=dict(f.hchar,hp=79),bag=dict(f.hbag,gold=70),stats=stats)
                with self.assertRaises(CommandError):
                    f.cmd(f.b,'reverse_escape_report',**dict(report,stats=dict(stats,enemies=stats['enemies'][:-1])))
                self.assertEqual(f.s.reverse.observed.seq,seq)
                self.assertTrue(f.cmd(f.b,'reverse_escape_report',**report))
                self.assertEqual(f.s.reverse.observed.stats['enemies'],multi.enemy_rows(troop))
    def test_still_denies_scripted_transform_switch_and_untested_high_hp(self):
        for map_id,event,troop in ((51,15,3),(51,16,4),(53,19,4),(53,15,8),(47,7,129),(29,24,177)):
            self.assertNotIn((map_id,event,troop),REVERSE_EVENTS)
            f=base.ReverseBattleTests();f.setUp()
            f.s.command(f.b,dict(type='solo_cancel',lease_id=1))
            f.a.pos.update(map_id=map_id,x=1,y=1);f.b.pos.update(map_id=map_id,x=1,y=8)
            f.s.command(f.b,dict(type='solo_request',map_id=map_id,event_id=event,troop=troop,bag_revision=1,character_revision=1))
            f.s.command(f.a,dict(type='solo_approve',lease_id=2,accepted=True,bag_revision=1,character_revision=1))
            self.assertEqual(f.status()['phase'],'unavailable')
            self.assertEqual(f.s.solo.current()['phase'],'active')
    def test_native_source_contract_gates_no_phase_transform_or_hidden_member(self):
        root=Path(__file__).resolve().parents[2]
        for rel in ('guest/Mods/bs2_coop_reverse_owner/main.rb','host/Mods/bs2_coop_reverse_host_join/main.rb'):
            source=(root/rel).read_text(encoding='utf-8')
            helper=source.split('  def self.reviewed_tier2_troop?(db,troop)\n',1)[1].split('  def self.reviewed_encounter?',1)[0]
            self.assertIn('[68,69,70].include?(troop)',helper)
            self.assertIn('db.pages.length==1',helper)
            self.assertIn('page.list[0].code==0',helper)
            self.assertIn('page.list[0].parameters==[]',helper)
            for gate in ('turn_valid','turn_ending','enemy_valid','actor_valid','switch_valid'):
                self.assertIn('c.'+gate,helper)
            self.assertIn('enemy.note.empty?',helper)
            self.assertIn('[[49,0,5],[222,0,5]]',helper)
            self.assertIn('68=>[41],69=>[41,41],70=>[41,41,41]',source)
            self.assertIn('db.members.map{|m|[m.enemy_id,m.hidden]}==expected.map{|id|[id,false]}',source)
        preview=(root/'host/Mods/bs2_coop_reverse_preview/main.rb').read_text(encoding='utf-8')
        self.assertIn('BS2CoopReverseHostJoin.reviewed_tier2_troop?($data_troops[troop],troop)',preview)

    def test_skill9_only_all_living_native_token_revalidates_current_roster(self):
        from test_reverse_certain_hit import ReverseCertainHitTests
        helper=ReverseCertainHitTests()
        for troop,hp in ((69,[300,300]),(69,[0,300]),(70,[300,300,300]),(70,[0,0,300]),(70,[0,300,300])):
            with self.subTest(troop=troop):
                f=helper.pair(troop);helper.stats(f,hp=hp)
                for targets in ([0],[1],[0,1],[-1,0],[-1,-1]):
                    with self.assertRaises(CommandError):helper.open(f,9,[['skill',9,targets]])
                    self.assertIsNone(f.s.reverse.input.pending)
                with self.assertRaises(CommandError):helper.open(f,61,[['skill',61,[-1]]])
                self.assertTrue(helper.open(f,9))
                self.assertTrue(helper.choose(f,9))
                self.assertEqual(f.s.reverse.input.pending['choice'],['skill',9,-1])
                helper.stats(f,hp=[0]*len(hp))
                with self.assertRaises(CommandError):f.inp(f.b,'finish',input_id=1,accepted=True)
                self.assertEqual(f.s.reverse.input.pending['choice'],['skill',9,-1])
                helper.stats(f,hp=hp)
                self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
                self.assertTrue(f.obs('action',side='actor',subject=202,item=9))

    def test_missing_or_surviving_duplicate_native_member_never_commits(self):
        for troop,count in ((69,2),(70,3)):
            with self.subTest(troop=troop):
                f=self.make(troop);f.joined()
                baseline=(f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision)
                with self.assertRaises(CommandError):f.stats(host=80,enemies=multi.enemy_rows(troop,[0]*count)[:-1])
                f.stats(host=80,enemies=multi.enemy_rows(troop,[0]*(count-1)+[1]))
                f.obs('end',result=0)
                with self.assertRaises(CommandError):f.part(1)
                self.assertEqual((f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision),baseline)
                self.assertNotIn('ss.37.8.D',f.s.progress.values)
