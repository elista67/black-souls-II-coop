"""Unverified tier2 troops must remain ordinary solo, never reverse join."""
from pathlib import Path
import unittest
from gameplay import CommandError
from reverse_battle import REVERSE_MULTI_ENEMY_TROOPS, REVERSE_EVENTS
import test_reverse_multienemy as multi
import test_reverse_battle as base

class ReverseTier2MultiEnemyTests(unittest.TestCase):
    def make(self,troop=69,**extra):return multi.Fixture().configure(troop=troop,tier=2,**extra)
    def assert_excluded(self,f,troop):
        self.assertNotIn((37,8,troop),REVERSE_EVENTS)
        self.assertNotIn((37,8,troop),REVERSE_MULTI_ENEMY_TROOPS)
        self.assertEqual(f.status()['phase'],'unavailable')
        self.assertEqual(f.s.solo.current()['phase'],'active')

    def test_exact_tier2_scope_and_solo_fallback(self):
        for troop in (68,69,70):
            with self.subTest(troop=troop):
                self.assert_excluded(self.make(troop),troop)
                bad=multi.Fixture()
                with self.assertRaises(CommandError):bad.configure(troop=troop,tier=1)
                self.assertIsNone(bad.s.solo.current())
                self.assertEqual(self.make(troop,event=31).status()['phase'],'unavailable')
        f=self.make(enabled=False)
        with self.assertRaises(CommandError):f.status()
        self.assertEqual(f.s.solo.current()['phase'],'active')

    def denied(self,f,command):
        import copy
        before=(f.s.reverse.observed.seq,copy.deepcopy(f.s.progress.values),
                f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision,
                copy.deepcopy(f.s.solo.current()),f.status())
        with self.assertRaises(CommandError):command()
        after=(f.s.reverse.observed.seq,f.s.progress.values,
               f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision,
               f.s.solo.current(),f.status())
        self.assertEqual(before,after)

    def test_exact_enemy41_identity_not_legacy40_and_complete_dead_rows(self):
        for troop,count in ((68,1),(69,2),(70,3)):
            f=self.make(troop);self.assert_excluded(f,troop)
            self.denied(f,lambda:f.obs('start',troop=troop,location=[37,1,9],owner_actor=10))
            for enemy in (40,41,42):
                for hp in (0,300):
                    rows=[[enemy,i,hp,300,400,400,0,500] for i in range(count)]
                    self.denied(f,lambda:f.stats(enemies=rows))
            self.denied(f,lambda:f.stats(enemies=[]))

    def test_exact_living_target_and_all_enemy_options(self):
        for troop in (68,69,70):
            f=self.make(troop);self.assert_excluded(f,troop)
            f.a.pos['y']=4
            self.denied(f,lambda:f.offer())
            for options in ([['skill',1,[0]]],[['skill',14,[0,1,2]]],
                            [['skill',25,[-1]]],[['skill',30,[-1]]],[['skill',30,[0]]]):
                self.denied(f,lambda:f.inp(f.b,'open',input_id=1,actor=202,options=options))
            self.denied(f,lambda:f.inp(f.a,'choose',input_id=1,kind='skill',item=30,target=-1))

    def test_complete_zero_roster_required_for_single_atomic_victory(self):
        for troop,count in ((68,1),(69,2),(70,3)):
            f=self.make(troop);self.assert_excluded(f,troop)
            self.denied(f,lambda:f.stats(host=80,enemies=[[41,i,0,300,400,400,0,500] for i in range(count)]))
            self.denied(f,lambda:f.obs('end',result=0))
            gain=300*count
            self.denied(f,lambda:f.part(1,bag=dict(f.hbag,gold=f.hbag['gold']+gain)))
            self.denied(f,lambda:f.part(2,bag=dict(f.gbag,gold=f.gbag['gold']+gain)))
            self.assertNotIn('ss.37.8.D',f.s.progress.values)

    def test_escape_report_cannot_drop_duplicate_same_db_id(self):
        for troop,count in ((68,1),(69,2),(70,3)):
            f=self.make(troop);self.assert_excluded(f,troop)
            self.denied(f,lambda:f.inp(f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]]))
            rows=[[41,i,300,300,400,400,0,500] for i in range(count)]
            stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':rows}
            report=dict(offer_id=1,observation_seq=f.s.reverse.observed.seq,input_id=1,host_actor=202,native_escape=True,success=True,
                        character=dict(f.hchar,hp=79),bag=dict(f.hbag,gold=70),stats=stats)
            self.denied(f,lambda:f.cmd(f.b,'reverse_escape_report',**report))
            self.denied(f,lambda:f.cmd(f.b,'reverse_escape_report',**dict(report,stats=dict(stats,enemies=rows[:-1]))))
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
            roster=source.split('  def self.multi_enemy_roster(map,event,troop)\n',1)[1].split('  end',1)[0]
            self.assertIn('{66=>[40,40],67=>[40,40,40]}[troop]',roster)
            self.assertNotIn('reviewed_tier2_troop?',source)
            for forbidden in ('68=>','69=>','70=>'):
                self.assertNotIn(forbidden,roster)
            self.assertIn('db.members.map{|m|[m.enemy_id,m.hidden]}==expected.map{|id|[id,false]}',source)
        preview=(root/'host/Mods/bs2_coop_reverse_preview/main.rb').read_text(encoding='utf-8')
        self.assertIn('BS2CoopReverseHostJoin.reviewed_encounter?(status[:origin][0],status[:event],troop)',preview)
        self.assertNotIn('reviewed_tier2_troop?',preview)
