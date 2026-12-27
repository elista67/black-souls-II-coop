import asyncio
import tempfile
import unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session

class StatsNetworkTest(unittest.IsolatedAsyncioTestCase):
    async def test_host_numeric_hp_and_ap_reach_guest(self):
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);a=base/'a';b=base/'b';a.mkdir();b.mkdir()
            ra=asyncio.Event();rb=asyncio.Event()
            ta=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',a,ready=ra))
            tb=None
            async def wait(path,text):
                async def poll():
                    while True:
                        try:
                            if text in path.read_text(encoding='ascii'): return
                        except OSError:pass
                        await asyncio.sleep(.03)
                await asyncio.wait_for(poll(),3)
            try:
                await asyncio.wait_for(ra.wait(),2)
                tb=asyncio.create_task(run_bridge('127.0.0.1',port,'Guest',b,ready=rb))
                await asyncio.wait_for(rb.wait(),2)
                write_atomic(a/'command.tsv','s1\tbattle_observe\t1\tstart\t1\n')
                await wait(a/'receipt.tsv','s1\tchanged')
                write_atomic(a/'command.tsv','s2\tbattle_observe\t2\tstats\t10,0,588,588,103,103,8,900|201,1,100,100,5,10,0,800\t1,0,50,100,0,0,0,200\n')
                await wait(a/'receipt.tsv','s2\tchanged')
                await wait(b/'battle-stats.tsv','A\t201\t1\t100\t100\t5\t10\t0\t800')
                await wait(b/'battle-stats.tsv','E\t1\t0\t50\t100\t0\t0\t0\t200')
                write_atomic(b/'command.tsv','bad\tbattle_observe\t3\tstats\t10,0,1,588,103,103,8,900\t-\n')
                await wait(b/'receipt.tsv','bad\trejected')
                self.assertEqual(session.observed_battle.stats['actors'][0][2],588)
            finally:
                tasks=[ta]+([tb] if tb is not None else [])
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                server.close();await server.wait_closed();await session.close()
