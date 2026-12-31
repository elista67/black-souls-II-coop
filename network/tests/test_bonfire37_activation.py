"""Exact Map37/e18 shared two-flag activation; native proof separate."""
import asyncio,tempfile,unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session
from story_progress_rules import STORY_RULES,PRE_BONFIRE37_STORY_RULES,PRE_BONFIRE_STORY_RULES,BONFIRE37_RULES,PRE_BONFIRE53_STORY_RULES
from story_event_rules import ALL_EVENT_RULES,BONFIRE_EVENTS
from checkpoint_repo import CheckpointRepository,CheckpointError
from world_progress_store import ProgressStore
ROOT=Path(__file__).resolve().parents[2]
A='ss.37.18.A';S='s.141'

class Bonfire37Scope(unittest.TestCase):
    def test_exact_delta_and_no_global_range_or_other_bonfire(self):
        self.assertEqual(BONFIRE37_RULES,{A:'bool',S:'bool'})
        self.assertEqual(set(PRE_BONFIRE53_STORY_RULES)-set(PRE_BONFIRE37_STORY_RULES),{A,S})
        self.assertEqual(len(STORY_RULES),95)
        self.assertEqual(BONFIRE_EVENTS,{(29,15),(37,18),(53,13)})
        self.assertIn((37,18),ALL_EVENT_RULES)
        self.assertTrue({'v.29','v.30','v.31','s.127','s.128','s.130','s.142','ss.53.14.A','ss.101.2.A'}.isdisjoint(STORY_RULES))
    def test_exact_role_guards_private_rest_and_adjacent_patch_keys(self):
        guards=[]
        for role in ('host','guest'):
            text=(ROOT/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            guard=text.split('  BONFIRE37_EVENT=',1)[1].split('  BONFIRE_EVENT=',1)[0]
            guards.append(guard)
            for x in ('[37,18]','[123,250,224,101,401,401,121,0]','source.pages.length==2','[23,16]',
                      'bonfire37_native_page(e,0)','list.equal?(source.pages[0].list)',"!$game_self_switches[[37,18,'A']]",
                      "[117,0,[1]]","['A',0]",'[30,false]','b[0].volume==80','[0,1,1]',
                      'list[6].parameters==[141,141,0]','list[7].parameters==[]',
                      'interpreter.instance_variable_get(:@event_id)==18','interpreter.instance_variable_get(:@list).equal?(source.pages[1].list)',
                      'return false if bonfire37_native_page(e,1)','request(e.id) if exact && guest_enabled?'):
                self.assertIn(x,guard)
            self.assertIn('return bonfire37_private_rest? if $game_map && $game_map.map_id==37',text)
            self.assertIn('return false if [m,id]==BONFIRE37_EVENT',text)
            self.assertIn('return unless event_kind($game_map.events[18],37,18)==:quest',text)
            self.assertNotIn('gain_item',guard)
            self.assertNotIn('command_117',guard)
            shared=(ROOT/role/'Mods/bs2_coop_shared_event/main.rb').read_text(encoding='utf-8')
            self.assertIn("RULES={'ss.37.18.A'=>[37,18,'A'],'s.141'=>[:switch,141]",shared)
            self.assertIn('parts[0,2]==[37,18]',shared)
            self.assertIn('return if @disabled || !safe_map?',shared)
        self.assertEqual(*guards)
    def test_exact_prior_91_and_90_checkpoint_and_reject_partial_pair(self):
        for rules in [PRE_BONFIRE_STORY_RULES,PRE_BONFIRE37_STORY_RULES,PRE_BONFIRE53_STORY_RULES,STORY_RULES]:
            with tempfile.TemporaryDirectory() as tmp:
                gen='coop-20261230000000-98765432';repo=CheckpointRepository(Path(tmp),rules)
                repo.path(gen,'.rvdata2').write_bytes(b'engine')
                rows=''.join(f'{("V" if rules[k]=="int" else "F")}\t{k}\t{1 if k in (A,S) else 0}\n' for k in sorted(rules))
                repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t37\t23\t17\t201\t2\n'+rows)
                repo.commit(gen)
                store=ProgressStore(STORY_RULES);CheckpointRepository(Path(tmp),STORY_RULES).seed(store,gen)
                self.assertEqual(set(store.values),set(rules))
                for flag in (A,S):self.assertEqual(store.values.get(flag),True if flag in rules else None)
        with tempfile.TemporaryDirectory() as tmp:
            rules={**PRE_BONFIRE37_STORY_RULES,A:'bool'}
            gen='coop-20261230000000-98765432';repo=CheckpointRepository(Path(tmp),rules)
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            rows=''.join(f'{("V" if rules[k]=="int" else "F")}\t{k}\t0\n' for k in sorted(rules))
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t37\t23\t17\t201\t2\n'+rows)
            repo.commit(gen)
            with self.assertRaises(CheckpointError):CheckpointRepository(Path(tmp),STORY_RULES).load(gen)

class Bonfire37Authority(unittest.IsolatedAsyncioTestCase):
    async def test_host_authoritative_pair_only_and_native_reset_not_sticky(self):
        s=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        h,g=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await h.connect('127.0.0.1',port,'Host');await g.connect('127.0.0.1',port,'Guest')
            await h.move(37,23,17,8);await g.move(37,22,16,6)
            await h.world_request('world_info');await g.world_request('world_info')
            await h.world_request('world_patch',expected_revision=0,entries=[[A,False],[S,False]])
            old_bag={'gold':17,'entries':[['item',1,3],['item',2,2]]}
            await g.world_request('guest_bag_offer',bag=old_bag);before=await g.world_request('guest_bag_status')
            await h.world_request('event_report',map_id=37,event_id=18,x=23,y=16)
            await g.world_request('event_request',map_id=37,event_id=18)
            pending=(await h.world_request('event_status'))['pending']
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('world_patch',expected_revision=1,entries=[[A,True],[S,True]])
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            await h.world_request('event_resolve',intent_id=pending['id'],accepted=True)
            self.assertEqual(await g.fetch_progress(),(1,{A:False,S:False}))
            await h.world_request('world_patch',expected_revision=1,entries=[[A,True],[S,True]])
            once=await g.fetch_progress();self.assertEqual(once,(2,{A:True,S:True}))
            await h.world_request('world_patch',expected_revision=2,entries=[[A,True],[S,True]])
            self.assertEqual(await g.fetch_progress(),once)
            # Original reset may clear global s141 independently. No sticky-true or range.
            await h.world_request('world_patch',expected_revision=2,entries=[[S,False]])
            self.assertEqual(await g.fetch_progress(),(3,{A:True,S:False}))
            for key in ('v.29','v.30','v.31','s.130','s.142'):
                with self.assertRaisesRegex(ProtocolError,'not allowed'):
                    await h.world_request('world_patch',expected_revision=3,entries=[[key,True]])
            current=await g.world_request('guest_bag_status')
            self.assertEqual((current['bag'],current['revision']),(before['bag'],before['revision']))
        finally:
            await h.close();await g.close();listener.close();await listener.wait_closed();await s.close()
