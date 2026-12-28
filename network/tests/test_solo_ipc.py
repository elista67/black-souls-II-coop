import tempfile,unittest
from pathlib import Path
from solo_ipc import read_solo_command,encode_solo
class SoloIPCTests(unittest.TestCase):
    def test_requests_and_approval(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'command.tsv';p.write_text('R1\trequest\t51\t13\t1\t3\t4\n',encoding='ascii')
            self.assertEqual(read_solo_command(p),dict(type='solo_request',request_id='R1',map_id=51,event_id=13,troop=1,bag_revision=3,character_revision=4))
            p.write_text('R2\tapprove\t1\t1\t3\t4\n',encoding='ascii')
            self.assertEqual(read_solo_command(p)['character_revision'],4)
    def test_finish_validates_combined_state_and_limits(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'command.tsv';h='R1\tfinish\t1\t0\t25\t10\t9\t1\t0\t100\t20\t0\n'
            p.write_text(h+'B\tI\t2\t3\nC\t0\tN\t0\n',encoding='ascii');cmd=read_solo_command(p)
            self.assertEqual(cmd['bag'],{'gold':25,'entries':[['item',2,3]]});self.assertEqual(cmd['character']['equips'],[[0,'none',0]])
            p.write_text(h+'B\tI\t2\t3\nB\tI\t2\t4\n',encoding='ascii');self.assertIsNone(read_solo_command(p))
            p.write_bytes(b'X'*65537);self.assertIsNone(read_solo_command(p))
    def test_status_grammar(self):
        row=encode_solo('online',2,{'lease':{'phase':'active','id':1,'map_id':51,'event_id':13,'troop':1,'bag_revision':2,'character_revision':3,'battle_result':-1}})
        self.assertEqual(row,'BS2SOLO1\tonline\t2\tactive\t1\t51\t13\t1\t2\t3\t-1\t0\tnone\t-1\n')
