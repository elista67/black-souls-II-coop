import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from checkpoint_repo import CheckpointRepository
from protocol import MAX_FRAME
from server import Session
class CheckpointBridgeTest(unittest.IsolatedAsyncioTestCase):
    async def test_host_new_stage_committed_and_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ipc=root/'ipc';ipc.mkdir()
            rules={'ss.51.13.D':'bool'}
            repo=CheckpointRepository(root/'checkpoint',rules)
            s=Session(progress_rules=rules)
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1]
            ready=asyncio.Event()
            task=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',ipc,ready=ready,checkpoint_repo=repo))
            try:
                await asyncio.wait_for(ready.wait(),3)
                gen='coop-20261227151533-12345678'
                repo.path(gen,'.rvdata2').write_bytes(b'local engine blob')
                write_atomic(repo.path(gen,'.tsv'),f'BS2CHECKPOINT1\t{gen}\t51\t25\t61\t201\t0\nF\tss.51.13.D\t1\n')
                async def wait():
                    p=ipc/'checkpoint-result.tsv'
                    while not p.exists():await asyncio.sleep(.05)
                    return p.read_text()
                result=await asyncio.wait_for(wait(),5)
                self.assertEqual(result,f'{gen}\tcommitted\n')
                self.assertTrue(repo.latest()['world']['ss.51.13.D'])
            finally:
                task.cancel();await asyncio.gather(task,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
