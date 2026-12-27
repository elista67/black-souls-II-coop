import asyncio
import tempfile
import unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from event_ipc import read_event_command,read_report
from protocol import MAX_FRAME
from server import Session
class EventBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_host_target_guest_request_and_resolution(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            s=Session(event_rules={(51,13)})
            server=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=server.sockets[0].getsockname()[1];tasks=[]
            async def wait(path,needle):
                async def poll():
                    while not path.exists() or needle not in path.read_text(encoding='ascii'):await asyncio.sleep(.05)
                await asyncio.wait_for(poll(),5)
            try:
                for name,folder in [('host',a),('guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,event_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(a/'position.tsv','51\t25\t61\t6\n')
                write_atomic(b/'position.tsv','51\t18\t45\t2\n')
                await wait(a/'peers.tsv','2\t51\t18\t45')
                write_atomic(a/'event-report.tsv','51\t13\t18\t46\n')
                await wait(b/'event-status.tsv','T\t51\t13\t18\t46')
                write_atomic(b/'event-command.tsv','g1\trequest\t51\t13\n')
                await wait(b/'event-receipt.tsv','g1\tchanged')
                await wait(a/'event-status.tsv','P\t1\t51\t13')
                write_atomic(a/'event-command.tsv','h1\tresolve\t1\t1\n')
                await wait(a/'event-receipt.tsv','h1\tchanged')
                self.assertIsNone(s.event_intents.snapshot())
                await wait(b/'event-status.tsv','R\t1\t1')
                write_atomic(b/'position.tsv','51\t40\t45\t2\n')
                await wait(a/'peers.tsv','2\t51\t40\t45')
                write_atomic(b/'event-command.tsv','g2\trequest\t51\t13\n')
                await wait(b/'event-receipt.tsv','g2\trejected')
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                server.close();await server.wait_closed();await s.close()
    async def test_bad_file_grammar(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'event.tsv'
            for v in ['bad\trequest\t51\t0\n','bad\tresolve\t1\ttrue\n','bad\tresolve\t1\t2\n','bad!\trequest\t51\t13\n','bad\trequest\t51\t13']:
                write_atomic(f,v);self.assertIsNone(read_event_command(f))
            write_atomic(f,'51\t13\t-1\t46\n');self.assertIsNone(read_report(f))
