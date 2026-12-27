import asyncio
import unittest
from client import Client
from protocol import VERSION, MAX_FRAME, ProtocolError, receive, send
from server import Session

class NetworkTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session = Session('test-password')
        self.server = await asyncio.start_server(self.session.handle, '127.0.0.1', 0, limit=MAX_FRAME)
        self.port = self.server.sockets[0].getsockname()[1]
        self.clients = []

    async def asyncTearDown(self):
        for c in self.clients:
            await c.close()
        self.server.close()
        await self.server.wait_closed()
        await self.session.close()

    async def connect(self,name, resume=None, password='test-password'):
        c=Client()
        self.clients.append(c)
        await c.connect('127.0.0.1',self.port,name,password,resume)
        return c

    async def until(self,c, predicate):
        async def run():
            while True:
                msg=await c.next_message()
                if predicate(msg):
                    return msg
        return await asyncio.wait_for(run(),2)

    @staticmethod
    def has(msg, slot, **conditions):
        if msg['type']!='snapshot':
            return False
        return any(p['id']==slot and all(p.get(k)==v for k,v in conditions.items()) for p in msg['players'])

    async def pair(self):
        a = await self.connect('Grimm')
        b = await self.connect('Друг')
        self.assertEqual((a.id,b.id),(1,2))
        for c in (a,b):
            await self.until(c,lambda m:self.has(m,1,online=True) and self.has(m,2,online=True))
        return a,b

    async def test_two_players_move_and_map_visibility(self):
        a,b=await self.pair()
        await a.move(4,7,11,6)
        await b.move(4,10,15,2)
        ap=dict(map_id=4,x=7,y=11,direction=6,seq=0)
        bp=dict(map_id=4,x=10,y=15,direction=2,seq=0)
        for c in (a,b):
            await self.until(c,lambda m:self.has(m,1,position=ap) and self.has(m,2,position=bp))
        self.assertEqual(a.visible_peers(4)[0]['position'],bp)
        self.assertEqual(b.visible_peers(4)[0]['position'],ap)
        await b.move(5,1,1,8)
        await self.until(a,lambda m:self.has(m,2,position=dict(map_id=5,x=1,y=1,direction=8,seq=1)))
        self.assertEqual(a.visible_peers(4),[])
        self.assertEqual(a.visible_peers(5)[0]['id'],2)

    async def test_disconnect_and_rejoin_preserves_coordinates_and_sequence(self):
        a,b=await self.pair()
        await b.move(3,1,2,4)
        expected=dict(map_id=3,x=1,y=2,direction=4,seq=0)
        await self.until(a,lambda m:self.has(m,2,position=expected))
        token=b.token
        await b.close()
        await self.until(a,lambda m:self.has(m,2,online=False,position=expected))
        self.assertEqual(a.visible_peers(3),[])
        b2=await self.connect('ignored',resume=token)
        self.assertEqual(b2.id,2)
        self.assertEqual(b2.seq,1)
        await self.until(a,lambda m:self.has(m,2,online=True,position=expected))
        await b2.move(3,2,2,6)
        await self.until(a,lambda m:self.has(m,2,position=dict(map_id=3,x=2,y=2,direction=6,seq=1)))

    async def test_capacity_and_resume_auth(self):
        a,b=await self.pair()
        with self.assertRaisesRegex(ProtocolError,'session full'):
            await self.connect('third')
        with self.assertRaisesRegex(ProtocolError,'unknown or player already connected'):
            await self.connect('duplicate',resume=b.token)
        with self.assertRaisesRegex(ProtocolError,'unknown or player already connected'):
            await self.connect('fake',resume='invalid-token')

    async def test_password_and_version(self):
        with self.assertRaisesRegex(ProtocolError,'incorrect session password'):
            await self.connect('bad',password='wrong')
        r,w=await asyncio.open_connection('127.0.0.1',self.port)
        try:
            await send(w,{'type':'hello','version':VERSION+1,'name':'bad','password':'test-password'})
            self.assertIn('version mismatch',(await receive(r))['reason'])
        finally:
            w.close(); await w.wait_closed()

    async def test_stale_sequence_and_spoofed_identity(self):
        a,b=await self.pair()
        await a.move(1,1,1,2)
        await a.move(1,2,1,6)
        await self.until(b,lambda m:self.has(m,1,position=dict(map_id=1,x=2,y=1,direction=6,seq=1)))
        await send(a.writer,{'type':'position','id':b.id,'map_id':1,'x':99,'y':99,'direction':2,'seq':0})
        await send(a.writer,{'type':'ping'})
        await self.until(a,lambda m:m['type']=='pong')
        self.assertEqual(self.session.players[1].pos['x'],2)
        self.assertIsNone(self.session.players[2].pos)
        await send(a.writer,{'type':'position','id':b.id,'map_id':1,'x':3,'y':1,'direction':6,'seq':2})
        await self.until(b,lambda m:self.has(m,1,position=dict(map_id=1,x=3,y=1,direction=6,seq=2)))
        self.assertIsNone(self.session.players[2].pos)

    async def test_invalid_move_does_not_modify_state(self):
        a,b=await self.pair()
        await send(a.writer,{'type':'position','map_id':1,'x':-1,'y':0,'direction':6,'seq':0})
        err=await self.until(a,lambda m:m['type']=='error')
        self.assertIn('invalid position',err['reason'])
        await self.until(b,lambda m:self.has(m,1,online=False))
        self.assertIsNone(self.session.players[1].pos)
        await b.move(1,1,1,6)
        await self.until(b,lambda m:self.has(m,2,position=dict(map_id=1,x=1,y=1,direction=6,seq=0)))

    async def test_malformed_and_oversized_frames(self):
        for payload in (b'{bad json}\n', b'x'*(MAX_FRAME+1)+b'\n'):
            r,w=await asyncio.open_connection('127.0.0.1',self.port)
            try:
                w.write(payload); await w.drain()
                response=await asyncio.wait_for(receive(r),2)
                self.assertEqual(response['type'],'error')
            finally:
                w.close(); await w.wait_closed()
        await self.pair()

if __name__=='__main__':
    unittest.main()
