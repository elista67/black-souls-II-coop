import asyncio
import tempfile
import unittest
from pathlib import Path
from avatar_profile import validate_avatar,read_avatar,encode_avatars
from bridge import run_bridge,write_atomic
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session

class AvatarTests(unittest.TestCase):
    def setUp(self):
        self.avatar={'actor':10,'class_id':9,'level':1,'name':'Player','graphic':'$Actor','index':0}
    def test_validate_and_read_hex_unicode(self):
        a=dict(self.avatar,name='\u0418\u0433\u0440\u043e\u043a')
        self.assertEqual(validate_avatar(a),a)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'avatar.tsv'
            p.write_text(f"BS2AVATAR1\t10\t9\t1\t{a['name'].encode().hex()}\t{a['graphic'].encode().hex()}\t0\n",encoding='ascii')
            self.assertEqual(read_avatar(p),a)
    def test_reject_bad_paths_names_and_numbers(self):
        for bad in (dict(self.avatar,graphic='../a'),dict(self.avatar,graphic='c:\\file'),dict(self.avatar,name='x\nz'),dict(self.avatar,actor=True),dict(self.avatar,level=0)):
            with self.assertRaises(CommandError):validate_avatar(bad)
    def test_offline_hides_profile(self):
        snap={'players':[{'id':1,'online':True,'avatar':self.avatar}]}
        self.assertEqual(encode_avatars(snap,'offline',2),'BS2AVATARS1\toffline\t2\n')
        self.assertIn('1\t10\t9\t1\t',encode_avatars(snap,'online',2))

class AvatarNetwork(unittest.IsolatedAsyncioTestCase):
    async def test_real_file_bridges_exchange_own_profiles(self):
        s=Session()
        server=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b';a.mkdir();b.mkdir();ra=asyncio.Event();rb=asyncio.Event()
            ta=asyncio.create_task(run_bridge('127.0.0.1',port,'A',a,ready=ra))
            tb=None
            async def wait(path,row):
                async def poll():
                    while True:
                        try:
                            if row in path.read_text(encoding='ascii'):return
                        except OSError:pass
                        await asyncio.sleep(.03)
                await asyncio.wait_for(poll(),3)
            try:
                await asyncio.wait_for(ra.wait(),2);tb=asyncio.create_task(run_bridge('127.0.0.1',port,'B',b,ready=rb));await asyncio.wait_for(rb.wait(),2)
                write_atomic(a/'avatar.tsv','BS2AVATAR1\t10\t9\t2\t486f7374\t2441\t0\n')
                write_atomic(b/'avatar.tsv','BS2AVATAR1\t4\t3\t1\t4775657374\t2442\t1\n')
                await wait(a/'avatars.tsv','2\t4\t3\t1\t4775657374\t2442\t1')
                await wait(b/'avatars.tsv','1\t10\t9\t2\t486f7374\t2441\t0')
                self.assertEqual(s.players[1].avatar['actor'],10);self.assertEqual(s.players[2].avatar['actor'],4)
            finally:
                tasks=[ta]+([tb] if tb is not None else [])
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                server.close();await server.wait_closed();await s.close()
