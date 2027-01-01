"""Full 1.4 narrow story profile: metadata/transport only, not native proof."""
import asyncio,re,unittest
from pathlib import Path
from client import Client
from expanded_progress_rules import LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE,FULL_PATCHED_CANDIDATE_SHA
from portable_session import BUILD_TAG,REVERSE_BUILD_TAG
from archive_profile import classify_archive_hashes,profile_session_build_id
from expanded_progress_rules import FULL_ORIGINAL_SHA
from protocol import MAX_FRAME,ProtocolError
from quest_rules import QUEST_PAGES,FULL_MAP101_TRANSITION_PAGE,FULL_PURE_DIALOGUE_PAGES
from server import Session
from story_event_rules import ALL_EVENT_RULES,all_event_rules,FULL_DEFERRED_STORY
from story_progress_rules import story_rules

ROOT=Path(__file__).resolve().parents[2]
class FullStoryScope(unittest.TestCase):
    def test_profile_metadata_and_legacy_unchanged(self):
        legacy=all_event_rules(LEGACY_BUILD_PROFILE); full=all_event_rules(FULL_BUILD_PROFILE)
        self.assertEqual(legacy,ALL_EVENT_RULES)
        self.assertEqual(legacy-full,{(37,8),(51,95),(101,5),(101,9)})
        self.assertEqual(full-legacy,{(37,37)})
        self.assertEqual(FULL_DEFERRED_STORY,{(51,95),(101,5),(101,9)})
        self.assertEqual(FULL_PURE_DIALOGUE_PAGES,{(53,2):(5,29,19),(101,31):(17,24,None)})
        old=QUEST_PAGES[(101,15)][0];new=FULL_MAP101_TRANSITION_PAGE
        self.assertEqual(new[1][:17]+new[1][18:],old[1]);self.assertEqual(new[2],old[2])
        for profile in (LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE):
            rules=story_rules(profile)
            self.assertEqual(len(rules),95)
            for k in ('s.19','s.173','v.38','v.56','v.58'): self.assertNotIn(k,rules)
    def test_role_guards_match_metadata_and_precede_generic_admission(self):
        for role in ('host','guest'):
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            codes=re.search(r'FULL_TRANSITION_CODES=\[([0-9,]+)\]\.freeze',text)
            self.assertEqual([int(v) for v in codes[1].split(',')],FULL_MAP101_TRANSITION_PAGE[1])
            part=text.split('def self.event_kind(e,map,id)',1)[1].split('def self.event_ready',1)[0]
            self.assertLess(part.index('FULL_DEFERRED_STORY'),part.index('troops=RULES'))
            self.assertLess(part.index('full_pure_dialogue_page?'),part.index('DIALOGUES.include?'))
            self.assertLess(part.index('full_map101_transition_page?'),part.index('quest_page?'))
            self.assertIn('list.equal?(page.list)',text)
            self.assertIn('page.equal?(source.pages[0])',text)
            self.assertIn('list[i].parameters[1]==choice[0][branch]',text)
            self.assertIn('return false if BS2BuildProfile.full? # Full ChoiceEX/reward',text)

class FullStoryAuthority(unittest.IsolatedAsyncioTestCase):
    async def test_only_exact_profile_event_tuples_and_host_authority(self):
        profile=FULL_BUILD_PROFILE; archive=classify_archive_hashes(FULL_PATCHED_CANDIDATE_SHA,FULL_ORIGINAL_SHA)
        build=profile_session_build_id(archive,BUILD_TAG,False,REVERSE_BUILD_TAG)
        rules=story_rules(profile); events=all_event_rules(profile)
        with self.assertRaisesRegex(ValueError,'unreviewed event rules'):
            Session(build_profile=profile,build_id=build,progress_rules=rules,event_rules=events|{(101,9)})
        session=Session(build_profile=profile,build_id=build,progress_rules=rules,event_rules=events)
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        host,guest=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await host.connect('127.0.0.1',port,'Host',build_id=build)
            await guest.connect('127.0.0.1',port,'Guest',build_id=build)
            for m,e,x,y in [(51,95,29,59),(101,5,13,24),(101,9,23,26)]:
                await host.move(m,x,y,2);await guest.move(m,x,y+1,8)
                await host.world_request('world_info');await guest.world_request('world_info')
                with self.assertRaises(ProtocolError): await host.world_request('event_report',map_id=m,event_id=e,x=x,y=y)
                with self.assertRaises(ProtocolError): await guest.world_request('event_request',map_id=m,event_id=e)
            for m,e,x,y in [(53,2,5,29),(101,31,17,24),(101,15,21,12)]:
                await host.move(m,x,y,2);await guest.move(m,x,y+1,8)
                await host.world_request('world_info');await guest.world_request('world_info')
                with self.assertRaises(ProtocolError): await guest.world_request('event_report',map_id=m,event_id=e,x=x,y=y)
                await host.world_request('event_report',map_id=m,event_id=e,x=x,y=y)
                await guest.world_request('event_request',map_id=m,event_id=e)
                pending=(await host.world_request('event_status'))['pending']
                with self.assertRaises(ProtocolError): await guest.world_request('event_resolve',intent_id=pending['id'],accepted=True)
                await host.world_request('event_resolve',intent_id=pending['id'],accepted=True)
                await host.world_request('event_report_batch',map_id=m,targets=[])
                with self.assertRaises(ProtocolError): await guest.world_request('event_request',map_id=m,event_id=e)
        finally:
            await host.close();await guest.close();listener.close();await listener.wait_closed();await session.close()
