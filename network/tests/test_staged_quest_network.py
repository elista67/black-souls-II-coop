"""Exercise the actual host-authority protocol with the staged catalog."""
import asyncio
import unittest
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES

class StagedQuestNetworkTest(unittest.IsolatedAsyncioTestCase):
    async def test_staged_flags_host_only_and_guest_intents_near(self):
        session=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        host,guest=Client(),Client()
        try:
            await host.connect('127.0.0.1',port,'Host')
            await guest.connect('127.0.0.1',port,'Guest')
            await host.move(51,25,61,6)
            await guest.move(51,29,60,2)
            await host.world_request('world_info');await guest.world_request('world_info')
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('world_patch',expected_revision=0,entries=[['s.108',True]])
            with self.assertRaisesRegex(ProtocolError,'boolean'):
                await host.world_request('world_patch',expected_revision=0,entries=[['s.108',1]])
            with self.assertRaisesRegex(ProtocolError,'not allowed'):
                await host.world_request('world_patch',expected_revision=0,entries=[['s.7',True]])
            for event,x,y,flag in [(95,29,59,'s.108'),(96,27,60,'s.109')]:
                await guest.move(51,x,y,2)
                await guest.world_request('world_info')
                await host.world_request('event_report',map_id=51,event_id=event,x=x,y=y)
                await guest.world_request('event_request',map_id=51,event_id=event)
                pending=(await host.world_request('event_status'))['pending']
                with self.assertRaisesRegex(ProtocolError,'only host'):
                    await guest.world_request('event_resolve',intent_id=pending['id'],accepted=True)
                await host.world_request('event_resolve',intent_id=pending['id'],accepted=True)
                rev,_=await host.fetch_progress()
                await host.world_request('world_patch',expected_revision=rev,entries=[[flag,True]])
            self.assertEqual(await guest.fetch_progress(),(2,{'s.108':True,'s.109':True}))
            await host.world_request('event_report',map_id=51,event_id=97,x=27,y=61)
            await guest.move(51,12,12,2)
            await guest.world_request('world_info')
            with self.assertRaisesRegex(ProtocolError,'too far'):
                await guest.world_request('event_request',map_id=51,event_id=97)
            await guest.move(1,27,61,2)
            await guest.world_request('world_info')
            with self.assertRaises(ProtocolError):
                await guest.world_request('event_request',map_id=51,event_id=97)
        finally:
            await host.close();await guest.close()
            listener.close();await listener.wait_closed();await session.close()
