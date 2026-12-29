import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from launcher import launch_plan,run_plan,console
class LauncherTests(unittest.TestCase):
    def test_role_address_work_and_password_rules(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';game.mkdir();(game/'Game.exe').touch()
            p=launch_plan('host',game,'','127.0.0.1','Host','test')
            self.assertEqual(p.work,game.parent/'game-coop-host');self.assertEqual(p.port,38765);self.assertFalse(p.reverse_alpha)
            self.assertTrue(launch_plan('host',game,'','127.0.0.1','Host','test',reverse_alpha=True).reverse_alpha)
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

    def test_console_reprompts_invalid_action_and_fields(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';game.mkdir();(game/'Game.exe').touch()
            answers=['3','1',str(Path(d)/'missing'),str(game),'3','2','wrong','y','not-ip','127.0.0.1','x'*25,'Host',str(game),'','missing','','','local-test']
            with patch('builtins.input',side_effect=answers),patch('launcher.run_plan') as launch,patch('builtins.print') as output:
                console()
            launch.assert_called_once();plan,password=launch.call_args.args
            self.assertEqual((plan.role,plan.game,plan.address,plan.name,password),('host',game,'127.0.0.1','Host','local-test'))
            self.assertGreaterEqual(output.call_count,7)
    def test_console_reprompts_confirmation_and_explicit_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d);(game/'Game.exe').touch()
            with patch('builtins.input',side_effect=['2',str(game),'3','2','3','n']),patch('launcher.run_plan') as launch,patch('builtins.print'):
                console()
            launch.assert_not_called()

    def test_visible_password_reprompt(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d);(game/'Game.exe').touch()
            answers=['2',str(game),'2','y','192.168.1.5','y','Guest','','n','n','short','long-password']
            with patch('builtins.input',side_effect=answers),patch('launcher.run_plan') as launch,patch('builtins.print'):
                console()
            plan,password=launch.call_args.args
            self.assertEqual((plan.address,password),('192.168.1.5','long-password'))

    def test_console_explicit_reverse_alpha_choice(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d);(game/'Game.exe').touch()
            answers=['2',str(game),'2','y','127.0.0.1','Guest','','n','y','local-test']
            with patch('builtins.input',side_effect=answers),patch('launcher.run_plan') as launch,patch('builtins.print'):
                console()
            plan,password=launch.call_args.args
            self.assertTrue(plan.reverse_alpha);self.assertEqual(password,'local-test')
