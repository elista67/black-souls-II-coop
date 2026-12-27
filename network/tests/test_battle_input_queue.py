import asyncio
import unittest
from battle_input_queue import BattleInputQueue,encode_input
from battle_observation import BattleObservation
from client import Client
from gameplay import CommandError
from protocol import MAX_FRAME,send
from server import Session

class InputUnitTests(unittest.TestCase):
    def setUp(self):
        self.ob=BattleObservation()
        self.ob.apply({'seq':1,'event':'start','troop':1})
        self.q=BattleInputQueue()
        self.open={'input_id':1,'actor':7,'options':[['skill',1,[0,1]],['skill',2,[-1]]]}
        self.choice={'input_id':1,'kind':'skill','item':1,'target':1}
        self.online={1,2}
    def test_choice_authority_exactly_once_and_finish(self):
        with self.assertRaises(CommandError):self.q.open(2,self.open,self.ob,self.online)
        self.q.open(1,self.open,self.ob,self.online)
        with self.assertRaises(CommandError):self.q.choose(1,self.choice,self.ob,self.online)
        with self.assertRaises(CommandError):self.q.choose(2,dict(self.choice,target=3),self.ob,self.online)
        self.q.choose(2,self.choice,self.ob,self.online)
        with self.assertRaises(CommandError):self.q.choose(2,self.choice,self.ob,self.online)
        self.q.finish(1,{'input_id':1,'accepted':True},self.ob,self.online)
        self.assertIsNone(self.q.pending)
        with self.assertRaises(CommandError):self.q.open(1,self.open,self.ob,self.online)
    def test_offline_pause_and_untrusted_fields(self):
        with self.assertRaises(CommandError):self.q.open(1,self.open,self.ob,{1})
        with self.assertRaises(CommandError):self.q.open(1,dict(self.open,actor=True),self.ob,self.online)
        with self.assertRaises(CommandError):self.q.open(1,dict(self.open,options=[['skill',1,[True]]]),self.ob,self.online)
        self.q.open(1,self.open,self.ob,self.online)
        self.assertTrue(self.q.snapshot({1})['paused'])
        with self.assertRaises(CommandError):self.q.choose(2,self.choice,self.ob,{2})
        self.assertIsNone(self.q.pending['choice'])
        self.q.finish(1,{'input_id':1,'accepted':False},self.ob,{1})
        self.assertIsNone(self.q.pending)
    def test_tsv_snapshot_and_offline(self):
        self.q.open(1,self.open,self.ob,self.online)
        self.q.choose(2,self.choice,self.ob,self.online)
        snap={'battle_input':self.q.snapshot(self.online)}
        out=encode_input(snap,'online',1)
        self.assertIn('BS2INPUT1\tonline\t1\t1\t7\tselected\t0',out)
        self.assertIn('S\tskill\t1\t1',out)
        self.assertNotIn('S\t',encode_input(snap,'offline',1))

class InputNetworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_tcp_guest_choice_and_battle_end_cancel(self):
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
        async def snapshot(client,condition):return await message(client,lambda m:m['type']=='snapshot' and condition(m))
        try:
            await a.connect('127.0.0.1',port,'Host')
            await b.connect('127.0.0.1',port,'Guest')
            await send(a.writer,{'type':'battle_observe','seq':1,'event':'start','troop':1})
            await snapshot(b,lambda m:m['battle_observation']['state']=='active')
            opening={'type':'battle_input_open','input_id':1,'actor':7,'options':[['skill',1,[0,1]]]}
            await send(a.writer,opening)
            await snapshot(b,lambda m:m.get('battle_input') is not None)
            await send(b.writer,{'type':'battle_input_choose','input_id':1,'kind':'skill','item':1,'target':1})
            m=await snapshot(a,lambda m:(m.get('battle_input') or {}).get('choice') is not None)
            self.assertEqual(m['battle_input']['choice'],['skill',1,1])
            await send(a.writer,{'type':'battle_input_finish','input_id':1,'accepted':True})
            await snapshot(b,lambda m:m.get('battle_input') is None)
            opening['input_id']=2
            await send(a.writer,opening)
            await snapshot(b,lambda m:(m.get('battle_input') or {}).get('id')==2)
            await send(a.writer,{'type':'battle_observe','seq':2,'event':'end','result':0})
            m=await snapshot(b,lambda m:m['battle_observation']['state']=='ended')
            self.assertIsNone(m['battle_input'])
        finally:
            await a.close();await b.close()
            server.close();await server.wait_closed();await s.close()

if __name__=='__main__':unittest.main()
