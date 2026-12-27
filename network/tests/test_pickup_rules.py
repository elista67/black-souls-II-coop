import unittest
from pickup_rules import PICKUP_EVENTS,PICKUP_REWARDS
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES
from world_progress_store import ProgressStore,MAX_PATCH
class PickupRuleTests(unittest.TestCase):
    def test_only_reviewed_one_time_pickups_are_shared(self):
        self.assertEqual(len(PICKUP_EVENTS),40)
        self.assertEqual(len({m for m,e in PICKUP_EVENTS}),6)
        self.assertTrue(PICKUP_EVENTS<=ALL_EVENT_RULES)
        self.assertNotIn((51,28),PICKUP_EVENTS)
        self.assertNotIn((51,73),PICKUP_EVENTS)
        self.assertEqual(PICKUP_REWARDS[51,61],[(126,3,1)])
        self.assertTrue(all(STORY_RULES[f'ss.{m}.{e}.A']=='bool' for m,e in PICKUP_EVENTS))
    def test_shared_pickup_flags_span_multiple_pages(self):
        store=ProgressStore(STORY_RULES);rows=[[f'ss.{m}.{e}.A',True] for m,e in sorted(PICKUP_EVENTS)]
        for i in range(0,len(rows),MAX_PATCH):store.patch(store.revision,rows[i:i+MAX_PATCH])
        found=[];cursor=0
        while cursor is not None:
            page=store.page(store.revision,cursor);found+=page['entries'];cursor=page['next_cursor']
        self.assertEqual(dict(found),dict(rows))

    def test_old_checkpoint_still_loads_without_guessing_pickup_flags(self):
        import tempfile
        from pathlib import Path
        from checkpoint_repo import CheckpointRepository,CheckpointError
        keys={f'ss.{m}.{e}.A' for m,e in PICKUP_EVENTS}
        legacy={k:v for k,v in STORY_RULES.items() if k not in keys}
        with tempfile.TemporaryDirectory() as d:
            repo=CheckpointRepository(Path(d),legacy);gen='coop-20261227151533-12345678'
            repo.path(gen,'.rvdata2').write_bytes(b'old engine snapshot')
            repo.path(gen,'.tsv').write_text(f'BS2CHECKPOINT1\t{gen}\t51\t25\t61\t201\t2\n'+''.join(f'F\t{k}\t0\n' for k in sorted(legacy)))
            repo.commit(gen)
            upgraded=CheckpointRepository(Path(d),STORY_RULES);store=ProgressStore(STORY_RULES)
            data=upgraded.seed(store,gen)
            self.assertEqual(set(data['world']),set(legacy))
            self.assertFalse(keys.intersection(store.values))
            with self.assertRaises(CheckpointError):upgraded.read_meta(gen)
