import unittest
from event_intents import EventIntents,TTL
from expanded_progress_rules import EVENT_TROOPS
from gameplay import CommandError
class ExpandedEventTests(unittest.TestCase):
    def test_select_different_events_and_maps(self):
        q=EventIntents(EVENT_TROOPS)
        for map_id,event_id in [(51,13),(37,31),(53,15),(29,24),(47,7)]:
            players={1:dict(map_id=map_id,x=25,y=61),2:dict(map_id=map_id,x=18,y=46)}
            q.report(1,dict(map_id=map_id,event_id=event_id,x=18,y=47),players,False)
            q.request(2,dict(map_id=map_id,event_id=event_id),players,False)
            intent=q.snapshot()
            self.assertEqual((intent['map_id'],intent['event_id']),(map_id,event_id))
            q.resolve(1,dict(intent_id=intent['id'],accepted=True),players,False)
            self.assertTrue(q.last_result['accepted'])
    def test_changed_target_cannot_resolve_old(self):
        q=EventIntents(EVENT_TROOPS)
        players={1:dict(map_id=51,x=25,y=61),2:dict(map_id=51,x=18,y=46)}
        q.report(1,dict(map_id=51,event_id=13,x=18,y=47),players,False)
        q.request(2,dict(map_id=51,event_id=13),players,False)
        q.report(1,dict(map_id=51,event_id=14,x=18,y=47),players,False)
        with self.assertRaises(CommandError):q.resolve(1,dict(intent_id=1,accepted=True),players,False)
        q.resolve(1,dict(intent_id=1,accepted=False),players,False)
        self.assertFalse(q.last_result['accepted'])
