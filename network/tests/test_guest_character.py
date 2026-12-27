import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from guest_character import GuestCharacter
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session
class CharacterTests(unittest.TestCase):
    def test_guest_initial_then_host_authority(self):
        q=GuestCharacter()
        data=dict(template=1,class_id=13,level=1,exp=0,hp=100,mp=20,tp=0,equips=[[0,'weapon',1],[1,'armor',2]])
        q.offer(2,{'character':data},{1,2})
        with self.assertRaises(CommandError):q.offer(2,{'character':data},{1,2})
        value=dict(data,hp=50,equips=[[0,'weapon',1],[1,'none',0]])
        with self.assertRaises(CommandError):q.update(2,{'expected_revision':1,'character':value})
        q.update(1,{'expected_revision':1,'character':value})
        self.assertEqual(q.value['equips'][1],[1,'none',0])
        with self.assertRaises(CommandError):q.update(1,{'expected_revision':2,'character':dict(value,template=2)})
class CharacterBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_gear_and_stats(self):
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
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,character_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(b/'guest-character-offer.tsv','init\t1\t13\t1\t0\t100\t20\t0\n0\tW\t1\n1\tA\t2\n')
                await wait(a/'guest-character-state.tsv','1\tA\t2')
                write_atomic(a/'guest-character-update.tsv','update\t1\t1\t13\t2\t20\t90\t10\t5\n0\tW\t1\n1\tN\t0\n')
                await wait(b/'guest-character-state.tsv','1\tN\t0')
                self.assertEqual(s.guest_character.value['level'],2)
                self.assertEqual(s.guest_character.value['hp'],90)
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
