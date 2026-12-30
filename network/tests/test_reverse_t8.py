'''Exact ordinary M53/e15/T8 reverse lane; native proof remains separate.'''
from pathlib import Path
import unittest
from gameplay import CommandError
from reverse_battle import REVERSE_EVENTS, REVERSE_MULTI_ENEMY_TROOPS
import test_reverse_battle as base
from test_reverse_native_regressions import method

class T8Fixture(base.ReverseBattleTests):
    def configure(self,event=15):
        super().setUp()
        self.s.command(self.b,dict(type='solo_cancel',lease_id=1))
        self.s.reverse.strict_skill_enabled=True
        self.s.reverse.parity_enabled=True
        self.hfidelity['skills']=[1,2,9,14,25]
        self.hfidelity['learned']=[9,14,25]
        self.a.pos.update(map_id=53,x=18,y=74)
        self.b.pos.update(map_id=53,x=13,y=72)
        self.s.command(self.b,dict(type='solo_request',map_id=53,event_id=event,troop=8,bag_revision=1,character_revision=1))
        self.s.command(self.a,dict(type='solo_approve',lease_id=2,accepted=True,bag_revision=1,character_revision=1))
        return self
    def cmd(self,player,type_,**fields):
        return self.s.command(player,dict(type=type_,lease_id=2)|fields)
    def start_only(self):
        self.assertEqual(self.status()['phase'],'available')
        self.obs('start',troop=8,location=[53,13,72],owner_actor=10)
    def start(self):
        self.start_only();self.stats()
    def stats(self,host=None,guest=100,hp=600,enemies=None):
        rows=[[10,0,guest,100,3,10,0,800]]
        if host is not None:rows.append([202,1,host,100,3,10,0,900])
        return self.obs('stats',stats={'actors':rows,'enemies':[[8,0,hp,600,50,50,0,500]] if enemies is None else enemies})
    def escrow(self):
        self.start();self.a.pos.update(x=16,y=74);self.offer()
        self.cmd(self.a,'reverse_offer_bag',offer_id=1,bag=self.hbag)
    def result(self,kind):return self.s.world_query(dict(type='reverse_result_'+kind,lease_id=2,offer_id=1),slot=1)

fixture=(lambda cls:lambda:cls())(T8Fixture)
del T8Fixture

class ReverseT8Tests(unittest.TestCase):
    def make(self,event=15):return fixture().configure(event)
    def test_exact_tuple_and_other_events_keep_solo_without_reverse_mutation(self):
        self.assertIn((53,15,8),REVERSE_EVENTS)
        self.assertEqual(REVERSE_MULTI_ENEMY_TROOPS[(53,15,8)],(8,))
        for event in (16,17,20,21):
            f=self.make(event)
            self.assertNotIn((53,event,8),REVERSE_EVENTS)
            before=(f.s.reverse.observed.seq,f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision,f.s.solo.current().copy())
            for action in (lambda:f.obs('start',troop=8,location=[53,13,72],owner_actor=10),
                           lambda:f.stats(),lambda:f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',9,[-1]]]),
                           lambda:f.inp(f.a,'choose',input_id=1,kind='skill',item=9,target=-1),
                           lambda:f.obs('end',result=0),lambda:f.part(1),lambda:f.part(2)):
                with self.assertRaises(CommandError):action()
            self.assertEqual((f.s.reverse.observed.seq,f.s.progress.revision,f.s.guest_bag.revision,f.s.guest_character.revision,f.s.solo.current()),before)
            self.assertEqual(f.status()['phase'],'unavailable')
            self.assertEqual(f.s.solo.current()['phase'],'active')
    def test_first_stats_exact_ordinary_native_hp_mp_and_no_early_ai(self):
        f=self.make();f.start_only()
        seq=f.s.reverse.observed.seq
        for row in ([8,0,599,600,50,50,0,500],[8,0,600,601,50,50,0,500],[8,0,600,600,49,50,0,500],[8,0,600,600,50,51,0,500]):
            with self.assertRaises(CommandError):f.stats(enemies=[row])
        with self.assertRaises(CommandError):f.obs('action',side='enemy',subject=8,item=7)
        self.assertIsNone(f.s.reverse.observed.stats)
        self.assertEqual(f.s.reverse.observed.seq,seq)
        self.assertTrue(f.stats())
    def test_stable_index_exact_maxima_and_native_ai_skill_ids(self):
        f=self.make();f.start()
        original=f.s.reverse.observed.stats['enemies'];seq=f.s.reverse.observed.seq
        for rows in ([],[[7,0,600,600,50,50,0,500]],[[8,1,600,600,50,50,0,500]],original+original,
                     [[8,0,599,601,50,50,0,500]],[[8,0,599,600,50,51,0,500]]):
            with self.assertRaises(CommandError):f.stats(enemies=rows)
            self.assertEqual(f.s.reverse.observed.seq,seq)
            self.assertEqual(f.s.reverse.observed.stats['enemies'],original)
        for enemy,item in ((7,60),(8,58),(8,260),(8,True)):
            with self.assertRaises(CommandError):f.obs('action',side='enemy',subject=enemy,item=item)
        self.assertTrue(f.obs('action',side='enemy',subject=8,item=7))
        self.assertTrue(f.obs('action',side='enemy',subject=8,item=60))
        self.assertTrue(f.stats(hp=0))
        self.assertEqual(f.s.reverse.observed.stats['enemies'][0][:3],[8,0,0])
    def test_distance_six_vs_five_and_fresh_skill9_native_token(self):
        f=self.make();f.start()
        f.a.pos.update(x=17,y=74)
        with self.assertRaises(CommandError):f.offer()
        f.a.pos.update(x=16,y=74);f.offer();f.cmd(f.a,'reverse_offer_bag',offer_id=1,bag=f.hbag)
        f.ready();f.stats(host=80);f.apply_join()
        self.assertEqual(f.status()['phase'],'joined')
        f.stats(host=80) # fresh observed roster after native join
        for targets in ([0],[1],[-1,0]):
            with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',9,targets]])
        self.assertTrue(f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',9,[-1]]]))
        with self.assertRaises(CommandError):f.inp(f.a,'choose',input_id=1,kind='skill',item=9,target=0)
        self.assertTrue(f.inp(f.a,'choose',input_id=1,kind='skill',item=9,target=-1))
        self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
    def test_live_enemy_blocks_settlement_and_native_zero_reward_once(self):
        f=self.make();f.joined();f.stats(host=80,hp=1);f.obs('end',result=0)
        with self.assertRaises(CommandError):f.part(1)
        self.assertEqual(f.s.progress.revision,0)
        f=self.make();f.joined();f.stats(host=80,hp=0);f.obs('end',result=0)
        h=dict(f.hbag,gold=325);g=dict(f.gbag,gold=350)
        self.assertTrue(f.part(1,bag=h));self.assertTrue(f.part(2,bag=g))
        self.assertFalse(f.part(2,bag=g))
        self.assertEqual(f.s.progress.revision,1)
        self.assertEqual(f.s.progress.values,{'ss.53.15.D':True})
        self.assertEqual(f.result('host')['bag'],h);self.assertEqual(f.result('guest')['bag'],g)
    def test_native_source_exact_metadata_and_ordinary_start_gate(self):
        root=Path(__file__).resolve().parents[2]
        names=('guest/Mods/bs2_coop_reverse_owner/main.rb','host/Mods/bs2_coop_reverse_host_join/main.rb')
        texts=[(root/p).read_text('utf-8') for p in names]
        self.assertEqual(method(texts[0],'self.reviewed_t8_troop?'),method(texts[1],'self.reviewed_t8_troop?'))
        for source in texts:
            self.assertIn('return [8] if map==53 && event==15 && troop==8',method(source,'self.multi_enemy_roster'))
            guard=method(source,'self.reviewed_t8_troop?')
            for pin in ('return true unless troop==8','db.pages.length==1','c.turn_a==0','c.turn_b==0',
                        '[7,1,1,2,5],[60,1,2,2,5]','[600,50,70,30,6,30,35,8]',
                        'enemy.gold==250','1188818121','925419662','1425121049','[[21,0,1.0,0.0]]'):
                self.assertIn(pin,guard)
        start=method(texts[0],'self.reviewed_t8_start?')
        for pin in ('!$game_switches[6]','!$game_switches[72]','enemy.hp==600','enemy.mhp==600','enemy.mp==50','enemy.mmp==50'):
            self.assertIn(pin,start)
        self.assertIn('p[:troop]==8 && !reviewed_t8_start?',method(texts[0],'self.begin_native'))
        preview=(root/'host/Mods/bs2_coop_reverse_preview/main.rb').read_text('utf-8')
        self.assertIn('!BS2CoopReverseHostJoin.reviewed_t8_troop?($data_troops[troop],troop)',preview)
