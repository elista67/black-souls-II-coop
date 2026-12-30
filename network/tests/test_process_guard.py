import asyncio
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from bridge import run_bridge, write_atomic
from client import Client
from process_guard import guard_game
from protocol import MAX_FRAME
from server import Session

class GuardTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_child_exit_disconnects_bridge_and_peer(self):
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);ready=asyncio.Event()
            bridge=asyncio.create_task(run_bridge('127.0.0.1',port,'Game',folder,ready=ready))
            peer=Client();g=None;proc=None
            try:
                await asyncio.wait_for(ready.wait(),3)
                await peer.connect('127.0.0.1',port,'Peer')
                write_atomic(folder/'position.tsv','7\t3\t4\t2\n')
                async def wait_position():
                    while session.players[1].pos is None:await asyncio.sleep(.03)
                await asyncio.wait_for(wait_position(),3)
                proc=subprocess.Popen([sys.executable,'-B','-c','import time;time.sleep(.4)'])
                g=asyncio.create_task(guard_game(proc,bridge))
                self.assertEqual(await asyncio.wait_for(g,4),0)
                self.assertTrue(bridge.done())
                async def wait_offline():
                    while session.players[1].writer is not None:await asyncio.sleep(.03)
                await asyncio.wait_for(wait_offline(),3)
                self.assertEqual((folder/'peers.tsv').read_text().split('\t')[1],'offline')
                self.assertIn(2,session.online());self.assertNotIn(1,session.online())
            finally:
                if g and not g.done():g.cancel();await asyncio.gather(g,return_exceptions=True)
                if not bridge.done():bridge.cancel();await asyncio.gather(bridge,return_exceptions=True)
                if proc is not None:proc.wait(timeout=5)
                await peer.close()
                server.close();await server.wait_closed();await session.close()


class GameOperationTests(unittest.IsolatedAsyncioTestCase):
    async def test_bridge_stopped_while_live_game_is_not_reported_closed(self):
        from connection_errors import ConnectionFailure
        from unittest.mock import Mock
        bridge=asyncio.create_task(asyncio.sleep(0))
        await bridge
        game=Mock();game.poll.return_value=None
        with self.assertRaises(ConnectionFailure) as refused:
            await guard_game(game,bridge)
        self.assertEqual(refused.exception.code,'game-bridge-stopped')
        game.terminate.assert_not_called();game.kill.assert_not_called()

    async def test_bridge_failure_is_typed_and_does_not_close_game(self):
        from connection_errors import ConnectionFailure
        from unittest.mock import Mock
        async def fail():raise RuntimeError('private exception')
        bridge=asyncio.create_task(fail());await asyncio.sleep(0)
        game=Mock();game.poll.return_value=None
        with self.assertRaises(ConnectionFailure) as refused:
            await guard_game(game,bridge)
        self.assertEqual(refused.exception.code,'game-bridge-stopped')
        self.assertNotIn('private exception',str(refused.exception))
        game.terminate.assert_not_called();game.kill.assert_not_called()

    async def test_existing_game_refuses_both_roles_and_installer_before_mutation(self):
        from argparse import Namespace
        from unittest.mock import patch
        from connection_errors import ConnectionFailure
        import portable_session as ps
        import install_mods as installer
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';game.mkdir()
            (game/'Game.exe').touch()
            ordinary=game/'Save01.rvdata2';ordinary.write_bytes(b'ordinary')
            args=Namespace(game=game,work=Path(d)/'work')
            with patch('process_guard.game_is_running',return_value=True),patch.object(ps,'prepare') as prepare,patch.object(installer,'atomic') as atomic:
                for launch in (ps.host,ps.guest):
                    with self.assertRaises(ConnectionFailure) as refused:
                        await launch(args,'password')
                    self.assertEqual(refused.exception.code,'game-closed-required')
                with self.assertRaises(ConnectionFailure) as refused:
                    installer.install(game,'host',verify=lambda _:None)
                self.assertEqual(refused.exception.code,'game-closed-required')
                prepare.assert_not_called();atomic.assert_not_called()
            self.assertEqual(ordinary.read_bytes(),b'ordinary')
            self.assertFalse(args.work.exists());self.assertFalse((game/'Mods').exists())

    def test_same_folder_operation_guard_rejects_reentry_but_distinct_copies_allowed(self):
        import os
        from process_guard import guard_operation
        from connection_errors import ConnectionFailure
        if os.name!='nt':self.skipTest('Windows local named mutex')
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'one';other=Path(d)/'two';game.mkdir();other.mkdir()
            with guard_operation(game):
                with self.assertRaises(ConnectionFailure) as refused:
                    with guard_operation(game):pass
                self.assertEqual(refused.exception.code,'game-closed-required')
                with guard_operation(other):pass
            with guard_operation(game):pass

    def test_guard_rejects_unc_before_path_resolution(self):
        import os
        from unittest.mock import patch
        from process_guard import guard_operation
        from connection_errors import ConnectionFailure
        if os.name!='nt':self.skipTest('Windows UNC grammar')
        with patch.object(Path,'resolve',side_effect=AssertionError('UNC resolution forbidden')),patch.object(Path,'lstat',side_effect=AssertionError('UNC stat forbidden')):
            with self.assertRaises(ConnectionFailure) as refused:
                with guard_operation(r'\\untrusted.invalid\share\game'):pass
            self.assertEqual(refused.exception.code,'game-process-check-failed')

    def test_guard_rejects_remote_drive_before_traversal(self):
        from unittest.mock import patch
        from process_guard import guard_operation
        from connection_errors import ConnectionFailure
        with patch('checkpoint_repo.checkpoint_local_drive',return_value=False),patch.object(Path,'resolve',side_effect=AssertionError('remote resolution forbidden')),patch.object(Path,'lstat',side_effect=AssertionError('remote stat forbidden')):
            with self.assertRaises(ConnectionFailure) as refused:
                with guard_operation(Path.cwd()/'synthetic'):pass
            self.assertEqual(refused.exception.code,'game-process-check-failed')

    def test_native_process_query_exact_image_not_just_name(self):
        import os
        from process_guard import game_is_running
        if os.name!='nt':self.skipTest('Windows process image query')
        current=Path(sys.executable).resolve()
        self.assertTrue(game_is_running(current))
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(game_is_running(Path(d)/current.name))

if __name__=='__main__':unittest.main()
