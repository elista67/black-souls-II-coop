"""Map53 exact adapter scope + existing transport authority. Native mutations tested by engine fixture."""
import asyncio,re,unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session
from story_event_rules import ALL_EVENT_RULES,DIALOGUE_EVENTS
from story_progress_rules import STORY_RULES

ROOT=Path(__file__).resolve().parents[2]
EVENTS={46:1,47:1,48:1,49:1,52:1,53:3,54:1,56:1}

class Map53AdapterScope(unittest.TestCase):
    def test_exact_conditional_allowlist_and_no_new_private_flags(self):
        expected={(53,id):count for id,count in EVENTS.items()}
        self.assertTrue(set(expected)<=DIALOGUE_EVENTS<=ALL_EVENT_RULES)
        self.assertNotIn('s.14',STORY_RULES)
        self.assertNotIn('s.15',STORY_RULES)
        self.assertNotIn('s.130',STORY_RULES)
        # s129 belongs only to the independently reviewed bonfire e13.
        self.assertNotIn((53,13),DIALOGUE_EVENTS)
        for role in ('host','guest'):
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            match=re.search(r'CONDITIONAL_DIALOGUES=\{([^\n]+)\}',text)
            self.assertIsNotNone(match)
            parsed={(int(m),int(e)):int(n) for m,e,n in re.findall(r'\[(\d+),(\d+)\]=>(\d+)',match[1])}
            self.assertEqual(parsed,expected)
            validator=text.split('  def self.conditional_dialogue_page?',1)[1].split('  # Early m37 NPC dialogue:',1)[0]
            self.assertNotIn('[121,',validator)
            self.assertIn('list[0].parameters==[0,15,0]',validator)
            self.assertIn('c.switch1_id==14',validator)

class Map53NetworkAuthority(unittest.IsolatedAsyncioTestCase):
    async def test_host_branch_and_guest_intent_same_map_near_only(self):
        session=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        host,guest=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await host.connect('127.0.0.1',port,'Host');await guest.connect('127.0.0.1',port,'Guest')
            await host.move(53,31,37,2);await guest.move(53,31,38,8)
            await host.world_request('world_info');await guest.world_request('world_info')
            event=dict(map_id=53,event_id=46,x=31,y=37)
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('event_report',**event)
            await host.world_request('event_report',**event)
            await guest.world_request('event_request',map_id=53,event_id=46)
            pending=(await host.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            await host.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            report=dict(seq=1,map_id=53,active=True,background=0,position=2,face='',face_index=0,texts=['Synthetic host branch'],choices=[])
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('dialogue_report',**report)
            await host.world_request('dialogue_report',**report)
            snapshot=await guest.world_request('dialogue_status')
            self.assertEqual(snapshot['dialogue']['texts'],report['texts'])
            for k in ('s.14','s.15','s.130'):
                with self.assertRaisesRegex(ProtocolError,'not allowed'):
                    await host.world_request('world_patch',expected_revision=0,entries=[[k,True]])
            await guest.move(53,10,10,2);await guest.world_request('world_info')
            with self.assertRaisesRegex(ProtocolError,'too far'):
                await guest.world_request('event_request',map_id=53,event_id=46)
        finally:
            await host.close();await guest.close();listener.close();await listener.wait_closed();await session.close()
