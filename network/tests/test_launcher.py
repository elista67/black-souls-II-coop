import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
import types
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from launcher import launch_plan,run_plan,console
from test_checkpoint_picker import stage_checkpoint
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
            gen='coop-20261228022500-12345678';stage_checkpoint(work,gen)
            self.assertEqual(launch_plan('host',game,work,'127.0.0.1','Host','',checkpoint=gen).resume_checkpoint,gen)
            with self.assertRaises(ValueError):launch_plan('guest',game,work,'127.0.0.1','Guest','',checkpoint=gen)
            with self.assertRaises(ValueError):launch_plan('host',game,work,'127.0.0.1','Host','',reconnect=True)

    def test_console_reprompts_invalid_action_and_fields(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';game.mkdir();(game/'Game.exe').touch()
            answers=['3','1',str(Path(d)/'missing'),'4','2',str(game),'wrong','y','not-ip','127.0.0.1','x'*25,'Host',str(game),'','missing','','','','local-test']
            with patch('builtins.input',side_effect=answers),patch('launcher.run_plan') as launch,patch('builtins.print') as output:
                console()
            launch.assert_called_once();plan,password=launch.call_args.args
            self.assertEqual((plan.role,plan.game,plan.address,plan.name,password),('host',game,'127.0.0.1','Host','local-test'))
            self.assertGreaterEqual(output.call_count,7)
    def test_console_reprompts_confirmation_and_explicit_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d);(game/'Game.exe').touch()
            with patch('builtins.input',side_effect=['2',str(game),'4','2','3','n']),patch('launcher.run_plan') as launch,patch('builtins.print'):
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

    def test_console_diagnostics_action_no_password_or_launch(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d);(game/'Game.exe').touch()
            answers=['2',str(game),'3','y','n']
            with patch('builtins.input',side_effect=answers),patch('launcher.run_diagnostics',return_value='safe report') as diagnostic,patch('launcher.run_plan') as launch,patch('launcher.install') as install,patch('builtins.print') as output:
                console()
            diagnostic.assert_called_once_with(str(game),'guest',True,'',False,False)
            output.assert_any_call('safe report')
            launch.assert_not_called();install.assert_not_called()

    def test_console_explicit_one_target(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d);(game/'Game.exe').touch()
            answers=['2',str(game),'3','n','y','192.168.1.5','y']
            with patch('builtins.input',side_effect=answers),patch('launcher.run_diagnostics',return_value='safe report') as diagnostic,patch('launcher.run_plan') as launch,patch('launcher.install') as install,patch('builtins.print'):
                console()
            diagnostic.assert_called_once_with(str(game),'guest',False,'192.168.1.5',True,True)
            launch.assert_not_called();install.assert_not_called()

    def test_gui_diagnostic_click_no_install_play_password_or_duplicate(self):
        from launcher import gui
        variables=[];buttons={};threads=[]
        class Var:
            def __init__(self,value=None):
                self.value=value;self.get_count=0;variables.append(self)
            def get(self):
                self.get_count+=1
                return self.value
            def set(self,value):
                self.value=value
                for callback in getattr(self,'callbacks',[]):callback()
            def trace_add(self,mode,callback):
                self.callbacks=getattr(self,'callbacks',[])+[callback]
        def button(parent,**kw):
            buttons[kw['text']]=kw.get('command')
            return MagicMock()
        class Thread:
            def __init__(self,*,target,daemon):
                self.target=target;threads.append(self)
            def start(self):
                pass
        tk=types.ModuleType('tkinter')
        root=MagicMock()
        root.after.side_effect=lambda delay,fn,*args:fn(*args)
        tk.Tk=lambda:root
        tk.StringVar=tk.BooleanVar=Var
        tk.ttk=MagicMock();tk.ttk.Button=button
        tk.filedialog=MagicMock();tk.messagebox=MagicMock()
        tk.messagebox.askyesnocancel.return_value=True
        def interact():
            variables[0].set('guest')
            variables[1].set('D:/synthetic')
            variables[3].set('192.168.1.5')
            variables[7].set(True)
            callback=buttons['Диагностика подключения / Connection diagnostics']
            callback();callback()
            self.assertEqual(len(threads),1)
            threads[0].target()
        root.mainloop.side_effect=interact
        with patch.dict(sys.modules,{'tkinter':tk}),patch('launcher.threading.Thread',Thread),patch('launcher.run_diagnostics',return_value='safe report') as diagnostic,patch('launcher.run_plan') as launch,patch('launcher.install') as install:
            gui()
        diagnostic.assert_called_once_with('D:/synthetic','guest',False,'192.168.1.5',True,True)
        self.assertEqual(variables[5].get_count,0)
        launch.assert_not_called();install.assert_not_called()
        tk.messagebox.showinfo.assert_called_once()

    def test_console_diagnostics_keeps_raw_path_and_no_preflight_reads(self):
        for raw in ('D:/lexical/path/../selected',r'\\server\share','D:/junction','D:/missing/Game folder'):
            answers=['2',raw,'3','n','n']
            with patch('builtins.input',side_effect=answers),patch('launcher.clean_path',side_effect=AssertionError('path resolved')),patch.object(Path,'is_file',side_effect=AssertionError('file read')),patch('launcher.run_diagnostics',return_value='safe report') as diagnostic,patch('launcher.run_plan') as launch,patch('launcher.install') as install,patch('builtins.print'):
                console()
            diagnostic.assert_called_once_with(raw,'guest',False,'',False,False)
            launch.assert_not_called();install.assert_not_called()

    def test_start_failure_is_safe_but_checkpoint_error_remains_specific(self):
        from launcher import safe_start_failure
        from checkpoint_picker import CheckpointSelectionError
        from connection_errors import ConnectionFailure
        checkpoint=CheckpointSelectionError('changed')
        self.assertEqual(safe_start_failure(checkpoint),str(checkpoint))
        self.assertNotIn('private-identifier',safe_start_failure(OSError('private-identifier')))
        self.assertNotEqual(safe_start_failure(ConnectionFailure('game-password-rejected')),safe_start_failure(OSError('private-identifier')))
