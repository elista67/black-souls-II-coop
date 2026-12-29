import asyncio,tempfile,unittest
from pathlib import Path
from checkpoint_repo import CheckpointRepository
from server import Session,Player

RULES={'ss.51.14.D':'bool'}
GEN='coop-20261229012345-12345678'
BAG={'gold':65,'entries':[['item',21,2]]}
CHAR={'template':10,'class_id':1,'level':12,'exp':100,'hp':20,'mp':5,'tp':0,'equips':[[0,'none',0]]}

class ReverseCheckpoint(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.repo=CheckpointRepository(Path(self.temp.name),RULES)
        self.s=Session(progress_rules=RULES,reverse_enabled=True)
        self.s.players={i:Player(i,'test','unused',object()) for i in (1,2)}
        self.s.progress.patch(0,[['ss.51.14.D',True]])
        self.s.guest_bag.seed(BAG);self.s.guest_character.seed(CHAR)
    def tearDown(self):self.temp.cleanup()
    def stage(self,revision=1,gold=65,flag=1):
        self.repo.path(GEN,'.rvdata2').write_bytes(b'local engine opaque test fixture')
        self.repo.path(GEN,'.tsv').write_text(
            f'BS2CHECKPOINT1\t{GEN}\t51\t18\t46\t201\t{revision}\n'
            f'F\tss.51.14.D\t{flag}\nG\t{gold}\nB\titem\t21\t2\n'
            'P\t10\t1\t12\t100\t20\t5\t0\nE\t0\tnone\t0\n')
    async def test_retired_checkpoint_exact_seed(self):
        self.stage()
        self.s.reverse.phase='retired'
        result=await self.s.commit_local_checkpoint(self.repo,GEN)
        fresh=Session(progress_rules=RULES)
        value=self.repo.seed(fresh.progress,GEN)
        fresh.guest_bag.seed(value['guest_bag']);fresh.guest_character.seed(value['guest_character'])
        self.assertEqual(value,result)
        self.assertTrue(fresh.progress.values['ss.51.14.D'])
        self.assertEqual(fresh.guest_bag.bag,BAG)
        self.assertEqual(fresh.guest_character.value,CHAR)
        self.assertIsNone(fresh.solo.current())
        self.assertEqual(fresh.reverse.phase,'unavailable')
    async def test_stale_rejected_no_manifest(self):
        for rev,gold,flag in ((0,65,1),(1,64,1),(1,65,0)):
            self.stage(rev,gold,flag)
            with self.assertRaisesRegex(ValueError,'stale'):await self.s.commit_local_checkpoint(self.repo,GEN)
            self.assertFalse(self.repo.path(GEN,'.json').exists())
    async def test_pending_or_active_rejected(self):
        import time
        self.stage()
        self.s.solo.record={'id':1,'phase':'active','kind':'encounter','created':time.monotonic(),
                            'map_id':51,'event_id':14,'troop':1,'origin':[51,18,46]}
        with self.assertRaisesRegex(ValueError,'not idle'):await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertFalse(self.repo.path(GEN,'.json').exists())
    async def test_unretired_import_or_held_cannot_commit(self):
        self.stage()
        for phase in ('held','settlement_required','committed','escape_committed'):
            self.s.reverse.phase=phase
            self.s.reverse.offer={'id':1}
            with self.assertRaisesRegex(ValueError,'not idle'):
                await self.s.commit_local_checkpoint(self.repo,GEN)
            self.assertFalse(self.repo.path(GEN,'.json').exists())

    async def test_exact_validation_serializes_with_server(self):
        self.stage()
        async with self.s.lock:
            task=asyncio.create_task(self.s.commit_local_checkpoint(self.repo,GEN))
            await asyncio.sleep(.01)
            self.assertFalse(task.done())
            self.s.progress.patch(1,[['ss.51.14.D',False]])
        with self.assertRaisesRegex(ValueError,'stale'):await task
        self.assertFalse(self.repo.path(GEN,'.json').exists())
    async def test_disconnected_rejected(self):
        self.stage();self.s.players[2].writer=None
        with self.assertRaisesRegex(ValueError,'not idle'):await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertFalse(self.repo.path(GEN,'.json').exists())

class ReverseCheckpointSubset(unittest.IsolatedAsyncioTestCase):
    """The active server knows visited-map keys, but a checkpoint is complete."""
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.rules={**RULES,'ss.53.15.D':'bool','v.11':'int'}
        self.repo=CheckpointRepository(Path(self.temp.name),self.rules)
        self.s=Session(progress_rules=self.rules,reverse_enabled=True)
        self.s.players={i:Player(i,'test','unused',object()) for i in (1,2)}
        self.s.progress.patch(0,[['ss.51.14.D',True]])
        self.s.guest_bag.seed(BAG);self.s.guest_character.seed(CHAR)
    def tearDown(self):self.temp.cleanup()
    def stage(self,known_flag=1,other='F\tss.53.15.D\t0\nV\tv.11\t7\n',revision=1):
        self.repo.path(GEN,'.rvdata2').write_bytes(b'local engine opaque test fixture')
        self.repo.path(GEN,'.tsv').write_text(
            f'BS2CHECKPOINT1\t{GEN}\t51\t18\t46\t201\t{revision}\n'
            f'F\tss.51.14.D\t{known_flag}\n'+other+'G\t65\nB\titem\t21\t2\n'
            'P\t10\t1\t12\t100\t20\t5\t0\nE\t0\tnone\t0\n')
    async def test_complete_metadata_extends_known_subset_without_mutating_current(self):
        self.stage()
        before=dict(self.s.progress.values);revision=self.s.progress.revision
        result=await self.s.commit_local_checkpoint(self.repo,GEN)
        full={**before,'ss.53.15.D':False,'v.11':7}
        self.assertEqual(result['world'],full)
        self.assertEqual(self.s.progress.values,before)
        self.assertEqual(self.s.progress.revision,revision)
        self.assertEqual(self.s.guest_bag.bag,BAG)
        self.assertEqual(self.s.guest_character.value,CHAR)
        fresh=Session(progress_rules=self.rules,reverse_enabled=True)
        self.repo.seed(fresh.progress,GEN)
        self.assertEqual(fresh.progress.values,full)
    async def test_known_value_or_revision_mismatch_rejected(self):
        for flag,revision in ((0,1),(1,0)):
            self.stage(known_flag=flag,revision=revision)
            with self.assertRaisesRegex(ValueError,'stale'):
                await self.s.commit_local_checkpoint(self.repo,GEN)
            self.assertFalse(self.repo.path(GEN,'.json').exists())
    async def test_missing_and_unexpected_schema_keys_rejected(self):
        for rows,reason in (('F\tss.53.15.D\t0\n','incomplete'),
                            ('F\tss.53.15.D\t0\nV\tv.11\t7\nF\tss.99.99.D\t0\n','unexpected')):
            self.stage(other=rows)
            with self.assertRaisesRegex(ValueError,reason):
                await self.s.commit_local_checkpoint(self.repo,GEN)
            self.assertFalse(self.repo.path(GEN,'.json').exists())
    async def test_foreign_repository_schema_rejected(self):
        self.repo=CheckpointRepository(Path(self.temp.name),{**self.rules,'ss.99.99.D':'bool'})
        self.stage(other='F\tss.53.15.D\t0\nV\tv.11\t7\nF\tss.99.99.D\t0\n')
        with self.assertRaisesRegex(ValueError,'schema'):
            await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertFalse(self.repo.path(GEN,'.json').exists())

class ReverseCheckpointBridge(unittest.IsolatedAsyncioTestCase):
    async def test_writer_idle_and_staged_active_rejected_not_deferred(self):
        import time
        from bridge import run_bridge,write_atomic
        from client import Client
        from protocol import MAX_FRAME
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ipc=root/'ipc';ipc.mkdir()
            repo=CheckpointRepository(root/'repo',RULES)
            s=Session(progress_rules=RULES,reverse_enabled=True)
            s.progress.patch(0,[['ss.51.14.D',True]])
            s.guest_bag.seed(BAG);s.guest_character.seed(CHAR)
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1]
            ready=asyncio.Event();guest=Client()
            task=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',ipc,ready=ready,
                    reverse_enabled=True,checkpoint_repo=repo,checkpoint_commit=s.commit_local_checkpoint))
            writer=ipc/'checkpoint-writer.tsv';result=ipc/'checkpoint-result.tsv'
            async def waittext(path,predicate):
                for _ in range(100):
                    if path.exists() and predicate(path.read_text()):return path.read_text()
                    await asyncio.sleep(.05)
                self.fail('checkpoint bridge status timeout')
            try:
                await asyncio.wait_for(ready.wait(),3)
                await guest.connect('127.0.0.1',port,'Guest')
                await waittext(writer,lambda v:v=='BS2CHECKPOINTWRITER1\tidle\n')
                async with s.lock:
                    s.solo.record={'id':1,'phase':'active','kind':'encounter','created':time.monotonic(),
                                   'map_id':51,'event_id':13,'troop':1,'origin':[51,18,46]}
                repo.path(GEN,'.rvdata2').write_bytes(b'local engine opaque test fixture')
                write_atomic(repo.path(GEN,'.tsv'),
                    f'BS2CHECKPOINT1\t{GEN}\t51\t18\t46\t201\t1\n'
                    'F\tss.51.14.D\t1\nG\t65\nB\titem\t21\t2\n'
                    'P\t10\t1\t12\t100\t20\t5\t0\nE\t0\tnone\t0\n')
                await waittext(result,lambda v:v.startswith(GEN+'\trejected\t'))
                self.assertFalse(repo.path(GEN,'.json').exists())
                async with s.lock:s.solo.record=None
                await asyncio.sleep(.8)
                self.assertFalse(repo.path(GEN,'.json').exists(),'rejected stage must never defer into retirement')
                nextgen='coop-20261229012346-12345678'
                repo.path(nextgen,'.rvdata2').write_bytes(b'local engine opaque new fixture')
                write_atomic(repo.path(nextgen,'.tsv'),repo.path(GEN,'.tsv').read_text().replace(GEN,nextgen))
                await waittext(result,lambda v:v.startswith(nextgen+'\tcommitted\n'))
                self.assertEqual(repo.latest()['generation'],nextgen)
            finally:
                task.cancel();await asyncio.gather(task,return_exceptions=True)
                await guest.close();listener.close();await listener.wait_closed();await s.close()
