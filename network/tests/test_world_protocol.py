import asyncio
import unittest
from client import Client
from protocol import MAX_FRAME, ProtocolError
from server import Session

class WorldProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.rules={f'ss.51.{i}.D':'bool' for i in range(1,81)}
        self.rules['v.54']='int'
        self.s=Session('test',progress_rules=self.rules)
        self.server=await asyncio.start_server(self.s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        self.port=self.server.sockets[0].getsockname()[1]
        self.clients=[]
    async def asyncTearDown(self):
        for c in self.clients:await c.close()
        self.server.close();await self.server.wait_closed();await self.s.close()
    async def connect(self,name,resume=None):
        c=Client();self.clients.append(c)
        await c.connect('127.0.0.1',self.port,name,'test',resume)
        return c
    async def test_host_authority_and_guest_rejoin(self):
        a,b=await self.connect('host'),await self.connect('guest')
        with self.assertRaisesRegex(ProtocolError,'only host'):
            await b.world_request('world_patch',expected_revision=0,entries=[['ss.51.13.D',True]])
        await a.world_request('world_patch',expected_revision=0,entries=[['ss.51.13.D',True],['v.54',42]])
        with self.assertRaisesRegex(ProtocolError,'stale'):
            await a.world_request('world_patch',expected_revision=0,entries=[['ss.51.13.D',False]])
        with self.assertRaisesRegex(ProtocolError,'not allowed'):
            await a.world_request('world_patch',expected_revision=1,entries=[['ss.51.13.D',False],['ss.3.8.D',True]])
        self.assertEqual(await b.fetch_progress(),(1,{'ss.51.13.D':True,'v.54':42}))
        token=b.token;await b.close()
        while self.s.players[2].writer is not None:await asyncio.sleep(.01)
        await a.world_request('world_patch',expected_revision=1,entries=[['ss.51.13.D',False]])
        b=await self.connect('guest',token)
        self.assertEqual(await b.fetch_progress(),(2,{'ss.51.13.D':False,'v.54':42}))
        delta=await b.world_request('world_delta',revision=1)
        self.assertEqual(delta['delta'],{'revision':2,'entries':[['ss.51.13.D',False]]})
    async def test_multi_page_and_conflict(self):
        a,b=await self.connect('host'),await self.connect('guest')
        rows=[[f'ss.51.{i}.D',i%2==0] for i in range(1,81)]
        for idx in range(0,len(rows),16):
            await a.world_request('world_patch',expected_revision=idx//16,entries=rows[idx:idx+16])
        self.assertEqual(await b.fetch_progress(),(5,dict(rows)))
        first=await b.world_request('world_page',revision=5,cursor=0)
        self.assertEqual(len(first['entries']),32)
        await a.world_request('world_patch',expected_revision=5,entries=[['v.54',2]])
        with self.assertRaisesRegex(ProtocolError,'revision changed'):
            await b.world_request('world_page',revision=5,cursor=first['next_cursor'])
        version,values=await b.fetch_progress()
        self.assertEqual((version,len(values)),(6,81))
        self.assertEqual(values['v.54'],2)
    async def test_type_validation(self):
        a,b=await self.connect('host'),await self.connect('guest')
        with self.assertRaisesRegex(ProtocolError,'boolean'):
            await a.world_request('world_patch',expected_revision=0,entries=[['ss.51.13.D',1]])
        with self.assertRaisesRegex(ProtocolError,'integer'):
            await a.world_request('world_patch',expected_revision=0,entries=[['v.54',True]])
        self.assertEqual(await b.fetch_progress(),(0,{}))
