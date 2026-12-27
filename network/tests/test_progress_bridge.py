import asyncio
import tempfile
import unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session
from progress_ipc import encode_progress,read_patch

class ProgressBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_host_patch_reaches_guest_and_guest_cannot_publish(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/'a';b=root/'b'
            a.mkdir();b.mkdir()
            s=Session(progress_rules={'ss.51.13.D':'bool','v.54':'int'})
            server=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=server.sockets[0].getsockname()[1]
            tasks=[]
            async def wait(path,needle):
                async def poll():
                    while not path.exists() or needle not in path.read_text(encoding='ascii'):
                        await asyncio.sleep(.05)
                await asyncio.wait_for(poll(),5)
            try:
                for name,folder in [('host',a),('guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,progress_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                await wait(a/'progress.tsv','online\t1\t0')
                await wait(b/'progress.tsv','online\t2\t0')
                write_atomic(a/'progress-patch.tsv','p1\t0\nss.51.13.D\t1\nv.54\t9\n')
                await wait(a/'progress-receipt.tsv','p1\tchanged')
                await wait(b/'progress.tsv','F\tss.51.13.D\t1')
                self.assertIn('V\tv.54\t9', (b/'progress.tsv').read_text())
                write_atomic(b/'progress-patch.tsv','p2\t1\nss.51.13.D\t0\n')
                await asyncio.sleep(.7)
                self.assertTrue(s.progress.values['ss.51.13.D'])
                write_atomic(a/'progress-patch.tsv','p3\t1\nss.51.13.D\t0\n')
                await wait(b/'progress.tsv','F\tss.51.13.D\t0')
                self.assertEqual(s.progress.revision,2)
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                server.close();await server.wait_closed();await s.close()
            self.assertIn('offline', (b/'progress.tsv').read_text())

    async def test_bad_ipc_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'patch.tsv'
            for data in ['p\t0\nss.51.13.D\t9\n','p\t0\nss.51.13.D\t1\nss.51.13.D\t0\n','p\t0\nbad\t1\n','p\t-1\nss.51.13.D\t1\n']:
                write_atomic(p,data)
                self.assertIsNone(read_patch(p))
            with self.assertRaises(ValueError):encode_progress('online',1,0,{'s.1':1})
