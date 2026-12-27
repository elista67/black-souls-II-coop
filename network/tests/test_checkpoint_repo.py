import tempfile,unittest
from pathlib import Path
from checkpoint_repo import CheckpointRepository,CheckpointError
from world_progress_store import ProgressStore
GEN='coop-20261227121300-12345678'
class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.rules={'ss.51.13.D':'bool','v.54':'int'}
        self.repo=CheckpointRepository(self.root,self.rules)
    def tearDown(self):self.tmp.cleanup()
    def stage(self):
        self.repo.path(GEN,'.rvdata2').write_bytes(b'local engine opaque blob')
        self.repo.path(GEN,'.tsv').write_text(f'BS2CHECKPOINT1\t{GEN}\t51\t25\t61\t201\t4\nF\tss.51.13.D\t1\nV\tv.54\t8\n')
    def test_roundtrip_seed_new_session(self):
        self.stage();committed=self.repo.commit(GEN)
        self.assertEqual(self.repo.latest(),committed)
        self.assertEqual(self.repo.commit(GEN),committed)
        store=ProgressStore(self.rules);self.repo.seed(store,GEN)
        self.assertEqual(store.values,{'ss.51.13.D':True,'v.54':8})
        with self.assertRaises(CheckpointError):self.repo.seed(store,GEN)
    def test_corruption_rejected(self):
        self.stage();self.repo.commit(GEN)
        self.repo.path(GEN,'.rvdata2').write_bytes(b'changed')
        with self.assertRaises(CheckpointError):self.repo.load(GEN)
    def test_incomplete_or_uncommitted_rejected(self):
        self.stage()
        with self.assertRaises(CheckpointError):self.repo.latest()
        self.repo.path(GEN,'.tsv').write_text(f'BS2CHECKPOINT1\t{GEN}\t51\t25\t61\t201\t4\nF\tss.51.13.D\t1\n')
        with self.assertRaises(CheckpointError):self.repo.commit(GEN)
        with self.assertRaises(CheckpointError):self.repo.path('../escape','.json')
