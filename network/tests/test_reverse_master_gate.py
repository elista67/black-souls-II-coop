import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from client import Client
from gameplay import CommandError
from protocol import MAX_FRAME,ProtocolError
from reverse_battle import REVERSE_COMMANDS,REVERSE_QUERIES
from server import Session,Player
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES

class ReverseMasterGateTests(unittest.TestCase):
    def test_explicit_master_gate_and_optional_dependencies(self):
        s=Session()
        self.assertFalse(s.reverse_enabled)
        for option in ('reverse_parity','reverse_partial_death','reverse_owner_escape','reverse_strict_skill','reverse_item1','reverse_owner_terminal'):
            with self.assertRaises(ValueError):Session(**{option:True})
        with self.assertRaises(ValueError):Session(reverse_enabled=1)
        self.assertTrue(Session(reverse_enabled=True).reverse_enabled)
        self.assertTrue(Session(reverse_enabled=True,reverse_parity=True,reverse_partial_death=True,
                                reverse_owner_escape=True,reverse_strict_skill=True,reverse_item1=True,
                                reverse_owner_terminal=True).reverse.owner_terminal_enabled)
        p=Player(2,'Guest','local',object())
        for kind in REVERSE_COMMANDS:
            with self.subTest(kind=kind),self.assertRaisesRegex(CommandError,'reverse lane disabled'):
                s.command(p,{'type':kind})
        for kind in REVERSE_QUERIES:
            with self.subTest(kind=kind),self.assertRaisesRegex(CommandError,'reverse lane disabled'):
                s.world_query({'type':kind},slot=2)

class ReverseMasterGateSocketTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_socket_default_cannot_activate_reverse_even_with_valid_solo(self):
        s=Session(progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES)
        s.guest_bag.seed({'gold':100,'entries':[]})
        char={'template':10,'class_id':9,'level':4,'exp':150,'hp':100,'mp':3,'tp':0,'equips':[[0,'weapon',2]]}
        s.guest_character.seed(char)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1];a=Client();b=Client()
        try:
            await a.connect('127.0.0.1',port,'Host');await b.connect('127.0.0.1',port,'Guest')
            await a.move(51,18,40,2);await b.move(51,18,46,2)
            await a.world_request('world_info');await b.world_request('world_info')
            await b.world_request('solo_request',map_id=51,event_id=13,troop=1,bag_revision=1,character_revision=1)
            await a.world_request('solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1)
            self.assertEqual(s.solo.current()['phase'],'active')
            for kind,fields in (('reverse_status',{}),('reverse_observe',dict(lease_id=1,seq=1,event='start',troop=1,location=[51,18,46],owner_actor=10))):
                with self.assertRaisesRegex(ProtocolError,'reverse lane disabled'):await b.world_request(kind,**fields)
            self.assertEqual(s.reverse.phase,'unavailable')
            self.assertFalse(s.reverse.host_locked(s));self.assertFalse(s.reverse.settlement_locked(s))
            await b.world_request('solo_finish',lease_id=1,result=0,bag={'gold':150,'entries':[]},character=char)
            await a.world_request('solo_ack',lease_id=1)
            self.assertIsNone(s.solo.current());self.assertEqual(s.progress.revision,1)
        finally:
            await a.close();await b.close();listener.close();await listener.wait_closed();await s.close()
    async def test_default_bridge_never_starts_reverse_file_loop(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);s=Session();listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1];ready=asyncio.Event()
            write_atomic(folder/'reverse-command.tsv','OLD\treverse_observe\t1\t1\tstart\t1\t51\t18\t46\t10\n')
            task=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',folder,ready=ready))
            try:
                await asyncio.wait_for(ready.wait(),5);await asyncio.sleep(.5)
                self.assertFalse((folder/'reverse-status.tsv').exists())
                self.assertFalse((folder/'reverse-receipt.tsv').exists())
                self.assertTrue((folder/'reverse-command.tsv').read_text().startswith('OLD'))
                self.assertEqual(s.reverse.phase,'unavailable')
            finally:
                task.cancel();await asyncio.gather(task,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
