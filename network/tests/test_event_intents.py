import unittest
from event_intents import EventIntents
from gameplay import CommandError
class EventIntentTests(unittest.TestCase):
    def setUp(self):
        self.t=0
        self.q=EventIntents({(51,13)},clock=lambda:self.t)
        self.players={1:dict(map_id=51,x=10,y=10),2:dict(map_id=51,x=18,y=45)}
        self.report=dict(map_id=51,event_id=13,x=18,y=46)
        self.intent=dict(map_id=51,event_id=13)
    def test_only_host_target_guest_request_host_resolve(self):
        with self.assertRaises(CommandError):self.q.report(2,self.report,self.players,False)
        self.q.report(1,self.report,self.players,False)
        with self.assertRaises(CommandError):self.q.request(1,self.intent,self.players,False)
        self.q.request(2,self.intent,self.players,False)
        self.assertEqual(self.q.snapshot(),dict(id=1,map_id=51,event_id=13))
        with self.assertRaises(CommandError):self.q.request(2,self.intent,self.players,False)
        with self.assertRaises(CommandError):self.q.resolve(2,dict(intent_id=1,accepted=True),self.players,False)
        self.q.resolve(1,dict(intent_id=1,accepted=True),self.players,False)
        self.assertIsNone(self.q.snapshot())
        self.assertEqual(self.q.last_result,dict(id=1,accepted=True))
    def test_range_stale_and_battle_rejected(self):
        with self.assertRaises(CommandError):self.q.report(1,dict(self.report,event_id=14),self.players,False)
        self.q.report(1,self.report,self.players,False)
        with self.assertRaises(CommandError):self.q.request(2,self.intent,self.players,True)
        self.players[2]['x']=60
        with self.assertRaises(CommandError):self.q.request(2,self.intent,self.players,False)
        self.players[2]['x']=18
        self.q.request(2,self.intent,self.players,False)
        self.players[2]['map_id']=7
        with self.assertRaises(CommandError):self.q.resolve(1,dict(intent_id=1,accepted=True),self.players,False)
        self.t=21
        self.assertIsNone(self.q.snapshot())
        self.assertEqual(self.q.last_result,dict(id=1,accepted=False))
        self.players[2]['map_id']=51
        with self.assertRaises(CommandError):self.q.request(2,self.intent,self.players,False)
