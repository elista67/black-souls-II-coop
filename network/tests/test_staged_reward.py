"""Bounded event16 stage/authority contract; engine transaction tested separately."""
import asyncio,tempfile,unittest
from pathlib import Path
from client import Client
from protocol import MAX_FRAME,ProtocolError
from server import Session
from quest_rules import STAGED_REWARD_EVENT,STAGED_REWARD_PAGES,STAGED_REWARD_ITEMS,QUEST_EVENTS
from pickup_rules import PICKUP_EVENTS
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES,PRE_STAGED_REWARD_STORY_RULES,STAGED_REWARD_RULES,PRE_CHOICE_REWARD_STORY_RULES
from checkpoint_repo import CheckpointRepository,CheckpointError
from world_progress_store import ProgressStore

class StagedRewardRules(unittest.TestCase):
    def test_exact_five_keys_and_native_stages(self):
        self.assertEqual(STAGED_REWARD_EVENT,(101,16))
        self.assertIn(STAGED_REWARD_EVENT,QUEST_EVENTS)
        self.assertNotIn(STAGED_REWARD_EVENT,PICKUP_EVENTS)
        self.assertEqual(STAGED_REWARD_ITEMS,((87,1),(88,1)))
        self.assertEqual(STAGED_REWARD_RULES,{**{f'ss.101.16.{ch}':'bool' for ch in 'ABCD'},'s.506':'bool'})
        self.assertEqual(set(PRE_CHOICE_REWARD_STORY_RULES)-set(PRE_STAGED_REWARD_STORY_RULES),set(STAGED_REWARD_RULES))
        self.assertEqual(STAGED_REWARD_PAGES[:4],[(0,[123,0],[(123,[ch,0])]) for ch in 'ABCD'])
        self.assertEqual(STAGED_REWARD_PAGES[4],(0,[128,128,121,0],[(121,[506,506,0])]))
    def test_partial_migrated_schema_rejected(self):
        rules={**PRE_STAGED_REWARD_STORY_RULES,'s.506':'bool'}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);gen='coop-20261228022500-12345678';repo=CheckpointRepository(root,rules)
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t101\t30\t29\t201\t2\n'+''.join(f'{t}\t{k}\t0\n' for k in sorted(rules) for t in ['V' if rules[k]=='int' else 'F']))
            repo.commit(gen)
            with self.assertRaises(CheckpointError):CheckpointRepository(root,STORY_RULES).seed(ProgressStore(STORY_RULES),gen)
    def test_both_engine_roles_share_exact_validator(self):
        root=Path(__file__).resolve().parents[2]
        helpers=[]
        for role in ('host','guest'):
            text=(root/role/'Mods/bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            helpers.append(text.split('  STAGED_REWARD_EVENT=[101,16]')[1].split('  # Map 101')[0])
            self.assertIn('return nil if kind==:staged_reward && !staged_reward_plan(e)',text)
            self.assertIn('return if BS2CoopEventInteraction.staged_reward_handle_start(self)',text)
        self.assertEqual(*helpers)

class StagedRewardNetwork(unittest.IsolatedAsyncioTestCase):
    async def test_host_authoritative_same_map_stage_chain_only(self):
        s=Session(event_rules=ALL_EVENT_RULES,progress_rules=STORY_RULES)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        h,g=Client(),Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            await h.connect('127.0.0.1',port,'Host');await g.connect('127.0.0.1',port,'Guest')
            await h.move(101,29,29,6);await g.move(101,30,30,8)
            await h.world_request('world_info');await g.world_request('world_info')
            with self.assertRaisesRegex(ProtocolError,'only host'):
                await g.world_request('world_patch',expected_revision=0,entries=[['s.506',True]])
            for i,key in enumerate([f'ss.101.16.{ch}' for ch in 'ABCD']+['s.506']):
                await h.world_request('event_report',map_id=101,event_id=16,x=30,y=29)
                await g.world_request('event_request',map_id=101,event_id=16)
                pending=(await h.world_request('event_status'))['pending']
                self.assertEqual(pending['id'],i+1)
                with self.assertRaisesRegex(ProtocolError,'only host'):
                    await g.world_request('event_resolve',intent_id=pending['id'],accepted=True)
                await h.world_request('event_resolve',intent_id=pending['id'],accepted=True)
                await h.world_request('world_patch',expected_revision=i,entries=[[key,True]])
            self.assertEqual(await g.fetch_progress(),(5,{k:True for k in STAGED_REWARD_RULES}))
            await h.world_request('event_report_batch',map_id=101,targets=[])
            with self.assertRaises(ProtocolError):
                await g.world_request('event_request',map_id=101,event_id=16)
            await h.move(51,1,1,2);await h.world_request('world_info')
            with self.assertRaises(ProtocolError):
                await g.world_request('event_request',map_id=101,event_id=16)
        finally:
            await h.close();await g.close();listener.close();await listener.wait_closed();await s.close()
