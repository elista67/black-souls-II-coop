import tempfile,unittest
from pathlib import Path
from checkpoint_repo import CheckpointRepository
from guest_character import GuestCharacter
from world_progress_store import ProgressStore
class CheckpointCharacterTest(unittest.TestCase):
    def test_guest_character_preserved_alongside_world(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);rules={'s.107':'bool'};repo=CheckpointRepository(root,rules)
            gen='coop-20261227151533-12345678'
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t25\t61\t201\t2\nF\ts.107\t1\nG\t100\nB\tarmor\t25\t1\nP\t2\t1\t2\t10\t50\t10\t0\nE\t0\tweapon\t101\nE\t1\tnone\t0\n')
            repo.commit(gen)
            cp=repo.seed(ProgressStore(rules),gen)
            state=GuestCharacter();state.seed(cp['guest_character'])
            self.assertEqual(state.value['level'],2)
            self.assertEqual(state.value['equips'],[[0,'weapon',101],[1,'none',0]])
