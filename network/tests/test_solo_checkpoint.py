
"""Manual host-only checkpoint and authenticated reconnect regression."""
import asyncio
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from bridge import run_bridge, write_atomic
from checkpoint_repo import CheckpointRepository
from client import Client
from gameplay import CommandError
from protocol import MAX_FRAME, ProtocolError
from server import Player, Session

RULES={'ss.51.14.D':'bool','v.11':'int'}
GEN='coop-20261230232000-12345678'
BAD='coop-20261230232001-12345678'
NEXT='coop-20261230232002-12345678'
BAG={'gold':65,'entries':[['item',21,2]]}
CHAR={'template':10,'class_id':1,'level':12,'exp':100,'hp':20,'mp':5,'tp':0,'equips':[[0,'none',0]]}
POS={'map_id':51,'x':18,'y':46,'direction':2,'seq':1}

def stage(repo,gen=GEN,revision=1,flag=1,gold=65,hp=20):
    repo.path(gen,'.rvdata2').write_bytes(b'local opaque test checkpoint only')
    write_atomic(repo.path(gen,'.tsv'),
        f'BS2CHECKPOINT1\t{gen}\t51\t18\t46\t201\t{revision}\n'
        f'F\tss.51.14.D\t{flag}\nV\tv.11\t7\nG\t{gold}\nB\titem\t21\t2\n'
        f'P\t10\t1\t12\t100\t{hp}\t5\t0\nE\t0\tnone\t0\n')

class ManualSoloCommit(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.repo=CheckpointRepository(Path(self.temp.name),RULES)
        self.s=Session(progress_rules=RULES,solo_checkpoint_enabled=True)
        self.s.players={1:Player(1,'host','unused',object(),dict(POS)),
                        2:Player(2,'guest','reserved',None,dict(POS))}
        self.s.progress.patch(0,[['ss.51.14.D',True]])
        self.s.guest_bag.seed(BAG);self.s.guest_character.seed(CHAR)
        stage(self.repo)

    def tearDown(self):self.temp.cleanup()

    async def rejected(self):
        self.assertFalse(self.s.checkpoint_solo_ready())
        with self.assertRaisesRegex(ValueError,'not idle'):
            await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertFalse(self.repo.path(GEN,'.json').exists())

    async def test_reserved_guest_exact_commit_and_reseed(self):
        self.assertFalse(self.s.checkpoint_session_idle())
        self.assertFalse(self.s.autosave_ready())
        self.assertTrue(self.s.checkpoint_solo_ready())
        q={'type':'checkpoint_solo_ready','request_id':'q'}
        self.assertEqual(self.s.world_query(q,1),{'type':'checkpoint_solo_ready','ready':True})
        with self.assertRaises(CommandError):self.s.world_query(q,2)
        with self.assertRaises(CommandError):self.s.world_query(dict(q,extra=1),1)
        value=await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertEqual(value,self.repo.load(GEN))
        fresh=Session(progress_rules=RULES)
        checkpoint=self.repo.seed(fresh.progress,GEN)
        fresh.guest_bag.seed(checkpoint['guest_bag']);fresh.guest_character.seed(checkpoint['guest_character'])
        self.assertEqual(fresh.progress.values,{'ss.51.14.D':True,'v.11':7})
        self.assertEqual(fresh.guest_bag.bag,BAG);self.assertEqual(fresh.guest_character.value,CHAR)
        self.assertEqual(self.s.guest_bag.revision,1);self.assertEqual(self.s.guest_character.revision,1)

    async def test_reject_default_off_unknown_guest_stale_position_dead_missing_state_autosave(self):
        mutations=[
            (self.s,'solo_checkpoint_enabled',False),
            (self.s,'autosave_enabled',True),
            (self.s,'players',{1:self.s.players[1]}),
            (self.s.players[1],'position_confirmed',False),
            (self.s.players[1],'pos',None),
            (self.s.players[1],'writer',None),
            (self.s.guest_bag,'bag',None),
            (self.s.guest_character,'value',None),
            (self.s.guest_character,'value',dict(CHAR,hp=0))]
        for obj,key,bad in mutations:
            original=getattr(obj,key);setattr(obj,key,bad)
            try:
                with self.subTest(key=key):await self.rejected()
            finally:setattr(obj,key,original)

    async def test_reject_unresolved_leases_interactions_and_battles(self):
        mutations=[
            (self.s.observed_battle,'state','active'),
            (self.s.battle_input,'pending',{}),
            (self.s.dialogue,'value',{}),
            (self.s.event_intents,'pending',{'id':1,'created':time.monotonic()}),
            (self.s.guest_character,'equip_request',{'id':1,'created':time.monotonic()}),
            (self.s.solo,'record',{'id':1,'kind':'encounter','phase':'active','created':time.monotonic()})]
        for obj,key,bad in mutations:
            original=getattr(obj,key);setattr(obj,key,bad)
            try:
                with self.subTest(key=key):await self.rejected()
            finally:setattr(obj,key,original)
        self.s.reverse_enabled=True;self.s.reverse.phase='held';self.s.reverse.offer={'id':1}
        await self.rejected()

    async def test_rejoin_before_native_position_cannot_use_old_witness(self):
        self.assertTrue(self.s.checkpoint_solo_ready())
        # Deterministic join race: same reserved guest reattaches but its
        # first actual native position has not been published yet.
        self.s.players[2].writer=object()
        self.s.players[2].position_confirmed=False
        self.assertFalse(self.s.checkpoint_solo_ready())
        self.assertFalse(self.s.checkpoint_session_idle())
        with self.assertRaisesRegex(ValueError,'not idle'):
            await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertFalse(self.repo.path(GEN,'.json').exists())

    async def test_server_rechecks_revision_and_guest_data_after_witness(self):
        for kwargs in ({'revision':0},{'flag':0},{'gold':64},{'hp':19}):
            stage(self.repo,**kwargs)
            with self.assertRaisesRegex(ValueError,'stale'):
                await self.s.commit_local_checkpoint(self.repo,GEN)
            self.assertFalse(self.repo.path(GEN,'.json').exists())
        stage(self.repo)
        self.assertTrue(self.s.checkpoint_solo_ready())
        async with self.s.lock:
            task=asyncio.create_task(self.s.commit_local_checkpoint(self.repo,GEN))
            await asyncio.sleep(.01)
            self.assertFalse(task.done())
            self.s.progress.patch(1,[['ss.51.14.D',False]])
        with self.assertRaisesRegex(ValueError,'stale'):await task
        self.assertFalse(self.repo.path(GEN,'.json').exists())

class BridgeSoloReconnect(unittest.IsolatedAsyncioTestCase):
    async def test_host_progress_checkpoint_and_guest_rejoin_no_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ipc=root/'host';ipc.mkdir()
            repo=CheckpointRepository(root/'repo',RULES)
            session=Session(progress_rules=RULES,solo_checkpoint_enabled=True)
            server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=server.sockets[0].getsockname()[1]
            ready=asyncio.Event();guest=Client();rejoined=Client()
            witness=ipc/'checkpoint-solo-ready.tsv';receipt=ipc/'checkpoint-result.tsv'
            # A pre-existing uncommitted stage from an earlier process may
            # never be silently promoted by a new bridge once ready.
            stage(repo,BAD)
            task=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',ipc,ready=ready,
                    progress_enabled=True,checkpoint_repo=repo,checkpoint_commit=session.commit_local_checkpoint,
                    solo_checkpoint_enabled=True,expected_slot=1,resume_token_file=root/'host-token.txt'))
            async def waittext(path,predicate):
                for _ in range(120):
                    if task.done():task.result()
                    try:
                        value=path.read_text()
                        if predicate(value):return value
                    except OSError:pass
                    await asyncio.sleep(.05)
                self.fail(f'timeout waiting for {path.name}')
            try:
                await asyncio.wait_for(ready.wait(),3)
                await waittext(witness,lambda t:t.endswith('\tbusy\n'))
                write_atomic(ipc/'position.tsv','51\t18\t46\t2\n')
                await guest.connect('127.0.0.1',port,'Guest',expected_slot=2)
                await guest.move(51,19,46,2)
                self.assertEqual((await guest.world_request('guest_bag_offer',bag=BAG))['type'],'command_result')
                self.assertEqual((await guest.world_request('guest_character_offer',character=CHAR))['type'],'command_result')
                token=guest.token
                await guest.close()
                await waittext(witness,lambda t:t=='BS2SOLOCHECKPOINT1\tready\n')
                self.assertEqual(session.online(),{1})
                write_atomic(ipc/'progress-patch.tsv','p1\t0\nss.51.14.D\t1\n')
                await waittext(ipc/'progress.tsv',lambda t:t.endswith('F\tss.51.14.D\t1\n'))
                self.assertEqual(session.progress.revision,1)
                stage(repo)
                await waittext(receipt,lambda t:t==GEN+'\tcommitted\n')
                self.assertFalse(repo.path(BAD,'.json').exists())
                self.assertEqual(repo.load(GEN)['world']['ss.51.14.D'],True)
                self.assertEqual(repo.load(GEN)['guest_bag'],BAG)
                # Rejoin same reserved role with authoritative state.
                await rejoined.connect('127.0.0.1',port,'ignored',resume=token,expected_slot=2)
                await waittext(witness,lambda t:t=='BS2SOLOCHECKPOINT1\tbusy\n')
                revision,values=await rejoined.fetch_progress()
                self.assertEqual((revision,values),(1,{'ss.51.14.D':True}))
                self.assertEqual((await rejoined.world_request('guest_bag_status'))['bag'],BAG)
                self.assertEqual((await rejoined.world_request('guest_character_status'))['character'],CHAR)
                with self.assertRaisesRegex(ProtocolError,'already initialized'):
                    await rejoined.world_request('guest_bag_offer',bag=BAG)
                with self.assertRaisesRegex(ProtocolError,'already initialized'):
                    await rejoined.world_request('guest_character_offer',character=CHAR)
                self.assertEqual(session.guest_bag.revision,1);self.assertEqual(session.guest_character.revision,1)
                self.assertEqual(session.progress.revision,1)
            finally:
                task.cancel();await asyncio.gather(task,return_exceptions=True)
                await guest.close();await rejoined.close()
                server.close();await server.wait_closed();await session.close()

if __name__=='__main__':unittest.main()
