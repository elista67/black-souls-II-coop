import tempfile,unittest
from pathlib import Path
from checkpoint_repo import CheckpointRepository
from guest_bag import GuestBag
from world_progress_store import ProgressStore
class CheckpointBagTest(unittest.TestCase):
    def test_guest_bag_preserved_alongside_world(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);rules={'ss.51.13.D':'bool'};repo=CheckpointRepository(root,rules)
            gen='coop-20261227151533-12345678'
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t25\t61\t201\t2\nF\tss.51.13.D\t1\nG\t100\nB\titem\t1\t2\nB\tweapon\t8\t1\n')
            repo.commit(gen)
            cp=repo.seed(ProgressStore(rules),gen)
            bag=GuestBag();bag.seed(cp['guest_bag'])
            self.assertEqual(bag.bag,{'gold':100,'entries':[['item',1,2],['weapon',8,1]]})
