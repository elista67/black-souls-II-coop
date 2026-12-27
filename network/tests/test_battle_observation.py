import asyncio
import unittest
from battle_observation import BattleObservation,encode_observation,MAX_HISTORY
from client import Client
from gameplay import CommandError
from protocol import MAX_FRAME,send
from server import Session

class ObservationTests(unittest.TestCase):
    def test_order_and_bounded_history(self):
        o=BattleObservation()
        with self.assertRaises(CommandError):o.apply({'seq':1,'event':'action','side':'actor','subject':1,'item':1})
        o.apply({'seq':1,'event':'start','troop':1})
        for i in range(2,15):o.apply({'seq':i,'event':'action','side':'actor','subject':1,'item':1})
        self.assertEqual(len(o.actions),MAX_HISTORY)
        with self.assertRaises(CommandError):o.apply({'seq':14,'event':'end','result':0})
        o.apply({'seq':15,'event':'end','result':0})
        snap=o.snapshot({1,2})
        self.assertEqual(snap['state'],'ended')
        self.assertEqual(snap['result'],0)
        self.assertEqual(snap['actions'][-1]['seq'],14)
    def test_schema_rejects_malformed(self):
        o=BattleObservation()
        for bad in (True,0,'1',2):
            with self.assertRaises(CommandError):o.apply({'seq':bad,'event':'start','troop':1})
        with self.assertRaises(CommandError):o.apply({'seq':1,'event':'start','troop':0})
        o.apply({'seq':1,'event':'start','troop':1})
        self.assertTrue(o.snapshot({2})['paused'])
        with self.assertRaises(CommandError):o.apply({'seq':2,'event':'action','side':'other','subject':1,'item':1})
        self.assertIn('BS2OBS1\tonline\t2\t1\tactive\t1\t-1\t1',encode_observation({'battle_observation':o.snapshot({2})},'online',2))
        self.assertEqual(encode_observation({'battle_observation':o.snapshot({2})},'offline',2),'BS2OBS1\toffline\t2\t0\tidle\t0\t-1\t0\n')

class ObservationNetworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_host_authority_and_guest_snapshot(self):
        s=Session()
        server=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        a,b=Client(),Client()
        async def message(client,wanted):
            async def poll():
                while True:
                    m=await client.next_message()
                    if wanted(m):return m
            return await asyncio.wait_for(poll(),3)
        try:
            await a.connect('127.0.0.1',port,'Host')
            await b.connect('127.0.0.1',port,'Guest')
            start={'type':'battle_observe','seq':1,'event':'start','troop':1,'request_id':'s1'}
            await send(b.writer,start)
            await message(b,lambda m:m['type']=='command_error' and m.get('request_id')=='s1')
            self.assertEqual(s.observed_battle.seq,0)
            await send(a.writer,start)
            await message(b,lambda m:m['type']=='snapshot' and m['battle_observation']['state']=='active')
            await send(a.writer,{'type':'battle_observe','seq':2,'event':'action','side':'actor','subject':0,'item':1})
            await message(b,lambda m:m['type']=='snapshot' and m['battle_observation']['seq']==2)
            await send(a.writer,{'type':'battle_observe','seq':3,'event':'end','result':0})
            m=await message(b,lambda m:m['type']=='snapshot' and m['battle_observation']['state']=='ended')
            self.assertEqual(m['battle_observation']['result'],0)
            self.assertEqual(m['world']['completed'],[])
            self.assertIsNone(m['battle'])
        finally:
            await a.close();await b.close()
            server.close();await server.wait_closed();await s.close()

if __name__=='__main__':unittest.main()
