import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from event_intents import EventIntents
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session
class EventBatchTests(unittest.TestCase):
    def test_select_requested_not_first(self):
        q=EventIntents({(51,13),(51,70)})
        p={1:dict(map_id=51,x=25,y=61),2:dict(map_id=51,x=18,y=54)}
        q.report_batch(1,dict(map_id=51,targets=[[13,18,47],[70,18,54]]),p,False)
        q.request(2,dict(map_id=51,event_id=70),p,False)
        self.assertEqual(q.snapshot()['event_id'],70)
        q.resolve(1,dict(intent_id=1,accepted=True),p,False)
        with self.assertRaises(CommandError):q.request(2,dict(map_id=51,event_id=13),p,False)
        q.report_batch(1,dict(map_id=51,targets=[]),p,False)
        self.assertEqual(q.fresh_targets(),[])
    def test_batch_rejects_unreviewed_or_duplicate(self):
        q=EventIntents({(51,13)});p={1:dict(map_id=51,x=25,y=61)}
        for rows in ([[14,1,1]],[[13,1,1],[13,2,2]]):
            with self.assertRaises(CommandError):q.report_batch(1,dict(map_id=51,targets=rows),p,False)
class EventBatchBridgeTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_receive_and_select_second_target(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            s=Session(event_rules={(51,13),(51,70)})
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1];tasks=[]
            async def wait(path,needle):
                async def poll():
                    while not path.exists() or needle not in path.read_text(encoding='ascii'):await asyncio.sleep(.05)
                    return path.read_text(encoding='ascii')
                return await asyncio.wait_for(poll(),6)
            try:
                for name,folder in [('host',a),('guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,event_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(a/'position.tsv','51\t25\t61\t6\n')
                write_atomic(b/'position.tsv','51\t18\t54\t2\n')
                await wait(a/'peers.tsv','2\t51\t18\t54')
                write_atomic(a/'event-report.tsv','B\t51\n13\t18\t47\n70\t18\t54\n')
                out=await wait(b/'event-status.tsv','T\t51\t70\t18\t54')
                self.assertIn('T\t51\t13\t18\t47',out)
                write_atomic(b/'event-command.tsv','g1\trequest\t51\t70\n')
                await wait(a/'event-status.tsv','P\t1\t51\t70')
                write_atomic(a/'event-command.tsv','h1\tresolve\t1\t1\n')
                await wait(b/'event-status.tsv','R\t1\t1')
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
