"""Map101 narrative gate is shared; personal branches and transfer are not."""
import asyncio
import unittest
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES

class Map101StoryNetworkTest(unittest.IsolatedAsyncioTestCase):
    async def test_native_gate_authority_and_committed_pair(self):
        session=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        host,guest=Client(),Client()
        try:
            await host.connect('127.0.0.1',port,'Host')
            await guest.connect('127.0.0.1',port,'Guest')
            await host.move(101,20,12,6)
            await guest.move(101,21,13,8)
            await host.world_request('world_info');await guest.world_request('world_info')
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('world_patch',expected_revision=0,entries=[['s.501',True]])
            with self.assertRaisesRegex(ProtocolError,'boolean'):
                await host.world_request('world_patch',expected_revision=0,entries=[['s.502',1]])
            for key,val in [('v.68',4),('v.83',1),('s.598',True),('s.173',True)]:
                with self.assertRaisesRegex(ProtocolError,'not allowed'):
                    await host.world_request('world_patch',expected_revision=0,entries=[[key,val]])
            await host.world_request('world_patch',expected_revision=0,entries=[['v.11',10],['s.501',True],['s.502',False],['s.174',False]])
            self.assertEqual(await guest.fetch_progress(),(1,{'v.11':10,'s.501':True,'s.502':False,'s.174':False}))
            with self.assertRaises(ProtocolError):
                await host.world_request('event_report',map_id=101,event_id=6,x=21,y=11)
            await host.world_request('event_report',map_id=101,event_id=15,x=21,y=12)
            await guest.world_request('event_request',map_id=101,event_id=15)
            p=(await host.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('event_resolve',intent_id=p['id'],accepted=True)
            await host.world_request('event_resolve',intent_id=p['id'],accepted=True)
            await host.world_request('world_patch',expected_revision=1,entries=[['s.501',False],['s.502',True],['s.174',True]])
            rev,values=await guest.fetch_progress()
            self.assertEqual((rev,values),(2,{'v.11':10,'s.501':False,'s.502':True,'s.174':True}))
            self.assertEqual(session.progress.deltas[-1]['entries'],[['s.501',False],['s.502',True],['s.174',True]])
            await host.world_request('event_report_batch',map_id=101,targets=[])
            with self.assertRaises(ProtocolError):
                await guest.world_request('event_request',map_id=101,event_id=15)
            await guest.move(51,21,13,8)
            await guest.world_request('world_info')
            with self.assertRaises(ProtocolError):
                await guest.world_request('event_request',map_id=101,event_id=15)
        finally:
            await host.close();await guest.close()
            listener.close();await listener.wait_closed();await session.close()
