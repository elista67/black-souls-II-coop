import asyncio
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from bridge import run_bridge, write_atomic
from partner_hud import PeerDisplay, read_local, file_stamp, relay_report, validate, TTL
from protocol import MAX_FRAME
from server import Session

DATA={'map_id':51,'x':22,'y':33,'hp':20,'mhp':100,'mp':3,'mmp':10}
ROW='BS2HUDLOCAL1\t51\t22\t33\t20\t100\t3\t10\n'

class PartnerHudTests(unittest.TestCase):
    def test_strict_numeric_bounds_no_extra_data_or_role_override(self):
        self.assertEqual(validate(DATA),DATA)
        self.assertEqual(relay_report({'type':'hud_report','data':DATA},1),
                         {'type':'hud_peer','role':1,'data':DATA})
        for bad in (dict(DATA,hp=101),dict(DATA,mhp=0),dict(DATA,mp=-1),
                    dict(DATA,mp=True),dict(DATA,x=-1),dict(DATA,y=100000),
                    dict(DATA,map_id=0),dict(DATA,password='private'),
                    dict(DATA,mmp=1000000000),{'map_id':1},None):
            self.assertIsNone(validate(bad))
        self.assertIsNone(relay_report({'type':'hud_report','role':2,'data':DATA},1))
        self.assertIsNone(relay_report({'type':'hud_report','data':DATA},3))

    def test_local_reports_only_new_bounded_fresh_complete_files(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'hud-local.tsv'
            self.assertIsNone(read_local(f))
            write_atomic(f,ROW)
            stamp=file_stamp(f)
            self.assertIsNone(read_local(f,stamp))
            self.assertEqual(read_local(f,now_ns=stamp),(stamp,DATA))
            self.assertIsNone(read_local(f,now_ns=stamp-1))
            self.assertIsNone(read_local(f,now_ns=stamp+int(TTL*1e9)))
            for invalid in (ROW.rstrip('\n'), ROW+'malicious\n',ROW.replace('20\t100','101\t100'),ROW.replace('51','0'),ROW.replace('20\t','+20\t'),'X'*129):
                write_atomic(f,invalid)
                self.assertIsNone(read_local(f,now_ns=file_stamp(f)))

    def test_ephemeral_peer_expiry_disconnect_reconnect_and_role_binding(self):
        h=PeerDisplay()
        self.assertEqual(h.encode('connecting',0,now=0),'BS2HUD1\tconnecting\t0\n')
        h.presence({'players':[{'id':2,'online':True}]},1)
        self.assertEqual(h.encode('online',1,now=0),'BS2HUD1\twaiting\t1\n')
        self.assertFalse(h.receive({'type':'hud_peer','role':1,'data':DATA},1,now=2))
        self.assertFalse(h.receive({'type':'hud_peer','role':2,'data':dict(DATA,hp=-1)},1,now=2))
        self.assertTrue(h.receive({'type':'hud_peer','role':2,'data':DATA},1,now=2))
        self.assertEqual(h.encode('online',1,now=2), 'BS2HUD1\tonline\t1\n51\t22\t33\t20\t100\t3\t10\n')
        self.assertEqual(h.encode('online',1,now=2+TTL),'BS2HUD1\tstale\t1\n')
        self.assertEqual(h.encode('offline',1,now=2.1),'BS2HUD1\toffline\t1\n')
        h.presence({'players':[{'id':2,'online':False}]},1)
        self.assertFalse(h.receive({'type':'hud_peer','role':2,'data':DATA},1,now=2.2))
        self.assertEqual(h.encode('online',1,now=2.3),'BS2HUD1\toffline\t1\n')
        h.presence({'players':[{'id':2,'online':True}]},1)
        self.assertEqual(h.encode('online',1,now=2.4),'BS2HUD1\twaiting\t1\n')

class PartnerHudBridgeTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_loopback_bridges_fresh_report_then_stale_disconnect(self):
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'host',Path(d)/'guest'
            a.mkdir();b.mkdir()
            # Prior-launch rows must never be treated as current.
            write_atomic(b/'hud-local.tsv',ROW.replace('20\t100','19\t100'))
            ra,rb=asyncio.Event(),asyncio.Event()
            ta=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',a,ready=ra))
            tb=None
            async def wait(path,text,timeout=4):
                async def poll():
                    while True:
                        try:
                            if path.read_text()==text:return
                        except OSError:pass
                        await asyncio.sleep(.035)
                await asyncio.wait_for(poll(),timeout)
            try:
                await asyncio.wait_for(ra.wait(),2)
                tb=asyncio.create_task(run_bridge('127.0.0.1',port,'Guest',b,ready=rb))
                await asyncio.wait_for(rb.wait(),2)
                await wait(a/'hud-peer.tsv','BS2HUD1\twaiting\t1\n')
                await wait(b/'hud-peer.tsv','BS2HUD1\twaiting\t2\n')
                baseline=session.revision
                await asyncio.sleep(.6)
                await wait(a/'hud-peer.tsv','BS2HUD1\twaiting\t1\n')
                write_atomic(b/'hud-local.tsv',ROW)
                await wait(a/'hud-peer.tsv','BS2HUD1\tonline\t1\n51\t22\t33\t20\t100\t3\t10\n')
                write_atomic(a/'hud-local.tsv',ROW.replace('20\t100','90\t100'))
                await wait(b/'hud-peer.tsv','BS2HUD1\tonline\t2\n51\t22\t33\t90\t100\t3\t10\n')
                self.assertEqual(session.revision,baseline)
                self.assertNotIn('hud',str(session.snapshot()))
                self.assertIsNone(session.players[1].pos)
                self.assertIsNone(session.players[2].pos)
                # With both bridges alive, no engine heartbeat means no live vitals.
                await wait(a/'hud-peer.tsv','BS2HUD1\tstale\t1\n',timeout=5)
                await wait(b/'hud-peer.tsv','BS2HUD1\tstale\t2\n',timeout=5)
                write_atomic(b/'hud-local.tsv',ROW.replace('20\t100','0\t100'))
                await wait(a/'hud-peer.tsv','BS2HUD1\tonline\t1\n51\t22\t33\t0\t100\t3\t10\n')
                tb.cancel();await asyncio.gather(tb,return_exceptions=True)
                await wait(a/'hud-peer.tsv','BS2HUD1\toffline\t1\n')
                await wait(b/'hud-peer.tsv','BS2HUD1\toffline\t2\n')
            finally:
                ta.cancel()
                if tb:tb.cancel()
                await asyncio.gather(*([ta]+([tb] if tb else [])),return_exceptions=True)
                server.close();await server.wait_closed();await session.close()

    async def test_server_uses_authenticated_role_and_drops_fast_repeats(self):
        from client import Client
        from protocol import send
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        a,b=Client(),Client()
        try:
            await a.connect('127.0.0.1',port,'Host')
            await a.next_message()
            await b.connect('127.0.0.1',port,'Guest')
            await a.next_message()
            await b.next_message()
            baseline=session.revision
            with patch('server.MIN_SEND_INTERVAL',2.0):
                await send(b.writer,{'type':'hud_report','role':1,'data':DATA})
                await send(b.writer,{'type':'hud_report','data':DATA})
                await send(b.writer,{'type':'hud_report','data':dict(DATA,hp=99)})
                actual=await asyncio.wait_for(a.next_message(),2)
                self.assertEqual(actual,{'type':'hud_peer','role':2,'data':DATA})
                with self.assertRaises(asyncio.TimeoutError):
                    await asyncio.wait_for(a.next_message(),.3)
            self.assertEqual(session.revision,baseline)
        finally:
            await a.close();await b.close()
            server.close();await server.wait_closed();await session.close()


if __name__=='__main__':unittest.main()
