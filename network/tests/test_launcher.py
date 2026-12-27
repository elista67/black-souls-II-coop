import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from launcher import launch_plan,run_plan
class LauncherTests(unittest.TestCase):
    def test_role_address_work_and_password_rules(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';game.mkdir();(game/'Game.exe').touch()
            p=launch_plan('host',game,'','127.0.0.1','Host','test')
            self.assertEqual(p.work,game.parent/'game-coop-host');self.assertEqual(p.port,38765)
            with self.assertRaises(ValueError):launch_plan('guest',game,'','8.8.8.8','Guest','long-password',True)
            with self.assertRaises(ValueError):launch_plan('guest',game,'','192.168.1.1','Guest','long-password',False)
            with self.assertRaises(ValueError):launch_plan('guest',game,'','192.168.1.1','Guest','short',True)
            self.assertTrue(launch_plan('guest',game,'','192.168.1.1','Guest','long-password',True,reconnect=True).reconnect)
    def test_checkpoint_and_roles(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';game.mkdir();(game/'Game.exe').touch();work=Path(d)/'work';(work/'checkpoints').mkdir(parents=True)
            gen='coop-20261228022500-12345678';(work/'checkpoints'/(gen+'.json')).touch()
            self.assertEqual(launch_plan('host',game,work,'127.0.0.1','Host','',checkpoint=gen).resume_checkpoint,gen)
            with self.assertRaises(ValueError):launch_plan('guest',game,work,'127.0.0.1','Guest','',checkpoint=gen)
            with self.assertRaises(ValueError):launch_plan('host',game,work,'127.0.0.1','Host','',reconnect=True)
