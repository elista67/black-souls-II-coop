import unittest
from dialogue import Dialogue
from dialogue_ipc import encode_status
from gameplay import CommandError
class DialogueCursorTests(unittest.TestCase):
    def test_guest_cannot_decide_and_host_choice_survives_close(self):
        d=Dialogue();p={1:{'map_id':51}}
        d.report(1,dict(seq=1,map_id=51,active=True,background=0,position=2,face='',face_index=0,texts=['Test'],choices=['One','Two']),p)
        with self.assertRaises(CommandError):d.select(2,dict(seq=1,index=1,confirmed=True))
        d.select(1,dict(seq=1,index=1,confirmed=False))
        self.assertIn('I\t1',encode_status('online',2,d.snapshot({1,2})))
        d.select(1,dict(seq=1,index=1,confirmed=True))
        with self.assertRaises(CommandError):d.select(1,dict(seq=1,index=0,confirmed=True))
        d.report(1,dict(seq=2,map_id=51,active=False),p)
        self.assertIn('R\t1\t1',encode_status('online',2,d.snapshot({1,2})))
        with self.assertRaises(CommandError):d.select(1,dict(seq=1,index=0,confirmed=True))
