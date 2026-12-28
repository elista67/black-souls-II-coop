"""Scope regression for temporary intro dialogue, without shared-state expansion."""
import asyncio,unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session
from story_event_rules import ALL_EVENT_RULES,DIALOGUE_EVENTS
from story_progress_rules import STORY_RULES
ROOT=Path(__file__).resolve().parents[2]
class Map37IntroScope(unittest.TestCase):
    def test_exact_native_scope_and_private_flag(self):
        self.assertIn((37,75),DIALOGUE_EVENTS)
        self.assertNotIn('s.7',STORY_RULES)
        self.assertNotIn((101,6),ALL_EVENT_RULES)
        self.assertNotIn((101,10),ALL_EVENT_RULES)
        for role in ('host','guest'):
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            self.assertIn('if map==37 && id==75',text)
            self.assertIn('map37_intro_page?(e,list,trigger)',text)
            self.assertIn('[7,7,0]',text);self.assertIn('[7,7,1]',text)
class Map37IntroNetwork(unittest.IsolatedAsyncioTestCase):
    async def test_guest_request_host_report_and_no_shared_temp_flag(self):
        session=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        a,b=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await a.connect('127.0.0.1',port,'Host');await b.connect('127.0.0.1',port,'Guest')
            await a.move(37,24,16,8);await b.move(37,24,15,8)
            await a.world_request('world_info');await b.world_request('world_info')
            await a.world_request('event_report',map_id=37,event_id=75,x=24,y=14)
            await b.world_request('event_request',map_id=37,event_id=75)
            pending=(await a.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await b.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            await a.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            with self.assertRaisesRegex(ProtocolError,'not allowed'):
                await a.world_request('world_patch',expected_revision=0,entries=[['s.7',True]])
            report=dict(seq=1,map_id=37,active=True,background=0,position=2,face='',face_index=0,texts=['Synthetic intro'],choices=[])
            await a.world_request('dialogue_report',**report)
            self.assertEqual((await b.world_request('dialogue_status'))['dialogue']['texts'],report['texts'])
        finally:
            await a.close();await b.close();listener.close();await listener.wait_closed();await session.close()
