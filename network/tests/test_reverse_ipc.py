import tempfile,unittest
from pathlib import Path
from reverse_ipc import *

class ReverseIPCTests(unittest.TestCase):
    def test_command_grammar_and_typed_rows(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reverse-command.tsv'
            p.write_text('O1\treverse_observe\t1\t1\tstart\t1\t51\t18\t46\t10\n',encoding='ascii')
            self.assertEqual(read_reverse_command(p),dict(type='reverse_observe',request_id='O1',lease_id=1,seq=1,event='start',troop=1,location=[51,18,46],owner_actor=10))
            p.write_text('C1\treverse_input_choose\t1\t2\t5\t7\tskill\t33\t0\n',encoding='ascii')
            self.assertEqual(read_reverse_command(p),dict(type='reverse_input_choose',request_id='C1',lease_id=1,offer_id=2,observation_seq=5,input_id=7,kind='skill',item=33,target=0))
            p.write_text('B1\treverse_offer_bag\t1\t2\t48\nB\tI\t17\t1\n',encoding='ascii')
            self.assertEqual(read_reverse_command(p)['bag'],{'gold':48,'entries':[['item',17,1]]})
            p.write_text('C2\treverse_offer\t1\t3\t0\t1\t1\t10\t9\t4\t150\t100\t3\t0\nC\t0\tW\t2\nP\t100\t10\t20\t20\t20\t20\t20\t20\nS\t1\t2\t33\nL\t33\nF\t1\t2\t1\n',encoding='ascii')
            self.assertEqual(read_reverse_command(p)['character']['equips'],[[0,'weapon',2]])
            p.write_text('X\treverse_observe\t1\t5\tjoin\t202\n',encoding='ascii')
            self.assertIsNone(read_reverse_command(p))
            p.write_bytes(b'X'*(MAX_FRAME+1));self.assertIsNone(read_reverse_command(p))
    def test_separate_headers_and_legacy_rows(self):
        status={'lease_id':1,'offer_id':2,'origin':[51,18,46],'event_id':13,'troop':1,'phase':'joined','owner_actor':10,'host_actor':202,'observation_seq':4,'bag_ready':True,'paused':False}
        h=encode_reverse_status('online',1,status).strip().split('\t')
        self.assertEqual(h,['BS2REVERSE1','online','1','1','joined','2','2','1','10','202','51','13','18','46','1','4','1','0','0','none'])
        obs={'lease_id':1,'offer_id':2,'observation':{'seq':4,'state':'active','troop':1,'result':-1,'paused':False,'location':[51,18,46],'host_actor':202,'actions':[],'stats':{'actors':[[10,0,100,100,0,0,0,0],[202,1,80,100,0,0,0,0]],'enemies':[[1,0,40,100,0,0,0,0]]}}}
        self.assertIn('BS2REVOBS1\tonline\t1\t1\t2\t4\tactive',encode_reverse_observation('online',1,obs))
        self.assertIn('P\t51\t18\t46\t202',encode_reverse_observation('online',1,obs))
        self.assertIn('BS2REVSTATS1\tonline\t1\t1\t2\t4',encode_reverse_stats('online',1,obs))
        self.assertIn('A\t202\t1\t80',encode_reverse_stats('online',1,obs))
        inp={'lease_id':1,'offer_id':2,'observation_seq':4,'input':{'id':1,'actor':202,'options':[['skill',1,[0]]],'choice':None,'paused':False}}
        self.assertIn('BS2REVINPUT1\tonline\t1\t1\t2\t4\t1\t202\twaiting',encode_reverse_input('online',1,inp))
        bag={'lease_id':1,'offer_id':2,'bag':{'gold':48,'entries':[['item',17,1]]}}
        self.assertIn('I\t17\t1',encode_reverse_bag('online',2,bag))
    def test_ready_profile_required_and_exact_rows(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reverse-command.tsv'
            profile='\\t10\\t9\\t4\\t150\\t100\\t3\\t0\\nC\\t0\\tW\\t2\\nP\\t100\\t10\\t20\\t20\\t20\\t20\\t20\\t20\\nS\\t1\\t2\\t33\\nL\\t33\\nF\\t1\\t2\\t1'
            p.write_text(('R1\treverse_ready\t1\t2\t5\t1\t202\t1'+profile+'\n').replace('\\t','\t').replace('\\n','\n'),encoding='ascii')
            result=read_reverse_command(p);self.assertEqual(result['character']['hp'],100)
            self.assertEqual(result['fidelity']['learned'],[33])
            encoded=encode_reverse_character('online',2,dict(lease_id=1,offer_id=2,character=result['character'],fidelity=result['fidelity']))
            self.assertIn('L\t33\nF\t1\t2\t1\n',encoded)
            p.write_text('R2\treverse_ready\t1\t2\t5\t1\t202\t1\n',encoding='ascii')
            self.assertIsNone(read_reverse_command(p))
            p.write_text('R3\treverse_ready\t1\t2\t5\t0\t0\t0\n',encoding='ascii')
            self.assertFalse(read_reverse_command(p)['accepted'])
