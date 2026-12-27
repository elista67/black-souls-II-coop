import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from dialogue import Dialogue
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session
class DialogueTests(unittest.TestCase):
    def test_host_authority_and_sequence(self):
        d=Dialogue();players={1:{'map_id':51}}
        msg=dict(seq=1,map_id=51,active=True,background=0,position=2,face='',face_index=0,texts=['Test'],choices=['Yes','No'])
        with self.assertRaises(CommandError):d.report(2,msg,players)
        d.report(1,msg,players)
        self.assertEqual(d.snapshot({1,2})['dialogue']['texts'],['Test'])
        with self.assertRaises(CommandError):d.report(1,msg,players)
        d.report(1,dict(seq=2,map_id=51,active=False),players)
        self.assertIsNone(d.snapshot({1,2})['dialogue'])
    def test_path_or_huge_message_rejected(self):
        d=Dialogue();players={1:{'map_id':51}}
        base=dict(seq=1,map_id=51,active=True,background=0,position=2,face='',face_index=0,texts=['Test'],choices=[])
        for extra in ({'face':'../asset'},{'texts':['x'*601]},{'background':5}):
            with self.assertRaises(CommandError):d.report(1,dict(base,**extra),players)
class DialogueBridgeTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_message_and_close(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'host';b=root/'guest';a.mkdir();b.mkdir()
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
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,dialogue_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(a/'position.tsv','51\t25\t61\t6\n')
                await wait(b/'peers.tsv','1\t51\t25\t61')
                line='Dialogue test: привет'.encode('utf-8').hex()
                write_atomic(a/'dialogue-out.tsv',f'BS2DIALOGUE1\t1\t51\t1\t0\t2\t\t0\nT\t{line}\nC\t596573\n')
                await wait(b/'dialogue-in.tsv',f'T\t{line}')
                write_atomic(a/'dialogue-out.tsv','BS2DIALOGUE1\t2\t51\t0\t0\t0\t\t0\n')
                await wait(b/'dialogue-in.tsv','BS2DIALOGUE1\tonline\t2\t2\t0\t0')
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
