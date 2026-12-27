import asyncio,json,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from guest_bag import GuestBag,MAX_BAG_ENTRIES,validate_bag
from guest_bag_ipc import encode_bag,read_bag_command
from gameplay import CommandError
from protocol import MAX_FRAME,SMALL_FRAME,ProtocolError,receive
from server import Session
from checkpoint_repo import CheckpointRepository

class LargeBagTests(unittest.TestCase):
    def test_capacity_covers_every_item_in_tested_game(self):
        rows=[[kind,i,1] for kind,count in [('item',390),('weapon',500),('armor',260)] for i in range(1,count+1)]
        bag=validate_bag({'gold':0,'entries':rows})
        self.assertEqual(len(bag['entries']),1150)
        self.assertGreater(len(encode_bag('online',2,{'revision':1,'bag':bag})),SMALL_FRAME)
        with tempfile.TemporaryDirectory() as d:
            repo=CheckpointRepository(Path(d),{'s.107':'bool'});gen='coop-20261228021200-12345678'
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t25\t61\t201\t2\nF\ts.107\t0\nG\t0\n'+''.join(f'B\t{k}\t{i}\t{n}\n' for k,i,n in rows))
            repo.commit(gen);self.assertEqual(repo.load(gen)['guest_bag'],bag)
    def test_capacity_bound_and_revision_hints(self):
        rows=[['item',i,1] for i in range(1,MAX_BAG_ENTRIES+2)]
        with self.assertRaises(CommandError):validate_bag({'gold':0,'entries':rows})
        s=Session();s.guest_bag.seed({'gold':0,'entries':rows[:-1]})
        self.assertEqual(s.world_query({'type':'guest_bag_status','known_revision':1}),{'type':'guest_bag_status','revision':1,'unchanged':True})
        self.assertEqual(len(s.world_query({'type':'guest_bag_status','known_revision':0})['bag']['entries']),MAX_BAG_ENTRIES)
        with self.assertRaises(CommandError):s.world_query({'type':'guest_bag_status','known_revision':-1})

class LargeBagNetworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_real_bridges_large_bag_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b';a.mkdir();b.mkdir();s=Session()
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME);port=listener.sockets[0].getsockname()[1];tasks=[]
            rows=[['weapon',999999-i,999999] for i in range(MAX_BAG_ENTRIES)]
            payload=''.join(f'W\t{i}\t{n}\n' for _,i,n in rows)
            async def watch(path,needle):
                async def poll():
                    while not path.exists() or needle not in path.read_text(encoding='ascii'):
                        for t in tasks:
                            if t.done():t.result()
                        await asyncio.sleep(.05)
                await asyncio.wait_for(poll(),10)
            try:
                for name,folder in [('Host',a),('Guest',b)]:
                    ready=asyncio.Event();tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,bag_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(b/'guest-bag-offer.tsv','init\t0\n'+payload)
                await watch(a/'guest-bag-state.tsv','W\t999999\t999999')
                self.assertEqual(len(s.guest_bag.bag['entries']),MAX_BAG_ENTRIES)
                await asyncio.sleep(.8)
                write_atomic(a/'guest-bag-update.tsv','update\t1\t0\n'+payload.replace('W\t999999\t999999\n','W\t999999\t999998\n'))
                await watch(b/'guest-bag-state.tsv','W\t999999\t999998')
                self.assertEqual(s.guest_bag.revision,2)
                self.assertEqual(len((b/'guest-bag-state.tsv').read_text().splitlines())-1,MAX_BAG_ENTRIES)
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True);listener.close();await listener.wait_closed();await s.close()
    async def test_non_inventory_frames_still_limited(self):
        reader=asyncio.StreamReader(limit=MAX_FRAME)
        reader.feed_data(json.dumps({'type':'ping','padding':'x'*SMALL_FRAME}).encode()+b'\n');reader.feed_eof()
        with self.assertRaises(ProtocolError):await receive(reader)
