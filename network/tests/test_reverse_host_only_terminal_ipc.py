import tempfile,unittest
from pathlib import Path
from reverse_ipc import *

class HostOnlyTerminalIPCTests(unittest.TestCase):
    def test_strict_new_command_gates_and_exact_native_flags(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reverse-command.tsv'
            def read(s,enabled=True,owner=True,parity=True):
                p.write_text(s+'\n',encoding='ascii')
                return read_reverse_command(p,parity_enabled=parity,owner_escape_enabled=owner,owner_terminal_enabled=enabled)
            proof='D1\treverse_observe\t1\t8\thost_only_defeat_proof\t202\t1\t13\t1'
            self.assertTrue(read(proof)['native_death'])
            self.assertIsNone(read(proof,False));self.assertIsNone(read(proof,True,False));self.assertIsNone(read(proof,True,True,False))
            report='E1\treverse_host_only_escape_report\t1\t2\t7\t3\t202\t1\t1\t1\t1'
            stats='\nT\t202,0,80,100,3,10,0,0\t1,0,40,100,0,0,0,0'
            self.assertTrue(read(report+stats)['native_abort']);self.assertIsNone(read(report[:-1]+'0'+stats))
            self.assertIsNone(read(report));self.assertIsNone(read(report+stats+stats));self.assertIsNone(read(report+stats,False))
            prefix='R1\treverse_host_only_finish\t1\t2\t9\t8\t1'
            profile='\t1\t1\t11\t9\t5\t150\t80\t3\t0\t75'
            rows='\nC\t0\tW\t2'
            self.assertEqual(read(prefix+'\t1'+profile+rows)['result'],1)
            self.assertIsNone(read(prefix+'\t1'+profile+rows,False))
            death=prefix+'\t2'+profile
            self.assertIsNone(read(death+rows))
            self.assertEqual(read(death+'\t1\t11'+rows)['native_common_event'],11)
            self.assertIsNone(read(death+'\t1\t10'+rows))
            guest=death.replace('reverse_host_only_finish','reverse_host_only_owner_confirm')
            self.assertEqual(read(guest+rows)['result'],2)
            self.assertIsNone(read(guest+'\t1\t11'+rows))
    def test_terminal_status_companion_and_legacy_owner_unchanged(self):
        data=dict(terminal_enabled=True,enabled=True,lease_id=1,offer_id=2,observation_seq=7,phase='owner_departed',
                  host_only_result=-1,host_only_escape_pending=0,host_only_escape_last=dict(proof_seq=7,input_id=3,departure_id=1,success=True))
        self.assertEqual(encode_reverse_owner_terminal('online',1,data).strip().split('\t'),
            ['BS2REVTERM1','online','1','1','1','2','7','owner_departed','-1','0','7','3','1','1'])
        self.assertEqual(encode_reverse_owner_terminal('offline',1,data).strip().split('\t'),
            ['BS2REVTERM1','offline','1','0','0','0','0','unavailable','-1','0','0','0','0','-1'])
        self.assertEqual(len(encode_reverse_owner('online',1,data).strip().split('\t')),20)
        parity=encode_reverse_parity('online',1,dict(enabled=True,escape_attempt=dict(host_only=True,input_id=3,actor=202,seq=7)))
        self.assertEqual(parity.strip().split('\t')[8:11],['0','0','0'])
