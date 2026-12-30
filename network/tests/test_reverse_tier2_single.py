"""Normal single enemy tier2, narrow exact native roster regression."""
import unittest
from gameplay import CommandError
import test_reverse_multienemy as multi

class ReverseTier2SingleTests(unittest.TestCase):
    def make(self):
        return multi.Fixture().configure(troop=68,tier=2)
    def test_only_live_native_index_zero_is_targetable(self):
        f=self.make();f.joined()
        f.stats(host=80,enemies=multi.enemy_rows(68,[271]))
        for target in (1,-1):
            with self.assertRaises(CommandError):
                f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',1,[target]]])
        self.assertTrue(f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',1,[0]]]))
        with self.assertRaises(CommandError):
            f.inp(f.a,'choose',input_id=1,kind='skill',item=1,target=1)
        self.assertTrue(f.inp(f.a,'choose',input_id=1,kind='skill',item=1,target=0))
    def test_surviving_enemy_cannot_settle_victory(self):
        f=self.make();f.joined()
        f.stats(host=80,enemies=multi.enemy_rows(68,[1]))
        f.obs('end',result=0)
        with self.assertRaises(CommandError):f.part(1)
        self.assertEqual(f.s.progress.revision,0)
    def test_complete_zero_native_roster_settles_exactly_once(self):
        f=self.make();f.joined();f.stats(host=80,enemies=multi.enemy_rows(68,[0]));f.obs('end',result=0)
        self.assertTrue(f.part(1,bag=dict(f.hbag,gold=375)))
        self.assertTrue(f.part(2,bag=dict(f.gbag,gold=400)))
        self.assertFalse(f.part(2,bag=dict(f.gbag,gold=400)))
        self.assertEqual(f.status()['phase'],'committed')
        self.assertEqual(f.s.progress.revision,1)
        self.assertEqual(f.s.progress.values,{'ss.37.8.D':True})

    def test_escape_report_cannot_omit_only_enemy(self):
        f=self.make();f.joined()
        f.inp(f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        f.inp(f.a,'choose',input_id=1,kind='escape',item=0,target=-1)
        f.inp(f.b,'finish',input_id=1,accepted=True)
        seq=f.s.reverse.observed.seq
        stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':multi.enemy_rows(68,[271])}
        report=dict(offer_id=1,observation_seq=seq,input_id=1,host_actor=202,native_escape=True,success=True,
                    character=dict(f.hchar,hp=79),bag=dict(f.hbag,gold=70),stats=stats)
        with self.assertRaises(CommandError):
            f.cmd(f.b,'reverse_escape_report',**dict(report,stats=dict(stats,enemies=[])))
        self.assertEqual(f.s.reverse.observed.seq,seq)
        self.assertTrue(f.cmd(f.b,'reverse_escape_report',**report))
        self.assertEqual(f.s.reverse.observed.stats['enemies'],stats['enemies'])

    def test_exact_tier2_scope_not_wrong_tier_or_other_group(self):
        from reverse_battle import REVERSE_MULTI_ENEMY_TROOPS
        f=self.make();f.start()
        self.assertEqual(REVERSE_MULTI_ENEMY_TROOPS[(37,8,68)],(41,))
        self.assertEqual(f.status()['phase'],'watching')
        self.assertEqual([(r[0],r[1]) for r in f.s.reverse.observed.stats['enemies']],[(41,0)])
        self.assertEqual(f.s.reverse.observed.stats['enemies'][0][2],300)
        bad=multi.Fixture()
        with self.assertRaises(CommandError):bad.configure(troop=68,tier=1)
        self.assertIsNone(bad.s.solo.current())
        for troop,event in ((68,31),(69,31),(70,31),(70,8)):
            f=multi.Fixture().configure(troop=troop,tier=2,event=event)
            self.assertEqual(f.status()['phase'],'unavailable')
            self.assertEqual(f.s.solo.current()['phase'],'active')
    def test_exact_roster_rejects_replaced_missing_extra_member(self):
        f=self.make();f.start();original=multi.enemy_rows(68);seq=f.s.reverse.observed.seq
        wrong=[list(r) for r in original];wrong[0][0]=40
        replaced=[list(r) for r in original];replaced[0][0]=42
        for rows in ([],wrong,replaced,original+original):
            with self.assertRaises(CommandError):f.stats(enemies=rows)
            self.assertEqual(f.s.reverse.observed.seq,seq)
            self.assertEqual(f.s.reverse.observed.stats['enemies'],original)
        with self.assertRaises(CommandError):f.obs('action',side='enemy',subject=40,item=49)
        self.assertTrue(f.obs('action',side='enemy',subject=41,item=49))
    def test_skill9_fresh_native_single_roster_and_no_explicit_index(self):
        from test_reverse_certain_hit import ReverseCertainHitTests
        helper=ReverseCertainHitTests();f=helper.pair(68)
        with self.assertRaises(CommandError):helper.open(f,9,[['skill',9,[0]]])
        self.assertTrue(helper.open(f,9))
        with self.assertRaises(CommandError):helper.choose(f,9,0)
        self.assertTrue(helper.choose(f,9))
        self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
        self.assertTrue(f.obs('action',side='actor',subject=202,item=9))
    def test_native_source_exact_noop_page_and_action_list(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[2]
        for rel in ('guest/Mods/bs2_coop_reverse_owner/main.rb','host/Mods/bs2_coop_reverse_host_join/main.rb'):
            source=(root/rel).read_text(encoding='utf-8')
            helper=source.split('  def self.reviewed_tier2_troop?(db,troop)\n',1)[1].split('  def self.reviewed_encounter?',1)[0]
            self.assertIn('return true unless [68,69].include?(troop)',helper)
            self.assertIn('db.pages.length==1',helper)
            self.assertIn('page.list[0].code==0',helper)
            self.assertIn('page.list[0].parameters==[]',helper)
            for gate in ('turn_valid','turn_ending','enemy_valid','actor_valid','switch_valid'):
                self.assertIn('c.'+gate,helper)
            self.assertIn('enemy.note.empty?',helper)
            self.assertIn('[[49,0,5],[222,0,5]]',helper)
            self.assertIn('68=>[41]',source)
            self.assertIn('69=>[41,41]',source)
            self.assertNotIn('70=>',source)
            self.assertIn('db.members.map{|m|[m.enemy_id,m.hidden]}==expected.map{|id|[id,false]}',source)
        preview=(root/'host/Mods/bs2_coop_reverse_preview/main.rb').read_text(encoding='utf-8')
        self.assertIn('BS2CoopReverseHostJoin.reviewed_tier2_troop?($data_troops[troop],troop)',preview)
