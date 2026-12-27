import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session

class EquipBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_request_preserves_item_kind(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b';a.mkdir();b.mkdir()
            s=Session();server=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=server.sockets[0].getsockname()[1];tasks=[]
            async def wait(path,needle):
                async def poll():
                    while not path.exists() or needle not in path.read_text(encoding='ascii'):
                        for t in tasks:
                            if t.done():t.result()
                        await asyncio.sleep(.05)
                await asyncio.wait_for(poll(),6)
            try:
                for name,folder in [('host',a),('guest',b)]:
                    ready=asyncio.Event();tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,character_enabled=True,bag_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(b/'guest-character-offer.tsv','init\t1\t13\t1\t0\t100\t20\t0\n0\tW\t1\n1\tN\t0\n')
                write_atomic(b/'guest-bag-offer.tsv','bag\t0\nA\t25\t1\n')
                await wait(a/'guest-character-state.tsv','1\tN\t0')
                await wait(a/'guest-bag-state.tsv','A\t25\t1')
                write_atomic(b/'guest-equip-command.tsv','req\trequest\t1\t1\tA\t25\n')
                await wait(a/'guest-character-state.tsv','P\t1\t1\tA\t25')
                write_atomic(a/'guest-character-update.tsv','update\t1\t1\t13\t1\t0\t100\t20\t0\n0\tW\t1\n1\tA\t25\n')
                await wait(b/'guest-character-state.tsv','1\tA\t25')
                write_atomic(a/'guest-equip-command.tsv','resolve\tresolve\t1\t1\n')
                await wait(b/'guest-character-state.tsv','R\t1\t1')
                self.assertEqual(s.guest_character.value['equips'][1],[1,'armor',25])
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                server.close();await server.wait_closed();await s.close()