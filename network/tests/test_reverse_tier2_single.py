"""Release exclusion for the unverified single enemy tier2 troop."""
import unittest
from gameplay import CommandError
import test_reverse_multienemy as multi

class ReverseTier2SingleTests(unittest.TestCase):
    def make(self):
        f=multi.Fixture().configure(troop=68,tier=2)
        self.assertEqual(f.status()['phase'],'unavailable')
        self.assertEqual(f.s.solo.current()['phase'],'active')
        return f

    def test_only_live_native_index_zero_is_targetable(self):
        f=self.make();f.a.pos['y']=4
        with self.assertRaises(CommandError):f.offer()
        for target in (0,1,-1):
            with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=1,actor=202,options=[['skill',1,[target]]])
        self.assertEqual(f.s.reverse.observed.seq,0)
        self.assertEqual(f.status()['phase'],'unavailable')

    def test_surviving_enemy_cannot_settle_victory(self):
        f=self.make()
        for hp in (1,0):
            with self.assertRaises(CommandError):f.stats(host=80,enemies=[[41,0,hp,271,400,400,0,500]])
        with self.assertRaises(CommandError):f.obs('end',result=0)
        with self.assertRaises(CommandError):f.part(1)
        self.assertEqual(f.s.progress.revision,0)
        self.assertEqual(f.s.guest_bag.revision,1)
        self.assertNotIn('ss.37.8.D',f.s.progress.values)

    def test_escape_report_cannot_omit_only_enemy(self):
        f=self.make()
        with self.assertRaises(CommandError):f.inp(f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        seq=f.s.reverse.observed.seq
        stats={'actors':[[10,0,90,100,3,10,0,0]],'enemies':[[41,0,271,271,400,400,0,500]]}
        report=dict(offer_id=1,observation_seq=seq,input_id=1,host_actor=202,native_escape=True,success=True,
                    character=dict(f.hchar,hp=79),bag=dict(f.hbag,gold=70),stats=stats)
        for roster in ([],stats['enemies']):
            with self.assertRaises(CommandError):
                f.cmd(f.b,'reverse_escape_report',**dict(report,stats=dict(stats,enemies=roster)))
        self.assertEqual(f.s.reverse.observed.seq,seq)
        self.assertEqual(f.status()['phase'],'unavailable')
