"""Map51/e95 choice reward: exact metadata, authority, and schema contract.
Native engine proof remains mandatory; static tests do not execute Ruby.
"""
import asyncio
import tempfile
import unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME, ProtocolError
from server import Session
from quest_rules import QUEST_PAGES, STAGED_QUEST_PAGES, MAP51_CHOICE_REWARD_PAGE, MAP51_CHOICE_REMINDER_PAGE
from story_progress_rules import STORY_RULES, PRE_CHOICE_REWARD_STORY_RULES, CHOICE_REWARD_RULES, PRE_BONFIRE_STORY_RULES
from story_event_rules import ALL_EVENT_RULES
from checkpoint_repo import CheckpointRepository, CheckpointError
from world_progress_store import ProgressStore

ROOT=Path(__file__).resolve().parents[2]
FLAG='ss.51.95.A'
class ChoiceRewardContract(unittest.TestCase):
    def test_exact_native_two_menu_catalog_and_small_schema_delta(self):
        self.assertEqual(len(STAGED_QUEST_PAGES[(51,95)]),1)
        self.assertEqual(QUEST_PAGES[(51,95)][1:],[MAP51_CHOICE_REWARD_PAGE,MAP51_CHOICE_REMINDER_PAGE])
        self.assertEqual(CHOICE_REWARD_RULES,{FLAG:'bool'})
        self.assertEqual(set(PRE_BONFIRE_STORY_RULES)-set(PRE_CHOICE_REWARD_STORY_RULES),{FLAG})
        self.assertEqual(MAP51_CHOICE_REWARD_PAGE[2],[(121,[7,7,0]),(123,['A',0]),(121,[7,7,1])])
        self.assertNotIn(123,MAP51_CHOICE_REMINDER_PAGE[1])
        for page in [MAP51_CHOICE_REWARD_PAGE,MAP51_CHOICE_REMINDER_PAGE]:
            self.assertTrue(set(page[1]).isdisjoint({125,127,201,301,355,655}))
        self.assertTrue({'s.7','s.515','ss.1.6.C'}.isdisjoint(STORY_RULES))
    def test_exact_previous_schema_and_current_resume(self):
        for rules in [PRE_CHOICE_REWARD_STORY_RULES,STORY_RULES]:
            with tempfile.TemporaryDirectory() as d:
                gen='coop-20261228022500-12345678';repo=CheckpointRepository(Path(d),rules)
                repo.path(gen,'.rvdata2').write_bytes(b'engine')
                rows=''.join(f'{("V" if rules[k]=="int" else "F")}\t{k}\t{1 if k==FLAG else 0}\n' for k in sorted(rules))
                repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t29\t60\t201\t2\n'+rows)
                repo.commit(gen)
                store=ProgressStore(STORY_RULES)
                CheckpointRepository(Path(d),STORY_RULES).seed(store,gen)
                self.assertEqual(set(store.values),set(rules))
                self.assertEqual(store.values.get(FLAG),True if FLAG in rules else None)
    def test_partial_legacy_plus_new_key_rejected(self):
        rules=dict(PRE_CHOICE_REWARD_STORY_RULES)
        del rules['s.506'];rules[FLAG]='bool'
        with tempfile.TemporaryDirectory() as d:
            gen='coop-20261228022500-12345678';repo=CheckpointRepository(Path(d),rules)
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            rows=''.join(f'{("V" if rules[k]=="int" else "F")}\t{k}\t0\n' for k in sorted(rules))
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t29\t60\t201\t2\n'+rows)
            repo.commit(gen)
            with self.assertRaises(CheckpointError):CheckpointRepository(Path(d),STORY_RULES).seed(ProgressStore(STORY_RULES),gen)
    def test_native_choiceex_single_selection_and_branch_capture(self):
        # Original ChoiceEX recursively concatenates adjacent 102 blocks with
        # result offsets 0..3,5..6; the original command402 then *deletes*
        # the matching branch before executing the item. Guard must capture
        # the matching native branch before that original deletion.
        for role in ['host','guest']:
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            self.assertIn('MAP51_REWARD_BRANCHES={9=>[10,0],12=>[13,1],15=>[16,2],18=>[19,3],23=>[24,0],26=>[27,1]}',text)
            self.assertIn('def self.map51_reward_match_branch(context,index,args,branch)',text)
            self.assertIn('context[:selected]==index',text)
            self.assertIn("context[:choice].nil?",text)
            self.assertIn('def command_402(*args,&block)',text)
            hook=text.split('def command_402(*args,&block)',1)[1].split('if method_defined?(:command_123)',1)[0]
            self.assertLess(hook.index('map51_reward_match_branch'),hook.index('bs2_map51_orig_402'))
            self.assertNotIn('context[:choices].length==2',text)
    def test_role_guards_identical_and_ordered(self):
        guards=[]
        for role in ['host','guest']:
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            guard=text.split('  MAP51_REWARD_EVENT=[51,95]',1)[1].split('  def self.staged_quest_page?',1)[0]
            guards.append(guard)
            for token in ['[29,59]','source.pages.length==8','page.equal?(source.pages[stage])',
                          'progress[:values][\'ss.51.95.A\']==false','peer_near?(51,e)',
                          'state[:bag]==old_guest','context[:selected]==index','row[1]==branch',
                          'index==30','MAP51_REWARD_CHOICES[context[:selected]]==context[:choice]','plan[:revision]==context[:revision]',
                          'plan[:host]==context[:host]','plan[:guest]==context[:guest]',
                          'inventory.canonical(inventory.export)==expected_guest',
                          "inventory.apply_party(old_host);inventory.import_checkpoint(old_guest)",
                          "$game_self_switches[[51,95,'A']]=false"]:
                self.assertIn(token,guard,(role,token))
            self.assertLess(guard.index('inventory.canonical(inventory.export)==expected_guest'),
                            guard.index("$game_self_switches[[51,95,'A']]=true"))
            self.assertIn("return 2 if ENV['BS2_COOP_AUTO_JOIN']=='1'",guard)
            self.assertIn("directory=ENV['BS2_COOP_CHECKPOINT_DIR']",guard)
            self.assertIn('return 1 if directory && !directory.empty?',guard)
            self.assertIn('progress && progress[:role]==2 && status && status[:role]==2',guard)
            self.assertIn("!BS2Progress.instance_variable_get(:@disabled) && !BS2Progress.instance_variable_get(:@pending)",guard)
            self.assertIn('actual_reward_list || BS2CoopEventInteraction.map51_reward_native_p3?(event)',text)
            self.assertIn('return nil if kind==:choice_reward && !map51_reward_plan(e)',text)
            self.assertIn('return if BS2CoopEventInteraction.map51_reward_guard_start?(self)',text)
            self.assertIn('BS2CoopEventInteraction.map51_reward_record(@bs2_map51_choice,@index,code,@params)',text)
            self.assertIn('BS2CoopEventInteraction.map51_reward_commit(@bs2_map51_choice,@index,@params)',text)
            self.assertIn('if m==1 && id==6 && local!=:quest',text)
        self.assertEqual(*guards)

class ChoiceRewardAuthority(unittest.IsolatedAsyncioTestCase):
    async def test_host_authority_and_independent_bags(self):
        s=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        h,g=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await h.connect('127.0.0.1',port,'Host');await g.connect('127.0.0.1',port,'Guest')
            await h.move(51,29,60,8);await g.move(51,29,60,8)
            await h.world_request('world_info');await g.world_request('world_info')
            await h.world_request('world_patch',expected_revision=0,entries=[['s.109',True],[FLAG,False]])
            old_bag={'gold':17,'entries':[['item',18,1]]}
            new_bag={'gold':17,'entries':[['item',18,1],['armor',79,1]]}
            await g.world_request('guest_bag_offer',bag=old_bag)
            await h.world_request('event_report',map_id=51,event_id=95,x=29,y=59)
            await g.world_request('event_request',map_id=51,event_id=95)
            pending=(await h.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('world_patch',expected_revision=1,entries=[[FLAG,True]])
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('guest_bag_update',expected_revision=1,bag=new_bag)
            await h.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            self.assertFalse((await g.fetch_progress())[1][FLAG])
            before=await g.world_request('guest_bag_status')
            self.assertEqual(before['bag'],old_bag)
            # Server's two existing authoritative updates retain monotonic revisions;
            # exact native local transaction and mirror must be proven separately.
            await h.world_request('guest_bag_update',expected_revision=1,bag=new_bag)
            await h.world_request('world_patch',expected_revision=1,entries=[[FLAG,True]])
            once=await g.fetch_progress()
            self.assertEqual(once,(2,{'s.109':True,FLAG:True}))
            self.assertEqual((await g.world_request('guest_bag_status'))['revision'],2)
            with self.assertRaisesRegex(ProtocolError,'stale'):
                await h.world_request('guest_bag_update',expected_revision=1,bag=new_bag)
            await h.world_request('world_patch',expected_revision=2,entries=[[FLAG,True]])
            self.assertEqual(await g.fetch_progress(),once)
            await g.move(37,29,60,8);await g.world_request('world_info')
            with self.assertRaises(ProtocolError): await g.world_request('event_request',map_id=51,event_id=95)
        finally:
            await h.close();await g.close();listener.close();await listener.wait_closed();await s.close()
