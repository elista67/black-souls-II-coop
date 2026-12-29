import tempfile,unittest
from pathlib import Path
from reverse_ipc import read_reverse_command,encode_reverse_current_bag

class ReverseItem1IPCTests(unittest.TestCase):
    def test_exact_native_proof_and_default_disabled(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'command.tsv'
            fields=['R1','reverse_item_used',1,1,20,3,202,1,1,2,1,19,80,90,900,900,0,1,1,1]
            p.write_text('\t'.join(map(str,fields))+'\n',encoding='ascii')
            self.assertIsNone(read_reverse_command(p))
            m=read_reverse_command(p,item1_enabled=True)
            self.assertEqual(m['input_id'],3);self.assertEqual(m['actor'],202);self.assertEqual(m['item'],1)
            self.assertEqual(m['old_qty'],2);self.assertEqual(m['new_qty'],1);self.assertTrue(m['native_item']);self.assertTrue(m['native_quick'])
            fields[-1]=0;p.write_text('\t'.join(map(str,fields))+'\n',encoding='ascii')
            self.assertIsNone(read_reverse_command(p,item1_enabled=True))
    def test_current_bag_generation(self):
        raw=encode_reverse_current_bag('online',1,dict(lease_id=2,offer_id=3,item_revision=1,bag=dict(gold=31,entries=[['item',1,1]])))
        self.assertIn('BS2REVCURRENT1\tonline\t1\t2\t3\t1\t31\n',raw)
        self.assertIn('I\t1\t1\n',raw)
