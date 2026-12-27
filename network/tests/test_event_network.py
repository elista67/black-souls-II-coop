import asyncio
import unittest
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session

class EventNetworkTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_guest_intent_host_validation(self):
        session=Session(event_rules={(51,13)})
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        a,b=Client(),Client()
        try:
            await a.connect('127.0.0.1',port,'Host')
            await b.connect('127.0.0.1',port,'Guest')
            await a.move(51,25,61,6)
            await b.move(51,18,45,2)
            # Round trip on each stream ensures positions are processed.
            await a.world_request('world_info');await b.world_request('world_info')
            event=dict(map_id=51,event_id=13,x=18,y=46)
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await b.world_request('event_report',**event)
            await a.world_request('event_report',**event)
            status=await b.world_request('event_status')
            self.assertEqual(status['target'],event)
            await b.world_request('event_request',map_id=51,event_id=13)
            status=await a.world_request('event_status')
            self.assertEqual(status['pending'],dict(id=1,map_id=51,event_id=13))
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await b.world_request('event_resolve',intent_id=1,accepted=True)
            await a.world_request('event_resolve',intent_id=1,accepted=True)
            self.assertIsNone((await b.world_request('event_status'))['pending'])
            await b.move(51,50,45,2)
            with self.assertRaisesRegex(ProtocolError,'too far'):
                await b.world_request('event_request',map_id=51,event_id=13)
        finally:
            await a.close();await b.close()
            listener.close();await listener.wait_closed();await session.close()
