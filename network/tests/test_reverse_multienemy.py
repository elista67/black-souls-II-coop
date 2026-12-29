"""Bounded map37/e8 reverse multi-enemy lease and indexed roster tests."""
import unittest
from gameplay import CommandError
from reverse_battle import REVERSE_EVENTS, REVERSE_MULTI_ENEMY_TROOPS
import test_reverse_battle as base

def enemy_rows(troop, hp=None):
    ids=REVERSE_MULTI_ENEMY_TROOPS[(37,8,troop)]
    return [[ident,i,300 if hp is None else hp[i],300,400,400,0,500]
            for i,ident in enumerate(ids)]

class Fixture(base.ReverseBattleTests):
    def configure(self,troop=66,event=8,enabled=True,tier=1):
        super().setUp()
        self.s.command(self.b,dict(type='solo_cancel',lease_id=1))
        self.s.reverse_enabled=enabled
        self.s.reverse.strict_skill_enabled=True
        self.s.reverse.parity_enabled=True
        self.hfidelity['skills']=[1,2,14,15,25,33,34]
        self.hfidelity['learned']=[14,15,25,33,34]
        self.a.pos.update(map_id=37,x=1,y=3)
        self.b.pos.update(map_id=37,x=1,y=9)
        self.troop=troop;self.event=event
        self.s.command(self.a,dict(type='solo_context',tier=tier))
        self.s.command(self.b,dict(type='solo_request',map_id=37,event_id=event,troop=troop,bag_revision=1,character_revision=1))
        self.s.command(self.a,dict(type='solo_approve',lease_id=2,accepted=True,bag_revision=1,character_revision=1))
        return self
    def cmd(self,player,type_,**fields):
        return self.s.command(player,dict(type=type_,lease_id=2)|fields)
    def start(self):
        self.assertEqual(self.status()['phase'],'available')
        self.obs('start',troop=self.troop,location=[37,1,9],owner_actor=10)
        self.stats()
    def escrow(self):
        self.start();self.a.pos['y']=4;self.offer()
        self.cmd(self.a,'reverse_offer_bag',offer_id=1,bag=self.hbag)
    def stats(self,host=None,guest=100,enemies=None):
        rows=[[10,0,guest,100,3,10,0,800]]
        if host is not None:rows.append([202,1,host,100,3,10,0,900])
        self.obs('stats',stats={'actors':rows,'enemies':enemy_rows(self.troop) if enemies is None else enemies})
    def result(self,kind):
        return self.s.world_query(dict(type='reverse_result_'+kind,lease_id=2,offer_id=1),slot=1)

# Capture helper in a callable to avoid unittest discovering map51 tests with
# overridden fixture methods.
Fixture=(lambda cls: lambda: cls())(Fixture)

class ReverseMultiEnemyTests(unittest.TestCase):
    def make(self,**changes):
        return Fixture().configure(**changes)
    def test_exact_allowlist_and_retained_solo_fallback(self):
        self.assertEqual(REVERSE_EVENTS,{(51,13,1),(51,14,1),(37,8,66),(37,8,67)})
        for args in (dict(troop=65),dict(troop=69,tier=2),dict(troop=70,tier=2),dict(event=31)):
            f=self.make(**args)
            self.assertEqual(f.status()['phase'],'unavailable')
            self.assertEqual(f.s.solo.current()['phase'],'active')
        disabled=self.make(enabled=False)
        with self.assertRaises(CommandError):disabled.status()
        self.assertEqual(disabled.s.solo.current()['phase'],'active')
        f=self.make(troop=67);f.start()
        self.assertEqual(f.status()['phase'],'watching')
        self.assertEqual(f.status()['troop'],67)
    def test_indexed_duplicate_ids_and_no_missing_dead_enemy(self):
        for troop in (66,67):
            f=self.make(troop=troop);f.start()
            original=enemy_rows(troop);seq=f.s.reverse.observed.seq
            invalid=[[],original[:-1],original+[list(original[0])],[list(row) for row in original]]
            invalid[-1][0][0]=41
            for roster in invalid:
                with self.assertRaises(CommandError):f.stats(enemies=roster)
                self.assertEqual(f.s.reverse.observed.seq,seq)
                self.assertEqual(f.s.reverse.observed.stats['enemies'],original)
            hp=[0]+[300]*(len(original)-1);rows=enemy_rows(troop,hp)
            f.stats(enemies=list(reversed(rows)))
            self.assertEqual(f.s.reverse.observed.stats['enemies'],rows)
            with self.assertRaises(CommandError):f.obs('action',side='enemy',subject=41,item=49)
            self.assertTrue(f.obs('action',side='enemy',subject=40,item=49))
    def test_join_and_exact_living_target_options(self):
        f=self.make(troop=67);f.joined()
        f.stats(host=80,enemies=enemy_rows(67,[0,300,200]))
        for options in ([['skill',1,[0]]],[['skill',14,[0,1,2]]],[['skill',25,[1]]]):
            with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=1,actor=202,options=options)
        self.assertTrue(f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',1,[1,2]],['skill',14,[1,2]],['skill',25,[-1]]]))
        with self.assertRaises(CommandError):f.inp(f.a,'choose',input_id=1,kind='skill',item=14,target=0)
        self.assertTrue(f.inp(f.a,'choose',input_id=1,kind='skill',item=14,target=2))
    def test_incomplete_or_surviving_enemy_cannot_prove_victory(self):
        f=self.make(troop=66);f.joined()
        with self.assertRaises(CommandError):
            f.stats(host=80,enemies=enemy_rows(66,[0,0])[:-1])
        f.stats(host=80,enemies=enemy_rows(66,[0,200]))
        f.obs('end',result=0)
        self.assertEqual(f.status()['phase'],'settlement_required')
        with self.assertRaises(CommandError):f.part(1)
        self.assertEqual(f.s.progress.revision,0)
        self.assertEqual(f.s.guest_bag.revision,1)
    def test_all_native_indexed_enemies_dead_settle_once(self):
        f=self.make(troop=67);f.joined()
        f.stats(host=80,enemies=enemy_rows(67,[0,0,0]))
        f.obs('end',result=0)
        self.assertTrue(f.part(1));self.assertTrue(f.part(2))
        self.assertFalse(f.part(2))
        self.assertEqual(f.status()['phase'],'committed')
        self.assertEqual(f.s.progress.revision,1)
        self.assertTrue(f.s.progress.values['ss.37.8.D'])
        self.assertNotIn('ss.51.13.D',f.s.progress.values)
        self.assertEqual(f.result('host')['bag']['gold'],125)
        self.assertEqual(f.result('guest')['bag']['gold'],150)


    def test_escape_report_cannot_drop_same_id_enemy(self):
        f=self.make(troop=66);f.joined()
        f.inp(f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        f.inp(f.a,'choose',input_id=1,kind='escape',item=0,target=-1)
        f.inp(f.b,'finish',input_id=1,accepted=True)
        seq=f.s.reverse.observed.seq
        stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':enemy_rows(66)}
        fields=dict(offer_id=1,observation_seq=seq,input_id=1,host_actor=202,native_escape=True,success=True,
                    character=dict(f.hchar,hp=79),bag=dict(f.hbag,gold=70),stats=stats)
        with self.assertRaises(CommandError):
            f.cmd(f.b,'reverse_escape_report',**dict(fields,stats=dict(stats,enemies=stats['enemies'][:-1])))
        self.assertEqual(f.s.reverse.observed.seq,seq)
        self.assertEqual(f.status()['phase'],'joined')
        self.assertTrue(f.cmd(f.b,'reverse_escape_report',**fields))
        self.assertEqual(f.status()['phase'],'escape_committed')
        self.assertEqual(f.s.reverse.observed.stats['enemies'],enemy_rows(66))
        self.assertEqual(f.s.progress.revision,0)


    def test_owner_departure_disallows_missing_same_id_member(self):
        import copy
        f=self.make(troop=67);f.s.reverse.owner_escape_enabled=True
        f.b.pos.update(seq=1,direction=2)
        f.joined();f.stats(host=80,guest=70)
        fields=dict(offer_id=1,observation_seq=f.s.reverse.observed.seq,owner_actor=10,
                    native_input=True,safe_boundary=True,can_escape=True)
        self.assertTrue(f.cmd(f.b,'reverse_owner_escape_intent',**fields))
        transition=f.s.reverse.owner_transition
        stats=copy.deepcopy(transition['stats'])
        stats['actors']=[stats['actors'][1]];stats['actors'][0][1]=0
        report=dict(offer_id=1,observation_seq=f.s.reverse.observed.seq,transition_id=transition['id'],
                    owner_actor=10,native_escape=True,success=True,stats=stats,
                    character=dict(f.gchar,hp=70),bag=dict(f.gbag,gold=90))
        with self.assertRaises(CommandError):
            f.cmd(f.b,'reverse_owner_escape_report',**dict(report,stats=dict(stats,enemies=stats['enemies'][:-1])))
        self.assertEqual(f.status()['phase'],'owner_escape_reserved')
        self.assertTrue(f.cmd(f.b,'reverse_owner_escape_report',**report))
        self.assertEqual(f.status()['phase'],'owner_departed')
        self.assertEqual(f.s.reverse.observed.stats['enemies'],enemy_rows(67))
    def test_native_defeat_proof_preserves_exact_multi_enemy_roster(self):
        f=self.make(troop=66);f.joined()
        with self.assertRaises(CommandError):
            f.stats(host=0,guest=0,enemies=enemy_rows(66)[:-1])
        f.stats(host=0,guest=0)
        with self.assertRaises(CommandError):
            f.obs('defeat_proof',native_death=True,native_event=13,host_actor=202)
        f.obs('defeat_proof',native_death=True,native_event=8,host_actor=202)
        f.stats(host=1,guest=1)
        f.obs('end',result=2)
        self.assertEqual(f.s.reverse.settlement['result'],2)
        self.assertEqual(f.s.progress.revision,0)
        self.assertNotIn('ss.37.8.D',f.s.progress.values)


    def test_skill28_interop_with_exact_multi_enemy_indices(self):
        f=self.make(troop=67)
        f.hfidelity['skills']=[1,2,14,15,25,28,33,34]
        f.hfidelity['learned']=[14,15,25,28,33,34]
        f.joined()
        def stats(mp=6,hp=(0,300,200)):
            f.obs('stats',stats={'actors':[[10,0,100,100,3,10,0,800],
                                          [202,1,80,100,mp,10,0,900]],
                                 'enemies':enemy_rows(67,hp)})
        stats()
        for options in ([['skill',28,[0]]],[['skill',28,[-1]]],[['skill',28,[0,1,2]]]):
            with self.assertRaises(CommandError):
                f.inp(f.b,'open',input_id=1,actor=202,options=options)
        self.assertTrue(f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',28,[1,2]]]))
        with self.assertRaises(CommandError):
            f.inp(f.a,'choose',input_id=1,kind='skill',item=28,target=0)
        stats(hp=(0,300,0))
        with self.assertRaises(CommandError):
            f.inp(f.a,'choose',input_id=1,kind='skill',item=28,target=2)
        stats()
        self.assertTrue(f.inp(f.a,'choose',input_id=1,kind='skill',item=28,target=2))
        stats(mp=5)
        with self.assertRaises(CommandError):
            f.inp(f.b,'finish',input_id=1,accepted=True)
        self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=False))
