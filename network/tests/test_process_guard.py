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

if __name__=='__main__':unittest.main()
