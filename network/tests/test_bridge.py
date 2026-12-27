import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from bridge import run_bridge, read_position, write_atomic
from protocol import MAX_FRAME
from server import Session

class BridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_local_engine_adapters_exchange_positions(self):
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b'
            a.mkdir();b.mkdir()
            ra,rb=asyncio.Event(),asyncio.Event()
            ta=asyncio.create_task(run_bridge('127.0.0.1',port,'A',a,ready=ra))
            tb=None
            async def wait_for_peer(path,row):
                async def poll():
                    while True:
                        try:
                            if row in path.read_text():return
                        except FileNotFoundError:pass
                        await asyncio.sleep(.03)
                await asyncio.wait_for(poll(),3)
            try:
                await asyncio.wait_for(ra.wait(),2)
                tb=asyncio.create_task(run_bridge('127.0.0.1',port,'B',b,ready=rb))
                await asyncio.wait_for(rb.wait(),2)
                write_atomic(a/'position.tsv','7\t10\t11\t6\n')
                write_atomic(b/'position.tsv','7\t20\t21\t4\n')
                await wait_for_peer(a/'peers.tsv','2\t7\t20\t21\t4\t0\n')
                await wait_for_peer(b/'peers.tsv','1\t7\t10\t11\t6\t0\n')
                # Incomplete or invalid files must not generate bogus game coordinates.
                write_atomic(a/'position.tsv','7\t-1\t2\t6\n')
                self.assertIsNone(read_position(a/'position.tsv'))
                await asyncio.sleep(.15)
                self.assertEqual(session.players[1].pos['x'],10)
                write_atomic(a/'position.tsv','8\t3\t4\t8\n')
                await wait_for_peer(b/'peers.tsv','1\t8\t3\t4\t8\t1\n')
                # Both mock game processes now share a map; exercise the command channel.
                write_atomic(b/'position.tsv','8\t6\t4\t4\n')
                await wait_for_peer(a/'peers.tsv','2\t8\t6\t4\t4\t1\n')
                write_atomic(a/'command.tsv','flag1\tprogress_set\tdemo.door\ttrue\t0\n')
                await wait_for_peer(a/'receipt.tsv','flag1\tchanged\t')
                await wait_for_peer(b/'gameplay.json','"demo.door":true')
                self.assertTrue(json.loads((b/'gameplay.json').read_text())['world']['flags']['demo.door'])
                write_atomic(b/'command.tsv','guest1\tprogress_set\tdemo.door\tfalse\t1\n')
                await wait_for_peer(b/'receipt.tsv','guest1\trejected\t')
                write_atomic(a/'command.tsv','begin1\tbattle_start\n')
                await wait_for_peer(a/'receipt.tsv','begin1\tchanged\t')
                game=json.loads((a/'gameplay.json').read_text());bid=game['battle']['id']
                write_atomic(a/'command.tsv',f'attack1\tbattle_action\t{bid}\t1\tattack\n')
                await wait_for_peer(a/'receipt.tsv','attack1\tchanged\t')
                write_atomic(b/'command.tsv',f'attack2\tbattle_action\t{bid}\t1\tattack\n')
                await wait_for_peer(b/'receipt.tsv','attack2\tchanged\t')
                self.assertEqual(json.loads((b/'gameplay.json').read_text())['battle']['enemy_hp'],12)
                tb.cancel();await asyncio.gather(tb,return_exceptions=True)
                await wait_for_peer(b/'peers.tsv','BS2COOP1\toffline\t2\t')
                async def peer_gone():
                    while len((a/'peers.tsv').read_text().splitlines())!=1:
                        await asyncio.sleep(.03)
                await asyncio.wait_for(peer_gone(),2)
            finally:
                ta.cancel()
                if tb:tb.cancel()
                await asyncio.gather(*([ta]+([tb] if tb else [])),return_exceptions=True)
                server.close();await server.wait_closed();await session.close()

if __name__=='__main__':unittest.main()
