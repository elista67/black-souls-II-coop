import asyncio,tempfile,unittest,json
from pathlib import Path
from bridge import run_bridge,write_atomic
from guest_bag import GuestBag,MAX_BAG_ENTRIES
from protocol import MAX_FRAME
from gameplay import CommandError
from server import Session
class GuestBagTests(unittest.TestCase):
    def test_guest_import_once_and_host_consumes(self):
        q=GuestBag()
        offer={'bag':{'gold':20,'entries':[['item',5,4],['weapon',1,1]]}}
        with self.assertRaises(CommandError):q.offer(1,offer,{1,2})
        q.offer(2,offer,{1,2})
        with self.assertRaises(CommandError):q.offer(2,offer,{1,2})
        update={'expected_revision':1,'bag':{'gold':20,'entries':[['item',5,3],['weapon',1,1]]}}
        with self.assertRaises(CommandError):q.update(2,update)
        q.update(1,update)
        self.assertEqual(q.bag['entries'],[['item',5,3],['weapon',1,1]])
        with self.assertRaises(CommandError):q.update(1,update)
        self.assertEqual(q.revision,2)
    def test_maximum_bag_fits_frame(self):
        q=GuestBag()
        q.offer(2,{'bag':{'gold':999999999,'entries':[['weapon',999999-i,999999] for i in range(MAX_BAG_ENTRIES)]}},{1,2})
        msg=q.snapshot();msg['request_id']='x'*32
        self.assertLess(len(json.dumps(msg,separators=(',',':')).encode())+1,MAX_FRAME)
class GuestBagBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_keep_independent_bag(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            s=Session()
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
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,bag_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(b/'guest-bag-offer.tsv','init\t100\nI\t5\t4\nW\t8\t1\n')
                await wait(a/'guest-bag-state.tsv','I\t5\t4')
                write_atomic(a/'guest-bag-update.tsv','use1\t1\t100\nI\t5\t3\nW\t8\t1\n')
                await wait(b/'guest-bag-state.tsv','I\t5\t3')
                write_atomic(b/'guest-bag-offer.tsv','bad\t1000\nI\t5\t99\n')
                await wait(b/'guest-bag-receipt.tsv','bad\trejected')
                self.assertEqual(s.guest_bag.bag['entries'],[['item',5,3],['weapon',8,1]])
                self.assertEqual(s.guest_bag.bag['gold'],100)
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
