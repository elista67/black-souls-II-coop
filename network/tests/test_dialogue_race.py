import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from dialogue import Dialogue
from dialogue_ipc import encode_status
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session

def report(seq):
    return dict(seq=seq,map_id=51,active=True,background=0,position=2,face='',face_index=0,texts=['Synthetic prompt'],choices=['One','Two'])

def raw_report(seq):
    return f'BS2DIALOGUE1\t{seq}\t51\t1\t0\t2\t\t0\nT\t53796e7468657469632070726f6d7074\nC\t4f6e65\nC\t54776f\n'

def raw_decision(seq,index):
    return f'BS2DIALOGUE_DECISION1\t{seq}\t{index}\n'+raw_report(seq)

class DialogueRaceTests(unittest.TestCase):
    def test_exact_old_choice_result_survives_new_identical_choice(self):
        d=Dialogue()
        players={1:{'map_id':51}}
        d.report(1,report(1),players);d.select(1,dict(seq=1,index=1,confirmed=True))
        d.report(1,report(2),players);d.select(1,dict(seq=2,index=0,confirmed=True))
        d.report(1,dict(seq=3,map_id=51,active=False),players)
        status=encode_status('online',2,d.snapshot({1,2}))
        self.assertIn('R\t1\t1\n',status)
        self.assertIn('R\t2\t0\n',status)
        with self.assertRaises(CommandError):d.select(1,dict(seq=1,index=0,confirmed=True))
    def test_history_bounded_idempotent_and_frame_budget(self):
        import json
        from protocol import SMALL_FRAME
        d=Dialogue();players={1:{'map_id':51}}
        for seq in range(1,8):
            d.report(1,report(seq),players)
            result=dict(seq=seq,index=seq%2,confirmed=True)
            self.assertTrue(d.select(1,result))
            self.assertFalse(d.select(1,result))
        self.assertEqual([x['seq'] for x in d.recent_choices],[4,5,6,7])
        # Fill an accepted report with JSON-expensive but bounded controls.
        # Full response with max request ID and history must fit ordinary frame.
        d.report(1,dict(report(8),texts=['\x01'*540]),players)
        response=dict(d.snapshot({1,2}),request_id='x'*32)
        self.assertLessEqual(len(json.dumps(response,ensure_ascii=False,separators=(',',':')).encode('utf-8'))+1,SMALL_FRAME)
    def test_decision_payload_must_bind_exact_seq_and_valid_index(self):
        from dialogue_ipc import read_decision
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'dialogue-decision-abc-1.tsv'
            p.write_text(raw_decision(1,1),encoding='ascii')
            self.assertEqual(read_decision(p),{'report':report(1),'cursor':{'seq':1,'index':1,'confirmed':True}})
            for bad in [raw_decision(1,8),raw_decision(1,2),raw_decision(1,1).replace('BS2DIALOGUE1\t1','BS2DIALOGUE1\t2'),raw_decision(1,1).rstrip('\n')]:
                p.write_text(bad,encoding='ascii')
                self.assertIsNone(read_decision(p))

class DialogueRaceBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_fast_choices_not_overtaken_by_advanced_live_report(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'host';b=root/'guest';a.mkdir();b.mkdir()
            s=Session()
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            tasks=[]
            async def wait(predicate):
                async def poll():
                    while not predicate():await asyncio.sleep(.025)
                await asyncio.wait_for(poll(),8)
            try:
                for name,folder in [('host',a),('guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',listener.sockets[0].getsockname()[1],name,folder,ready=ready,dialogue_enabled=True)))
                    await asyncio.wait_for(ready.wait(),3)
                write_atomic(a/'position.tsv','51\t25\t61\t6\n')
                await wait(lambda:(b/'peers.tsv').exists() and '1\t51\t25\t61' in (b/'peers.tsv').read_text(encoding='ascii'))
                epoch=(a/'dialogue-session.tsv').read_text(encoding='ascii').strip()
                foreign='0'*16 if epoch!='0'*16 else 'f'*16
                stale=a/f'dialogue-decision-{foreign}-99.tsv'
                write_atomic(stale,raw_decision(99,1))
                write_atomic(a/f'dialogue-decision-{epoch}-1.tsv',raw_decision(1,1))
                write_atomic(a/f'dialogue-decision-{epoch}-2.tsv',raw_decision(2,0))
                # Same text, different native epoch, both completed in one
                # polling interval. The latest live snapshot is already closed.
                write_atomic(a/'dialogue-out.tsv','BS2DIALOGUE1\t3\t51\t0\t0\t0\t\t0\n')
                await wait(lambda:s.dialogue.seq==3)
                await wait(lambda:'R\t1\t1\n' in (b/'dialogue-in.tsv').read_text(encoding='ascii') and 'R\t2\t0\n' in (b/'dialogue-in.tsv').read_text(encoding='ascii'))
                self.assertIsNone(s.dialogue.value)
                self.assertTrue(stale.exists())
                self.assertNotEqual(s.dialogue.seq,99)
                self.assertFalse((a/f'dialogue-decision-{epoch}-1.tsv').exists())
                self.assertFalse((a/f'dialogue-decision-{epoch}-2.tsv').exists())
            finally:
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
