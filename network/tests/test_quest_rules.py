import unittest,tempfile
from pathlib import Path
from quest_rules import QUEST_EVENTS,QUEST_PAGES
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES,PICKUP_STORY_RULES,LEGACY_STORY_RULES,PRE_NPC_STORY_RULES,STAGED_QUEST_RULES,PRE_MAP101_STORY_RULES,MAP101_STORY_RULES,PRE_STAGED_REWARD_STORY_RULES,STAGED_REWARD_RULES,PRE_CHOICE_REWARD_STORY_RULES,CHOICE_REWARD_RULES
from checkpoint_repo import CheckpointRepository,CheckpointError
from world_progress_store import ProgressStore
from progress_ipc import encode_progress,read_patch
class QuestRuleTests(unittest.TestCase):
    def test_numeric_story_value_and_reviewed_pages(self):
        self.assertEqual(len(STORY_RULES),91)
        self.assertEqual(STORY_RULES['v.11'],'int')
        self.assertTrue(QUEST_EVENTS<=ALL_EVENT_RULES)
        self.assertEqual(sum(map(len,QUEST_PAGES.values())),18)
        self.assertIn('V\tv.11\t3',encode_progress('online',1,1,{'v.11':3}))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'patch.tsv';path.write_text('quest\t0\nv.11\t3\n')
            store=ProgressStore(STORY_RULES);cmd=read_patch(path);store.patch(cmd['expected_revision'],cmd['entries'])
            self.assertEqual(store.values['v.11'],3)
    def test_previous_world_schemas_can_be_loaded(self):
        for rules in [LEGACY_STORY_RULES,PICKUP_STORY_RULES,PRE_NPC_STORY_RULES,PRE_MAP101_STORY_RULES,PRE_STAGED_REWARD_STORY_RULES]:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);gen='coop-20261228022500-12345678';repo=CheckpointRepository(root,rules)
                repo.path(gen,'.rvdata2').write_bytes(b'engine')
                repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t25\t61\t201\t2\n'+''.join(f'{t}\t{k}\t0\n' for k in sorted(rules) for t in ['V' if rules[k]=='int' else 'F']))
                repo.commit(gen);new=CheckpointRepository(root,STORY_RULES);store=ProgressStore(STORY_RULES);new.seed(store,gen)
                self.assertEqual(set(store.values),set(rules));self.assertNotIn('s.506',store.values)

    def test_exact_staged_event_keys_and_no_local_flags(self):
        self.assertEqual(STAGED_QUEST_RULES,{'s.108':'bool','s.109':'bool'})
        self.assertEqual(set(PRE_MAP101_STORY_RULES)-set(PRE_NPC_STORY_RULES),set(STAGED_QUEST_RULES))
        self.assertNotIn('s.7',STORY_RULES)
        self.assertEqual(CHOICE_REWARD_RULES,{'ss.51.95.A':'bool'})
        self.assertNotIn('ss.51.95.A',PRE_CHOICE_REWARD_STORY_RULES)
        for personal_key in ('s.598','s.173','v.68','v.83'):self.assertNotIn(personal_key,STORY_RULES)
        for event,flag,trigger in [(95,108,0),(96,109,1),(97,109,1)]:
            pages=QUEST_PAGES[(51,event)][:1] if event==95 else QUEST_PAGES[(51,event)]
            self.assertEqual(len(pages),1)
            t,codes,flags=pages[0]
            self.assertEqual(t,trigger)
            self.assertIn((121,[flag,flag,0]),flags)
            self.assertTrue(set(codes).isdisjoint({125,126,127,128,201,301,355,655}))
    def test_legacy_reject_partial_new_schema(self):
        rules={**PRE_NPC_STORY_RULES,'s.108':'bool'}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);gen='coop-20261228022500-12345678';repo=CheckpointRepository(root,rules)
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t25\t61\t201\t2\n'+''.join(f'{t}\t{k}\t0\n' for k in sorted(rules) for t in ['V' if rules[k]=='int' else 'F']))
            repo.commit(gen)
            with self.assertRaises(CheckpointError):CheckpointRepository(root,STORY_RULES).seed(ProgressStore(STORY_RULES),gen)

    def test_map101_transition_only_adds_two_world_keys(self):
        self.assertEqual(MAP101_STORY_RULES,{'s.501':'bool','s.502':'bool'})
        self.assertEqual(set(PRE_STAGED_REWARD_STORY_RULES)-set(PRE_MAP101_STORY_RULES),set(MAP101_STORY_RULES))
        self.assertEqual(QUEST_PAGES[(101,15)][0][2],[(121,[501,501,1]),(121,[502,502,0]),(121,[174,174,0])])
        self.assertNotIn((101,6),ALL_EVENT_RULES)  # Transfers remain local.
    def test_map101_partial_schema_rejected(self):
        rules={**PRE_MAP101_STORY_RULES,'s.501':'bool'}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);gen='coop-20261228022500-12345678';repo=CheckpointRepository(root,rules)
            repo.path(gen,'.rvdata2').write_bytes(b'engine')
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t101\t21\t12\t201\t2\n'+''.join(f'{t}\t{k}\t0\n' for k in sorted(rules) for t in ['V' if rules[k]=='int' else 'F']))
            repo.commit(gen)
            with self.assertRaises(CheckpointError):CheckpointRepository(root,STORY_RULES).seed(ProgressStore(STORY_RULES),gen)
