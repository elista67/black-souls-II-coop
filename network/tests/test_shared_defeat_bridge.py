import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session

class SharedDefeatBridgeTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_defeat_proof_and_two_ack(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'host';b=root/'guest';a.mkdir();b.mkdir()
            s=Session()
            s.guest_bag.seed({'gold':148,'entries':[['item',1,3]]})
            char={'template':10,'class_id':9,'level':4,'exp':150,'hp':1,'mp':3,'tp':0,'equips':[[0,'weapon',2]]}
            s.guest_character.seed(char)
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1];tasks=[]
            async def wait(path,needle):
                async def poll():
                    while not path.exists() or needle not in path.read_text(encoding='ascii'):await asyncio.sleep(.05)
                    return path.read_text(encoding='ascii')
                return await asyncio.wait_for(poll(),8)
            async def obs(req,row):
                write_atomic(a/'command.tsv',req+'\t'+row+'\n')
                await wait(a/'receipt.tsv',req+'\tchanged')
            async def solo(folder,req,row,receipt='changed'):
                write_atomic(folder/'solo-command.tsv',req+'\t'+row+'\n')
                await wait(folder/'solo-receipt.tsv',req+'\t'+receipt)
            try:
                for name,folder in [('Host',a),('Guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,solo_enabled=True)))
                    await asyncio.wait_for(ready.wait(),5)
                await obs('O1','battle_observe\t1\tstart\t1\t51\t18\t46\t201')
                await obs('O2','battle_observe\t2\tstats\t10,0,0,100,10,10,0,0|201,1,0,100,3,10,0,0\t1,0,0,100,0,0,0,0')
                await obs('O3','battle_observe\t3\tdefeat_proof\t201')
                await obs('O4','battle_observe\t4\tstats\t10,0,1,100,10,10,0,0|201,1,1,100,3,10,0,0\t1,0,30,100,0,0,0,0')
                await obs('O5','battle_observe\t5\tend\t2')
                await wait(b/'battle-observation.tsv','D\t3\t201')
                await solo(b,'D0','death_start\t5\t201\t1\t1\t1','rejected')
                await solo(a,'D1','death_start\t5\t201\t1\t1\t1')
                active=await wait(b/'solo-status.tsv','BS2SOLO2\tonline\t2\tactive\t1')
                self.assertEqual(active.strip().split('\t')[14:],['death','5','0'])
                await solo(b,'D2','finish\t1\t2\t0\t10\t9\t4\t150\t100\t10\t0\nB\tI\t1\t2\nC\t0\tW\t2')
                await wait(a/'solo-status.tsv','BS2SOLO2\tonline\t1\tfinished\t1')
                self.assertEqual(s.guest_bag.bag['gold'],0)
                self.assertEqual(s.guest_character.value['hp'],100)
                self.assertEqual((s.guest_bag.revision,s.guest_character.revision),(2,2))
                self.assertEqual(s.progress.values,{})
                await solo(b,'D3','death_ack\t1\t2\t2','rejected')
                await solo(a,'D4','ack\t1')
                await wait(b/'solo-status.tsv','death\t5\t1')
                await solo(b,'D5','death_ack\t1\t2\t2')
                idle=await wait(a/'solo-status.tsv','BS2SOLO2\tonline\t1\tidle')
                self.assertEqual(idle.strip().split('\t')[11:13],['1','applied'])
                self.assertFalse(s.solo.locked())
                await solo(a,'D6','death_start\t5\t201\t2\t2\t1','rejected')
                self.assertEqual((s.guest_bag.revision,s.guest_character.revision),(2,2))
            finally:
                for task in tasks:task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
