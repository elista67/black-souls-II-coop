import tempfile,unittest
from pathlib import Path
from reverse_ipc import *

class ReverseParityIPCTests(unittest.TestCase):
    def test_escape_failure_success_and_ack_strict_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reverse-command.tsv'
            def read(row,enabled=True):
                p.write_text(row+'\n',encoding='ascii')
                return read_reverse_command(p,parity_enabled=enabled)
            failure='E1\treverse_escape_report\t1\t2\t4\t1\t202\t0\t1'
            value=read(failure)
            self.assertEqual(value,dict(type='reverse_escape_report',request_id='E1',lease_id=1,offer_id=2,
                                   observation_seq=4,input_id=1,host_actor=202,success=False,native_escape=True))
            self.assertIsNone(read(failure,False))
            self.assertIsNone(read(failure+'\nB\tI\t1\t2'))
            head='E2\treverse_escape_report\t1\t2\t4\t1\t202\t1\t1\t11\t9\t5\t150\t79\t2\t0\t70'
            rows='\nC\t0\tW\t2\nB\tI\t1\t3\nT\t10,0,90,100,3,10,0,0\t1,0,40,100,0,0,0,800'
            value=read(head+rows)
            self.assertEqual(value['character']['hp'],79)
            self.assertEqual(value['stats']['actors'],[[10,0,90,100,3,10,0,0]])
            self.assertEqual(value['bag'],{'gold':70,'entries':[['item',1,3]]})
            self.assertIsNone(read(head))
            self.assertIsNone(read(head+rows+'\nT\t-\t-'))
            self.assertIsNone(read(head+rows,False))
            self.assertEqual(read('A1\treverse_escape_ack\t1\t2\t6\t1')['observation_seq'],6)
            self.assertIsNone(read('A1\treverse_escape_ack\t1\t2\t6\t1',False))
            self.assertIsNone(read('I1\treverse_input_open\t1\t2\t4\t1\t202\tescape:0:-1',False))
    def test_native_defeat_recovery_attestation_and_legacy_victory(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reverse-command.tsv'
            def read(row,enabled=True):
                p.write_text(row+'\n',encoding='ascii')
                return read_reverse_command(p,parity_enabled=enabled)
            proof='D1\treverse_observe\t1\t6\tdefeat_proof\t202\t14\t1'
            self.assertEqual(read(proof)['native_event'],14)
            self.assertIsNone(read(proof,False))
            self.assertIsNone(read(proof[:-1]+'0'))
            prefix='D2\treverse_settle_host\t1\t2\t8\t'
            suffix='\t1\t1\t11\t9\t5\t150\t80\t3\t0\t0'
            self.assertEqual(read(prefix+'0'+suffix,False)['result'],0)
            self.assertIsNone(read(prefix+'2'+suffix))
            death=prefix+'2'+suffix+'\t1\t11\nC\t0\tW\t2\nB\tI\t17\t1'
            self.assertEqual(read(death)['native_common_event'],11)
            self.assertIsNone(read(death,False))
            self.assertIsNone(read(death.replace('\t1\t11\n','\t1\t10\n')))
    def test_parity_and_escape_result_wire_fields_exact(self):
        data={'enabled':True,'lease_id':1,'offer_id':2,'settlement_result':-1,'defeat_proof_seq':0,
              'escape_attempt':{'input_id':8,'actor':202,'seq':20},
              'escape_result':{'lease_id':1,'offer_id':2,'observation_seq':22,'input_id':8},
              'last_escape':{'lease_id':1,'offer_id':1,'observation_seq':12,'input_id':4}}
        self.assertEqual(encode_reverse_parity('online',1,data).strip().split('\t'),
            ['BS2REVPAR1','online','1','1','1','2','-1','0','8','202','20','1','2','22','8','1','1','12','4'])
        self.assertEqual(len(encode_reverse_parity('offline',1,data).strip().split('\t')),19)
        value=dict(lease_id=1,offer_id=2,observation_seq=22,input_id=8,result=1,participant_slot=1,
                   character={'template':11,'class_id':9,'level':5,'exp':150,'hp':79,'mp':2,'tp':0,'equips':[[0,'weapon',2]]},
                   bag={'gold':70,'entries':[['item',1,3]]})
        out=encode_reverse_escape_result('online',1,value).splitlines()
        self.assertEqual(out[0].split('\t'),['BS2REVESC1','online','1','1','2','22','8','1','1','11','9','5','150','79','2','0','70'])
        self.assertEqual(out[1:],['C\t0\tW\t2','B\tI\t1\t3'])
        h=encode_reverse_escape_result('offline',1,value).strip().split('\t')
        self.assertEqual(len(h),17);self.assertEqual(h[7],'-1')
