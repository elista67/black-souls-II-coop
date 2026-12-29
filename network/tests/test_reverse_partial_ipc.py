import tempfile,unittest
from pathlib import Path
from reverse_ipc import *

class ReversePartialIPCTests(unittest.TestCase):
    def test_exact_partial_proof_reward_and_recovery_only_opted_in(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reverse-command.tsv'
            def read(row,enabled=True,parity=True):
                p.write_text(row+'\n',encoding='ascii')
                return read_reverse_command(p,parity_enabled=parity,partial_death_enabled=enabled)
            proof='P1\treverse_observe\t1\t6\tpartial_victory_proof\t202\t202\t13\t1'
            value=read(proof)
            self.assertEqual(value,dict(type='reverse_observe',request_id='P1',lease_id=1,seq=6,event='partial_victory_proof',
                                       host_actor=202,dead_actor=202,native_event=13,native_victory=True))
            self.assertIsNone(read(proof,False))
            self.assertIsNone(read(proof,True,False))
            self.assertIsNone(read(proof[:-1]+'0'))
            header='R1\treverse_partial_reward_host\t1\t2\t7\t6\t0\t1\t1\t11\t9\t6\t180\t1\t2\t0\t123'
            rows='\nC\t0\tW\t2\nB\tI\t19\t1'
            value=read(header+rows)
            self.assertEqual(value['proof_seq'],6)
            self.assertEqual(value['character']['hp'],1)
            self.assertEqual(value['bag'],{'gold':123,'entries':[['item',19,1]]})
            self.assertIsNone(read(header+rows,False))
            death=header.replace('reverse_partial_reward_host','reverse_partial_death_finish')+'\t1\t11'+rows
            self.assertEqual(read(death)['native_common_event'],11)
            self.assertIsNone(read(death.replace('\t1\t11\n','\t1\t10\n')))
            self.assertIsNone(read(death.replace('\t1\t11\n','\n')))
    def test_exact_partial_status_and_reward_headers(self):
        data=dict(enabled=True,lease_id=1,offer_id=2,observation_seq=7,phase='settlement_required',dead_slot=1,
                  dead_actor=202,proof_seq=6,host_reward_staged=True,guest_reward_staged=True,death_staged=False,
                  bag_revision=1,character_revision=1)
        self.assertEqual(encode_reverse_partial('online',1,data).strip().split('\t'),
            ['BS2REVPART1','online','1','1','1','2','7','settlement_required','1','202','6','1','1','0','1','1'])
        self.assertEqual(len(encode_reverse_partial('offline',1,data).strip().split('\t')),16)
        result=dict(lease_id=1,offer_id=2,observation_seq=7,proof_seq=6,participant_slot=1,bag_revision=1,character_revision=1,
                    character={'template':11,'class_id':9,'level':6,'exp':180,'hp':1,'mp':2,'tp':0,'equips':[[0,'weapon',2]]},
                    bag={'gold':123,'entries':[['item',19,1]]})
        out=encode_reverse_partial_reward('online',1,result).splitlines()
        self.assertEqual(out[0].split('\t'),['BS2REVPREWARD1','online','1','1','2','7','6','1','1','1','11','9','6','180','1','2','0','123'])
        self.assertEqual(out[1:],['C\t0\tW\t2','B\tI\t19\t1'])
        self.assertEqual(len(encode_reverse_partial_reward('offline',1,result).strip().split('\t')),18)
        bad=dict(result,character=dict(result['character'],hp=2))
        with self.assertRaises(ValueError):encode_reverse_partial_reward('online',1,bad)
