"""Map1/e6: only proven shared text pages, no private route authority."""
import asyncio
import unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME, ProtocolError
from server import Session
from quest_rules import QUEST_PAGES
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES
ROOT=Path(__file__).resolve().parents[2]

class Map1Scope(unittest.TestCase):
    def test_only_exact_four_shared_pages(self):
        self.assertEqual(QUEST_PAGES[(1,6)], [
            (1,[250,101,401,123,0],[(123,['A',0])]),
            (1,[250,101,401,123,0],[(123,['B',0])]),
            (1,[250,101,401,250,230,205,505,505,505,505,505,505,505,505,505,505,230,251,250,121,224,0],[(121,[27,27,0])]),
            (1,[250,101,401,0],[]),
        ])
        self.assertIn((1,6),ALL_EVENT_RULES)
        self.assertEqual(len(STORY_RULES),91)
        self.assertEqual(STORY_RULES['s.27'],'bool')
        for key in ('ss.1.6.C','s.515'):
            self.assertNotIn(key,STORY_RULES)

    def test_native_candidate_contract_and_both_roles_identical(self):
        source=[(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8') for role in ('host','guest')]
        for text in source:
            self.assertIn('QUEST_PAGES[[1,6]] << [1,[250,101,401,0],[]]', text)
            guard=text.split('  def self.map1_e6_stage(e)',1)[1].split('  def self.map37_intro_page?',1)[0]
            self.assertIn('page.equal?(source.pages[stage])',guard)
            self.assertIn('list.equal?(page.list)',guard)
            self.assertIn('[0,1,3].include?(stage)',guard)
            self.assertIn('return map1_e6_stage2_page?(e,list,trigger) if stage==2',guard)
            self.assertIn('list.map{|cmd|[cmd.code,cmd.indent]}',guard)
            self.assertLess(guard.index("$game_self_switches[[1,6,'C']]"),guard.index('$data_items[47])'))
            self.assertLess(guard.index('$data_items[47])'),guard.index('$data_items[68])'))
            self.assertLess(guard.index('$data_items[68])'),guard.index('$game_switches[27]'))
            request=text.split('  def self.request(event_id=nil)',1)[1].split('  def self.guest_intercepts?',1)[0]
            self.assertIn('return unless event_kind($game_map.events[6],1,6)==:quest',request)
            self.assertLess(request.index('event_kind($game_map.events[6]'),request.index("submit('request'"))
            intercept=text.split('  def self.guest_intercepts?',1)[1].split('  def self.check_receipt',1)[0]
            self.assertIn('if m==1 && id==6 && local!=:quest',intercept)
            self.assertLess(intercept.index('local!=:quest'),intercept.index('request(id)'))
            self.assertIn('map1_e6_stage(event)==meta[5]',text)
            self.assertIn('map1_e6_shared_page?(e,list,trigger) ? :quest : nil',text)
        self.assertEqual(*(text.split('  def self.map1_e6_stage(e)',1)[1].split('  def self.map37_intro_page?',1)[0] for text in source))

class Map1Network(unittest.IsolatedAsyncioTestCase):
    async def test_host_authority_and_no_progress_change_for_text(self):
        session=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        host,guest=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await host.connect('127.0.0.1',port,'Host')
            await guest.connect('127.0.0.1',port,'Guest')
            await host.move(1,20,54,8);await guest.move(1,20,54,8)
            await host.world_request('world_info');await guest.world_request('world_info')
            await host.world_request('world_patch',expected_revision=0,entries=[['s.27',True]])
            before=await guest.fetch_progress()
            self.assertEqual(before,(1,{'s.27':True}))
            for key in ('ss.1.6.C','s.515'):
                with self.assertRaisesRegex(ProtocolError,'not allowed'):
                    await host.world_request('world_patch',expected_revision=1,entries=[[key,True]])
            await host.world_request('event_report',map_id=1,event_id=6,x=20,y=53)
            await guest.world_request('event_request',map_id=1,event_id=6)
            pending=(await host.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            await host.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            report=dict(seq=1,map_id=1,active=True,background=0,position=2,face='',face_index=0,texts=['Synthetic reminder'],choices=[])
            await host.world_request('dialogue_report',**report)
            self.assertEqual((await guest.world_request('dialogue_status'))['dialogue']['texts'],report['texts'])
            self.assertEqual(await guest.fetch_progress(),before)
            await host.world_request('event_report_batch',map_id=1,targets=[])
            with self.assertRaises(ProtocolError):
                await guest.world_request('event_request',map_id=1,event_id=6)
        finally:
            await host.close();await guest.close();listener.close();await listener.wait_closed();await session.close()
