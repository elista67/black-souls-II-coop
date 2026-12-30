"""Exact Map29/e15 shared activation plus local native rest boundary.
Static Ruby contracts are not native execution; the fixture is a release gate.
"""
import asyncio,tempfile,unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session
from story_progress_rules import STORY_RULES,PRE_BONFIRE_STORY_RULES,PRE_CHOICE_REWARD_STORY_RULES,BONFIRE_RULES
from story_event_rules import ALL_EVENT_RULES,BONFIRE_EVENTS
from checkpoint_repo import CheckpointRepository,CheckpointError
from world_progress_store import ProgressStore
ROOT=Path(__file__).resolve().parents[2]
FLAG='ss.29.15.A'

class BonfireScope(unittest.TestCase):
    def test_exact_new_rule_and_no_personal_flags(self):
        self.assertEqual(BONFIRE_RULES,{FLAG:'bool'})
        self.assertEqual(set(STORY_RULES)-set(PRE_BONFIRE_STORY_RULES),{FLAG})
        self.assertEqual(len(STORY_RULES),91)
        self.assertEqual(BONFIRE_EVENTS,{(29,15)})
        self.assertIn((29,15),ALL_EVENT_RULES)
        self.assertTrue({'v.29','v.30','v.31','s.7','s.22','s.127','s.128','s.129','s.141','ss.37.18.A','ss.53.13.A','ss.101.2.A'}.isdisjoint(STORY_RULES))
    def test_exact_native_scope_and_local_rest_exclusion(self):
        guards=[]
        for role in ('host','guest'):
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            guard=text.split('  BONFIRE_EVENT=',1)[1].split('  STAGED_NPC_FADE=',1)[0]
            guards.append(guard)
            for x in ('[29,15]','[123,224,250,101,401,401,0]','source.pages.length==2','[14,8]',
                      'bonfire_native_page(e,0)','list.equal?(source.pages[0].list)',"!$game_self_switches[[29,15,'A']]",
                      "[117,0,[1]]","['A',0]",'[30,false]','b[0].volume==80','[0,1,1]',
                      'interpreter.instance_variable_get(:@event_id)==15','interpreter.instance_variable_get(:@list).equal?(source.pages[1].list)',
                      'return false if bonfire_native_page(e,1)','request(e.id) if exact && guest_enabled?'):
                self.assertIn(x,guard)
            self.assertIn('return false if [m,id]==BONFIRE_EVENT',text)
            self.assertIn('return unless event_kind($game_map.events[15],29,15)==:quest',text)
            self.assertIn('return if BS2CoopEventInteraction.bonfire_guard_start?(self)',text)
            self.assertNotIn('gain_item',guard)
            self.assertNotIn('command_117',guard)
            dialogue=(ROOT/role/'Mods/bs2_coop_dialogue/main.rb').read_text(encoding='utf-8')
            self.assertIn('active=!private_rest && defined?(BS2Progress) && !BS2Progress.personal_intro_map? && $game_message.busy?',dialogue)
            self.assertIn('BS2Progress.class_ready? && source',guard)
            shared=(ROOT/role/'Mods/bs2_coop_shared_event/main.rb').read_text(encoding='utf-8')
            self.assertIn("'ss.29.15.A'=>[29,15,'A']",shared)
            self.assertIn('parts[0,2]==[29,15]',shared)
        self.assertEqual(*guards)
    def test_exact_old_90_and_89_checkpoint_schema_preserved(self):
        for rules in [PRE_CHOICE_REWARD_STORY_RULES,PRE_BONFIRE_STORY_RULES,STORY_RULES]:
            with tempfile.TemporaryDirectory() as tmp:
                gen='coop-20261230000000-98765432';repo=CheckpointRepository(Path(tmp),rules)
                repo.path(gen,'.rvdata2').write_bytes(b'engine')
                rows=''.join(f'{("V" if rules[k]=="int" else "F")}\t{k}\t{1 if k==FLAG else 0}\n' for k in sorted(rules))
                repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t29\t14\t9\t201\t2\n'+rows)
                repo.commit(gen)
                store=ProgressStore(STORY_RULES)
                CheckpointRepository(Path(tmp),STORY_RULES).seed(store,gen)
                self.assertEqual(set(store.values),set(rules))
                self.assertEqual(store.values.get(FLAG),True if FLAG in rules else None)
        with tempfile.TemporaryDirectory() as tmp:
            rules=dict(PRE_BONFIRE_STORY_RULES);del rules['ss.51.95.A'];rules[FLAG]='bool'
            gen='coop-20261230000000-98765432';repo=CheckpointRepository(Path(tmp),rules)
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            rows=''.join(f'{("V" if rules[k]=="int" else "F")}\t{k}\t0\n' for k in sorted(rules))
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t29\t14\t9\t201\t2\n'+rows)
            repo.commit(gen)
            with self.assertRaises(CheckpointError):CheckpointRepository(Path(tmp),STORY_RULES).load(gen)

class BonfireAuthority(unittest.IsolatedAsyncioTestCase):
    async def test_only_host_activation_and_no_bag_or_private_switch_mutation(self):
        s=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        h,g=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await h.connect('127.0.0.1',port,'Host');await g.connect('127.0.0.1',port,'Guest')
            await h.move(29,14,9,8);await g.move(29,14,9,8)
            await h.world_request('world_info');await g.world_request('world_info')
            await h.world_request('world_patch',expected_revision=0,entries=[[FLAG,False]])
            old_bag={'gold':17,'entries':[['item',1,3],['item',2,2]]}
            await g.world_request('guest_bag_offer',bag=old_bag)
            old=await g.world_request('guest_bag_status')
            await h.world_request('event_report',map_id=29,event_id=15,x=14,y=8)
            await g.world_request('event_request',map_id=29,event_id=15)
            pending=(await h.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('world_patch',expected_revision=1,entries=[[FLAG,True]])
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            await h.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            self.assertEqual(await g.fetch_progress(),(1,{FLAG:False}))
            await h.world_request('world_patch',expected_revision=1,entries=[[FLAG,True]])
            once=await g.fetch_progress()
            self.assertEqual(once,(2,{FLAG:True}))
            await h.world_request('world_patch',expected_revision=2,entries=[[FLAG,True]])
            self.assertEqual(await g.fetch_progress(),once)
            for key in ('v.29','v.30','v.31','s.22','s.127'):
                with self.assertRaisesRegex(ProtocolError,'not allowed'):
                    await h.world_request('world_patch',expected_revision=2,entries=[[key,True]])
            self.assertEqual(await g.fetch_progress(),once)
            current=await g.world_request('guest_bag_status')
            self.assertEqual((current['bag'],current['revision']),(old['bag'],old['revision']))
        finally:
            await h.close();await g.close();listener.close();await listener.wait_closed();await s.close()
