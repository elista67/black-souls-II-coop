import unittest
from world_state_ipc import encode_world

class WorldIPCTest(unittest.TestCase):
    def test_strict_order_and_bool_values(self):
        snap={'world':{'revision':4,'flags':{'ss.7.1.A':True,'demo.door':False}}}
        self.assertEqual(encode_world(snap,'online',2),'BS2WORLD1\tonline\t2\t4\nF\tdemo.door\t0\nF\tss.7.1.A\t1\n')
    def test_offline_never_exports_flags(self):
        snap={'world':{'revision':4,'flags':{'demo.door':True}}}
        self.assertEqual(encode_world(snap,'offline',1),'BS2WORLD1\toffline\t1\t4\n')
        self.assertEqual(encode_world(None,'connecting',0),'BS2WORLD1\tconnecting\t0\t-1\n')
    def test_reject_bad_revision_or_flag(self):
        for world in ({'revision':True,'flags':{}},{'revision':0,'flags':{'bad\tkey':True}},{'revision':0,'flags':{'ok':1}}):
            with self.assertRaises(ValueError):encode_world({'world':world},'online',1)
        with self.assertRaises(ValueError):encode_world(None,'wrong',0)
        with self.assertRaises(ValueError):encode_world(None,'online',3)

if __name__=='__main__':unittest.main()
