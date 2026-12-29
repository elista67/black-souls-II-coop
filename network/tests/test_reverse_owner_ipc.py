import tempfile,unittest
from pathlib import Path
from reverse_ipc import *

class ReverseOwnerIPCTests(unittest.TestCase):
    def test_owner_intent_report_rejoin_and_result_grammar(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reverse-command.tsv'
            def read(s,enabled=True,parity=True):
                p.write_text(s+'\n',encoding='ascii')
                return read_reverse_command(p,parity_enabled=parity,owner_escape_enabled=enabled)
            intent='I1\treverse_owner_escape_intent\t1\t2\t4\t10\t1\t1\t1'
            value=read(intent)
            self.assertEqual(value,dict(type='reverse_owner_escape_intent',request_id='I1',lease_id=1,offer_id=2,observation_seq=4,
                                       owner_actor=10,native_input=True,safe_boundary=True,can_escape=True))
            self.assertIsNone(read(intent,False));self.assertIsNone(read(intent,True,False));self.assertIsNone(read(intent[:-1]+'0'))
            failed='F1\treverse_owner_escape_report\t1\t2\t4\t1\t10\t0\t1'
            two='\nT\t10,0,70,100,3,10,0,0|202,1,80,100,3,10,0,0\t1,0,40,100,0,0,0,0'
            one='\nT\t202,0,80,100,3,10,0,0\t1,0,40,100,0,0,0,0'
            self.assertEqual(read(failed+two)['stats']['actors'][1][0],202)
            self.assertIsNone(read(failed));self.assertIsNone(read(failed+two+two))
            profile='\t10\t9\t4\t150\t70\t3\t0\t90'
            rows='\nC\t0\tW\t2'
            success=failed.replace('\t0\t1','\t1\t1')+profile+rows+one
            val=read(success);self.assertEqual(val['character']['hp'],70);self.assertEqual(val['bag']['gold'],90)
            self.assertIsNone(read(success,False))
            prepare='P1\treverse_owner_rejoin_prepare\t1\t2\t6\t1\t10\t1'+profile+rows
            self.assertEqual(read(prepare)['departure_id'],1)
            self.assertIsNone(read(prepare+one))
            applied='A1\treverse_owner_rejoin_applied\t1\t2\t6\t1\t2\t10\t1'+two
            self.assertEqual(read(applied)['transition_id'],2)
            self.assertIsNone(read(applied+rows))
            proof='V1\treverse_observe\t1\t8\thost_only_victory_proof\t202\t1\t13\t1'
            self.assertEqual(read(proof)['departure_id'],1);self.assertIsNone(read(proof,False))
            result='R1\treverse_host_only_finish\t1\t2\t9\t8\t1\t0\t1\t1'+profile+rows
            self.assertEqual(read(result)['proof_seq'],8)
            self.assertEqual(read(result.replace('reverse_host_only_finish','reverse_host_only_owner_confirm'))['bag']['gold'],90)
            self.assertIsNone(read(result.replace('\t8\t1\t0','\t8\t1\t2')))
    def test_owner_status_exact_generation_and_offline(self):
        data=dict(enabled=True,lease_id=1,offer_id=2,observation_seq=6,phase='owner_departed',
                  owner_present=False,departure_id=1,outside_seen=True,position_seq=12,last_transition_id=1,
                  last_transition_outcome='escaped')
        self.assertEqual(encode_reverse_owner('online',2,data).strip().split('\t'),
            ['BS2REVOWNER1','online','2','1','1','2','6','owner_departed','0','0','none','1','1','12','1','escaped','0','0','0','0'])
        self.assertEqual(encode_reverse_owner('offline',2,data).strip().split('\t'),
            ['BS2REVOWNER1','offline','2','0','0','0','0','unavailable','0','0','none','0','0','0','0','none','0','0','0','0'])
        with self.assertRaises(ValueError):encode_reverse_owner('online',2,dict(data,phase='fake'))
