"""Map1 e6 p2 route policy: network authority and static native contract.

These tests do not execute Ruby/RGSS. The actual engine fixture is a separate
release gate and must observe native route, hidden geometry and no side effects.
"""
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
P2=[250,101,401,250,230,205,505,505,505,505,505,505,505,505,505,505,230,251,250,121,224,0]

class Stage2SourceTests(unittest.TestCase):
    def test_exact_catalog_and_no_schema_or_private_route_expansion(self):
        rows=QUEST_PAGES[(1,6)]
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[2],(1,P2,[(121,[27,27,0])]))
        self.assertTrue(set(P2).isdisjoint({125,126,127,128,201,301,355,655}))
        self.assertEqual(len(STORY_RULES),91)
        self.assertNotIn('ss.1.6.C',STORY_RULES);self.assertNotIn('s.515',STORY_RULES)
    def test_guard_contract_identical_for_both_roles(self):
        guards=[]
        for role in ('host','guest'):
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            guard=text.split('  def self.map1_e8_actor_ready?',1)[1].split('  def self.map1_e6_shared_page?',1)[0]
            guards.append(guard)
            for token in (
                '[$game_map.map_id]','npc.instance_variable_get(:@erased)', '[npc.x,npc.y]==[23,45]',
                'page.equal?(source.pages[0])','source.pages.length==3','source.id==8',
                'npc.instance_variable_get(:@through)==true','npc.instance_variable_get(:@move_route_forcing)',
                'npc.moving? || npc.jumping?', 'p.priority_type==(i==0 ? 1 : 0)',
                'g.tile_id==0','g.character_name.empty?', 'c.switch1_id==(i==1 ? 27 : 515)',
                'p.move_route.repeat && !p.move_route.skippable && !p.move_route.wait',
                'map1_e6_stage(e)==2 && quest_page?(list,1,6,trigger)',
                "list[1].parameters==['',0,1,2]", 'list[4].parameters==[1]',
                'list[17].parameters==[]','list[19].parameters==[27,27,0]',
                'args[0]==8','args[1].is_a?(RPG::MoveRoute)','route.wait && route.list.length==11',
                '([[1,[]]]*10+[[0,[]]])','embedded_ok=list[6,10].all?',
                'par[0].code==1 && par[0].parameters==[]','[255,0,0,204]','flash[1..-1]==[30,true]',
            ):
                if token=='[$game_map.map_id]':self.assertIn('$game_map.map_id==1',guard)
                else:self.assertIn(token,guard,(role,token))
            # Keep original host start/receipt pin and guest route denial.
            self.assertIn('return map1_e6_stage2_page?(e,list,trigger) if stage==2',text)
            self.assertIn('map1_e6_stage(event)==meta[5]',text)
            self.assertIn('if m==1 && id==6 && local!=:quest',text)
            self.assertNotIn('npc.moveto',guard)
        self.assertEqual(*guards)

class Stage2NetworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_host_only_flag_commit_once_and_no_offmap_story_authority(self):
        s=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        host,guest=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await host.connect('127.0.0.1',port,'Host');await guest.connect('127.0.0.1',port,'Guest')
            await host.move(1,20,55,8);await guest.move(37,20,54,8)
            await host.world_request('world_info');await guest.world_request('world_info')
            await host.world_request('world_patch',expected_revision=0,entries=[['ss.1.6.A',True],['ss.1.6.B',True],['s.27',False]])
            await host.world_request('event_report',map_id=1,event_id=6,x=20,y=53)
            with self.assertRaises(ProtocolError):await guest.world_request('event_request',map_id=1,event_id=6)
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('world_patch',expected_revision=1,entries=[['s.27',True]])
            await guest.move(1,20,54,8);await guest.world_request('world_info')
            await guest.world_request('event_request',map_id=1,event_id=6)
            pending=(await host.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await guest.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            await host.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            with self.assertRaisesRegex(ProtocolError,'stale'):
                await host.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            self.assertFalse((await guest.fetch_progress())[1]['s.27'])  # receipt alone does not run route
            await host.world_request('world_patch',expected_revision=1,entries=[['s.27',True]])
            once=await guest.fetch_progress();self.assertEqual(once,(2,{'ss.1.6.A':True,'ss.1.6.B':True,'s.27':True}))
            for key in ('ss.1.6.C','s.515'):
                with self.assertRaisesRegex(ProtocolError,'not allowed'):
                    await host.world_request('world_patch',expected_revision=2,entries=[[key,True]])
            await host.world_request('world_patch',expected_revision=2,entries=[['s.27',True]])
            self.assertEqual(await guest.fetch_progress(),once)
        finally:
            await host.close();await guest.close();listener.close();await listener.wait_closed();await s.close()
