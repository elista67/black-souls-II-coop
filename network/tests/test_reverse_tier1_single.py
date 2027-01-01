"""Private exact map37/e8/troop65 reverse candidate; no native proof here."""
import unittest
from pathlib import Path
from gameplay import CommandError
from reverse_battle import REVERSE_EVENTS, REVERSE_MULTI_ENEMY_TROOPS
import test_reverse_multienemy as multi


class ReverseTier1SingleTests(unittest.TestCase):
    def make(self, **kw):
        return multi.Fixture().configure(troop=65, tier=1, **kw)

    def test_exact_tuple_and_tier_other_event_retained_solo_fallback(self):
        self.assertIn((37,8,65), REVERSE_EVENTS)
        self.assertEqual(REVERSE_MULTI_ENEMY_TROOPS[(37,8,65)], (40,))
        f=self.make();f.start()
        self.assertEqual(f.status()['phase'],'watching')
        self.assertEqual([(r[0],r[1]) for r in f.s.reverse.observed.stats['enemies']],[(40,0)])
        other=self.make(event=31)
        self.assertEqual(other.status()['phase'],'unavailable')
        self.assertEqual(other.s.solo.current()['phase'],'active')
        bad=multi.Fixture()
        with self.assertRaises(CommandError):bad.configure(troop=65,tier=2)
        self.assertIsNone(bad.s.solo.current())
        off=self.make(enabled=False)
        with self.assertRaises(CommandError):off.status()
        self.assertEqual(off.s.solo.current()['phase'],'active')

    def test_exact_indexed_roster_even_when_dead_and_no_wrong_enemy_action(self):
        f=self.make();f.start();original=multi.enemy_rows(65);seq=f.s.reverse.observed.seq
        wrong_id=[list(r) for r in original];wrong_id[0][0]=41
        wrong_index=[list(r) for r in original];wrong_index[0][1]=1
        for rows in ([],wrong_id,wrong_index,original+original):
            with self.assertRaises(CommandError):f.stats(enemies=rows)
            self.assertEqual(f.s.reverse.observed.seq,seq)
            self.assertEqual(f.s.reverse.observed.stats['enemies'],original)
        with self.assertRaises(CommandError):f.obs('action',side='enemy',subject=41,item=49)
        self.assertTrue(f.obs('action',side='enemy',subject=40,item=49))
        f.stats(enemies=multi.enemy_rows(65,[0]))
        self.assertEqual(f.s.reverse.observed.stats['enemies'][0][:3],[40,0,0])

    def test_only_live_native_index_zero_is_targetable(self):
        f=self.make();f.joined();f.stats(host=80,enemies=multi.enemy_rows(65,[271]))
        for target in (1,-1):
            with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',1,[target]]])
        self.assertTrue(f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',1,[0]]]))
        with self.assertRaises(CommandError):f.inp(f.a,'choose',input_id=1,kind='skill',item=1,target=1)
        self.assertTrue(f.inp(f.a,'choose',input_id=1,kind='skill',item=1,target=0))

    def test_surviving_enemy_blocks_and_complete_native_victory_commits_once(self):
        f=self.make();f.joined();f.stats(host=80,enemies=multi.enemy_rows(65,[1]));f.obs('end',result=0)
        with self.assertRaises(CommandError):f.part(1)
        self.assertEqual(f.s.progress.revision,0)
        self.assertEqual(f.s.guest_bag.revision,1)
        f=self.make();f.joined();f.stats(host=80,enemies=multi.enemy_rows(65,[0]));f.obs('end',result=0)
        self.assertTrue(f.part(1,bag=dict(f.hbag,gold=375)))
        self.assertTrue(f.part(2,bag=dict(f.gbag,gold=400)))
        self.assertFalse(f.part(2,bag=dict(f.gbag,gold=400)))
        self.assertEqual(f.status()['phase'],'committed')
        self.assertEqual(f.s.progress.revision,1)
        self.assertEqual(f.s.progress.values,{'ss.37.8.D':True})
        self.assertEqual(f.result('host')['bag']['gold'],375)
        self.assertEqual(f.result('guest')['bag']['gold'],400)

    def test_escape_report_cannot_omit_only_enemy(self):
        f=self.make();f.joined()
        f.inp(f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        f.inp(f.a,'choose',input_id=1,kind='escape',item=0,target=-1)
        f.inp(f.b,'finish',input_id=1,accepted=True)
        seq=f.s.reverse.observed.seq
        stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':multi.enemy_rows(65,[271])}
        report=dict(offer_id=1,observation_seq=seq,input_id=1,host_actor=202,native_escape=True,success=True,
                    character=dict(f.hchar,hp=79),bag=dict(f.hbag,gold=70),stats=stats)
        with self.assertRaises(CommandError):
            f.cmd(f.b,'reverse_escape_report',**dict(report,stats=dict(stats,enemies=[])))
        self.assertEqual(f.s.reverse.observed.seq,seq)
        self.assertTrue(f.cmd(f.b,'reverse_escape_report',**report))
        self.assertEqual(f.s.reverse.observed.stats['enemies'],stats['enemies'])
        self.assertEqual(f.s.progress.revision,0)

    def test_native_shape_guard_and_prestart_nonstealth(self):
        root=Path(__file__).resolve().parents[2]
        for rel in ('guest/Mods/bs2_coop_reverse_owner/main.rb','host/Mods/bs2_coop_reverse_host_join/main.rb'):
            text=(root/rel).read_text(encoding='utf-8')
            roster=text.split('  def self.multi_enemy_roster(map,event,troop)\n',1)[1].split('  end',1)[0]
            self.assertIn('return nil unless map==37 && event==BS2BuildProfile.tier_event_id',roster)
            self.assertIn('65=>[40]',roster)
            helper=text.split('  def self.reviewed_tier1_single_troop?(db,troop)\n',1)[1].split('  end',1)[0]
            for want in ('return true unless troop==65','db.pages.length==1','page.span==0','c.turn_valid','c.turn_a==0','c.turn_b==0',
                         '[c.turn_ending,c.enemy_valid,c.actor_valid,c.switch_valid]','[111,101,401,117,337,230,331,121,0,411,0,412,0]',
                         'list[0].parameters==[0,6,0]','list[3].parameters==[50]','list[6].parameters==[0,1,1,13,true]',
                         'list[7].parameters==[6,6,1]','enemy=$data_enemies[40]','enemy.note.empty?','[[49,0,5],[222,0,5]]'):
                self.assertIn(want,helper)
            self.assertIn('reviewed_tier1_single_troop?(db,troop)',text)
        guest=(root/'guest/Mods/bs2_coop_reverse_owner/main.rb').read_text(encoding='utf-8')
        begin=guest.split('  def self.begin_native\n',1)[1].split('  end',1)[0]
        self.assertIn('return if p[:troop]==65 && !reviewed_tier1_single_start?',begin)
        helper=guest.split('  def self.reviewed_tier1_single_start?\n',1)[1].split('  end',1)[0]
        for want in ('!$game_switches[6]','!$game_switches[72]','enemy.hp==300','enemy.mhp==300','enemy.mp==400','enemy.mmp==400'):
            self.assertIn(want,helper)
        preview=(root/'host/Mods/bs2_coop_reverse_preview/main.rb').read_text(encoding='utf-8')
        self.assertIn('BS2CoopReverseHostJoin.reviewed_tier1_single_troop?($data_troops[troop],troop)',preview)


if __name__=='__main__':unittest.main()
