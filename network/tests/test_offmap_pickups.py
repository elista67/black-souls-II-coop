import unittest
from event_intents import EventIntents
from gameplay import CommandError
from pickup_rules import PICKUP_POSITIONS,PICKUP_EVENTS

class OffmapPickupTests(unittest.TestCase):
    def setUp(self):
        self.q=EventIntents(PICKUP_EVENTS|{(47,7)})
        self.players={1:dict(map_id=51,x=16,y=44),2:dict(map_id=47,x=21,y=4)}
        self.msg=dict(map_id=47,event_id=12)
    def test_remote_pickup_needs_no_host_target(self):
        self.assertEqual(set(PICKUP_POSITIONS),set(PICKUP_EVENTS))
        self.q.request(2,self.msg,self.players,False)
        self.assertEqual(self.q.snapshot(),dict(id=1,map_id=47,event_id=12))
        self.q.resolve(1,dict(intent_id=1,accepted=True),self.players,False)
        self.assertEqual(self.q.last_result,dict(id=1,accepted=True))
    def test_remote_pickup_denies_unreviewed_events_and_distant_players(self):
        for msg in (dict(map_id=47,event_id=7),dict(map_id=47,event_id=999),dict(map_id=51,event_id=61),dict(map_id=[],event_id=12)):
            with self.assertRaises(CommandError):self.q.request(2,msg,self.players,False)
        self.players[2]['x']=24
        with self.assertRaises(CommandError):self.q.request(2,self.msg,self.players,False)
        self.players[2]['x']=21
        with self.assertRaises(CommandError):self.q.request(2,self.msg,self.players,True)
        with self.assertRaises(CommandError):self.q.request(1,self.msg,self.players,False)
        with self.assertRaises(CommandError):EventIntents(set()).request(2,self.msg,self.players,False)
    def test_remote_pickup_revalidates_location_and_online_status(self):
        self.q.request(2,self.msg,self.players,False)
        for players in ({1:self.players[1],2:dict(map_id=53,x=21,y=4)}, {1:self.players[1],2:dict(map_id=47,x=24,y=4)}, {2:self.players[2]}):
            with self.assertRaises(CommandError):self.q.resolve(1,dict(intent_id=1,accepted=True),players,False)
        with self.assertRaises(CommandError):self.q.resolve(1,dict(intent_id=1,accepted=True),self.players,True)
        self.q.resolve(1,dict(intent_id=1,accepted=False),self.players,False)
        self.assertFalse(self.q.last_result['accepted'])
    def test_same_map_still_requires_fresh_host_target(self):
        self.players[1]['map_id']=47
        with self.assertRaises(CommandError):self.q.request(2,self.msg,self.players,False)
        self.q.report(1,dict(self.msg,x=21,y=4),self.players,False)
        self.q.request(2,self.msg,self.players,False)
        self.q.resolve(1,dict(intent_id=1,accepted=True),self.players,False)
        self.assertTrue(self.q.last_result['accepted'])
