"""Reconnect rendering and map transition fence regression; real local server/bridge."""
import asyncio,json,tempfile,time,unittest
from pathlib import Path
from client import Client
from bridge import run_bridge,write_atomic,read_position_after
from protocol import MAX_FRAME,SMALL_FRAME,ProtocolError,send
from server import Session
from partner_hud import PeerDisplay

async def until(predicate,seconds=4):
    async def poll():
        while not predicate():await asyncio.sleep(.035)
    await asyncio.wait_for(poll(),seconds)

def data(map_id,x=24,y=33):
    return {'map_id':map_id,'x':x,'y':y,'hp':5,'mhp':10,'mp':3,'mmp':5}

def peer(map_id,ready=True,online=True):
    p={'id':2,'online':online,'position':{'map_id':map_id,'x':24,'y':33,'direction':2,'seq':1}}
    if not ready:p['position_ready']=False
    return {'players':[p]}

class MapTransitionDisplayTest(unittest.TestCase):
    def test_map_change_erases_contradictory_cached_hud_but_not_same_map(self):
        h=PeerDisplay()
        h.presence(peer(51),1)
        self.assertTrue(h.receive({'type':'hud_peer','role':2,'data':data(51)},1,now=1))
        h.presence(peer(51),1)
        self.assertIn('51\t24\t33',h.encode('online',1,now=1.1))
        # HUD telemetry can precede the position snapshot: do not show the
        # future map while the accepted position remains on map51.
        self.assertFalse(h.receive({'type':'hud_peer','role':2,'data':data(37)},1,now=1.15))
        self.assertIn('51\t24\t33',h.encode('online',1,now=1.16))
        h.presence(peer(37),1)
        self.assertEqual(h.encode('online',1,now=1.2),'BS2HUD1\twaiting\t1\n')
        # Conversely, a delayed old report cannot repopulate stale map51.
        self.assertFalse(h.receive({'type':'hud_peer','role':2,'data':data(51)},1,now=1.25))
        h.presence(peer(37),1)
        self.assertEqual(h.encode('online',1,now=1.26),'BS2HUD1\twaiting\t1\n')
        self.assertTrue(h.receive({'type':'hud_peer','role':2,'data':data(37)},1,now=1.3))
        self.assertIn('37\t24\t33',h.encode('online',1,now=1.4))
        self.assertFalse(h.receive({'type':'hud_peer','role':2,'data':data(51)},1,now=1.45))
        self.assertIn('37\t24\t33',h.encode('online',1,now=1.46))
        h.presence(peer(37,online=False),1)
        h.presence(peer(37,ready=False),1)
        self.assertFalse(h.receive({'type':'hud_peer','role':2,'data':data(51)},1,now=1.5))
        self.assertEqual(h.encode('online',1,now=1.6),'BS2HUD1\twaiting\t1\n')
        h.presence(peer(51),1)
        self.assertTrue(h.receive({'type':'hud_peer','role':2,'data':data(51)},1,now=1.7))
        self.assertIn('51\t24\t33',h.encode('online',1,now=1.8))

    def test_resume_file_requires_fresh_changed_timestamp(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'position.tsv'
            self.assertIsNone(read_position_after(f,None))
            write_atomic(f,'51\t24\t33\t2\n')
            stamp=f.stat().st_mtime_ns
            self.assertIsNone(read_position_after(f,stamp))
            time.sleep(.025)
            write_atomic(f,'51\t24\t33\t2\n')
            self.assertEqual(read_position_after(f,stamp),(51,24,33,2))
            write_atomic(f,'bad\n')
            self.assertIsNone(read_position_after(f,stamp))

class RejoinDisplayWireTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.s=Session()
        self.listener=await asyncio.start_server(self.s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        self.port=self.listener.sockets[0].getsockname()[1]
        self.clients=[];self.tasks=[]
    async def asyncTearDown(self):
        for c in self.clients:await c.close()
        for t in self.tasks:t.cancel()
        await asyncio.gather(*self.tasks,return_exceptions=True)
        self.listener.close();await self.listener.wait_closed();await self.s.close()
    async def connect(self,name,token=None):
        c=Client();self.clients.append(c)
        await c.connect('127.0.0.1',self.port,name,resume=token)
        return c
    async def snapshot_until(self,c,predicate):
        async def poll():
            while True:
                rec=await c.next_message()
                if rec['type']=='snapshot' and predicate(rec):return rec
        return await asyncio.wait_for(poll(),4)
    async def start_bridge(self,folder,name,resume=None):
        ready=asyncio.Event()
        t=asyncio.create_task(run_bridge('127.0.0.1',self.port,name,folder,ready=ready,resume=resume,
                                        resume_token_file=folder/'test-token.tsv'))
        self.tasks.append(t);await asyncio.wait_for(ready.wait(),3);return t
    def row(self,path,result):
        try:return result in path.read_text().splitlines()
        except OSError:return False

    async def test_real_wire_rejoin_preserves_authoritative_pos_but_hides_unconfirmed(self):
        host,guest=await self.connect('Host'),await self.connect('Guest')
        await host.move(51,22,33,2);await guest.move(51,24,33,4)
        await self.snapshot_until(host,lambda s:all(p['position'] for p in s['players']))
        self.assertEqual(host.visible_peers(51)[0]['id'],2)
        old=self.s.players[2].pos.copy();token=guest.token
        await guest.close()
        await self.snapshot_until(host,lambda s:not s['players'][1]['online'])
        self.assertEqual(host.visible_peers(51),[])
        resumed=await self.connect('Guest',token)
        self.assertEqual(resumed.seq,old['seq']+1)
        snap=await self.snapshot_until(host,lambda s:s['players'][1]['online'])
        self.assertEqual(snap['players'][1]['position'],old)
        self.assertFalse(snap['players'][1]['position_ready'])
        self.assertEqual(host.visible_peers(51),[])
        self.assertEqual(self.s.players[2].pos,old)
        # Replayed sequence cannot confirm old render coordinates.
        await send(resumed.writer,{'type':'position','map_id':51,'x':40,'y':40,'direction':2,'seq':old['seq']})
        await asyncio.sleep(.15)
        self.assertFalse(self.s.players[2].position_confirmed)
        with self.assertRaises(ProtocolError):
            await host.world_request('signal_send',signal_id='nopeer',signal_kind='here',map_id=51,x=22,y=33)
        # The resumed game actually loads elsewhere; avatar appears only there.
        await resumed.move(37,2,3,6)
        await self.snapshot_until(host,lambda s:s['players'][1]['position']['map_id']==37)
        self.assertEqual(host.visible_peers(51),[])
        self.assertEqual(host.visible_peers(37)[0]['position']['x'],2)
        self.assertTrue(self.s.players[2].position_confirmed)
        await resumed.move(51,25,33,4)
        await self.snapshot_until(host,lambda s:s['players'][1]['position']['map_id']==51)
        self.assertEqual(host.visible_peers(37),[])
        self.assertEqual(host.visible_peers(51)[0]['position']['x'],25)

    async def test_real_bridges_do_not_publish_old_resume_file_and_follow_target(self):
        with tempfile.TemporaryDirectory() as d:
            host,guest=Path(d)/'host',Path(d)/'guest';host.mkdir();guest.mkdir()
            await self.start_bridge(host,'Host')
            old_task=await self.start_bridge(guest,'Guest')
            write_atomic(host/'position.tsv','51\t22\t33\t2\n')
            write_atomic(guest/'position.tsv','51\t24\t33\t4\n')
            oldrow='2\t51\t24\t33\t4\t0';out=host/'peers.tsv'
            await until(lambda:self.row(out,oldrow))
            token=self.s.players[2].token
            old_task.cancel();await asyncio.gather(old_task,return_exceptions=True)
            await until(lambda:self.s.players[2].writer is None and not self.row(out,oldrow))
            await self.start_bridge(guest,'Guest',token)
            # Old file is still present, bridge must not send it as new position.
            await asyncio.sleep(.7)
            self.assertFalse(self.s.players[2].position_confirmed)
            self.assertFalse(self.row(out,oldrow))
            self.assertTrue(all(not r.startswith('2\t') for r in out.read_text().splitlines()))
            # Native periodic rewrite of unchanged stationary coordinates is
            # enough to establish a fresh current map and higher sequence.
            write_atomic(guest/'position.tsv','51\t24\t33\t4\n')
            await until(lambda:self.row(out,'2\t51\t24\t33\t4\t1'))
            write_atomic(guest/'position.tsv','37\t2\t3\t6\n')
            await until(lambda:self.row(out,'2\t37\t2\t3\t6\t2'))
            self.assertFalse(self.row(out,'2\t51\t24\t33\t4\t1'))

if __name__=='__main__':unittest.main()
