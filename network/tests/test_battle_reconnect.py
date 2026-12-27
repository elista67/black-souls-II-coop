import asyncio
import unittest
from client import Client
from protocol import MAX_FRAME,send
from server import Session

class BattleReconnectTest(unittest.IsolatedAsyncioTestCase):
    async def test_guest_reconnect_keeps_exact_pending_choice(self):
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        host,guest,resumed=Client(),Client(),Client()
        async def watch(client,predicate):
            async def poll():
                while True:
                    m=await client.next_message()
                    if m['type']=='snapshot' and predicate(m):return m
            return await asyncio.wait_for(poll(),3)
        try:
            await host.connect('127.0.0.1',port,'Host')
            await guest.connect('127.0.0.1',port,'Guest')
            token=guest.token
            await send(host.writer,{'type':'battle_observe','seq':1,'event':'start','troop':1})
            await watch(guest,lambda m:m['battle_observation']['state']=='active')
            await send(host.writer,{'type':'battle_input_open','input_id':1,'actor':7,'options':[['skill',1,[0,1]]]})
            await watch(guest,lambda m:m['battle_input'] is not None)
            await guest.close()
            m=await watch(host,lambda m:bool(m.get('battle_input') and m['battle_input']['paused']))
            self.assertIsNone(m['battle_input']['choice'])
            await resumed.connect('127.0.0.1',port,'Guest',resume=token)
            m=await watch(resumed,lambda m:bool(m.get('battle_input') and not m['battle_input']['paused']))
            self.assertEqual(m['battle_input']['id'],1)
            await send(resumed.writer,{'type':'battle_input_choose','input_id':1,'kind':'skill','item':1,'target':1})
            m=await watch(host,lambda m:bool((m.get('battle_input') or {}).get('choice')))
            self.assertEqual(m['battle_input']['choice'],['skill',1,1])
            await send(host.writer,{'type':'battle_input_finish','input_id':1,'accepted':True})
            await watch(resumed,lambda m:m['battle_input'] is None)
        finally:
            await host.close();await guest.close();await resumed.close()
            server.close();await server.wait_closed();await session.close()
