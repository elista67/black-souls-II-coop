"""Reconnect must not authorize new spatial actions from retained coordinates.
Existing native battle/transaction terminal proofs remain available.
"""
import asyncio,unittest
from client import Client
from gameplay import CommandError,ENCOUNTER
from protocol import MAX_FRAME,ProtocolError
from server import Session,Player
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES
import test_solo_battle as solo_base
import test_reverse_battle as reverse_base
import test_reverse_owner_departed as owner_base

class FreshPositionTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES)
        self.h=Player(1,'Host','host',object(),dict(map_id=51,x=22,y=33,direction=2,seq=8))
        self.g=Player(2,'Guest','guest',object(),dict(map_id=51,x=24,y=33,direction=4,seq=9))
        self.s.players={1:self.h,2:self.g}
        self.event=dict(map_id=51,event_id=13,x=24,y=33)
        self.dialogue=dict(type='dialogue_report',seq=1,map_id=51,active=True,
                           background=0,position=2,face='',face_index=0,texts=['Test'],choices=['Yes'])

    def cmd(self,player,type_,**fields):
        return self.s.command(player,dict(type=type_,**fields))

    def test_new_events_require_confirmed_current_positions_but_cancel_allowed(self):
        self.h.position_confirmed=False
        for kind,fields in (('event_report',self.event),('event_report_batch',dict(map_id=51,targets=[[13,24,33]]))):
            with self.assertRaises(CommandError):self.cmd(self.h,kind,**fields)
        self.assertEqual(self.s.event_intents.targets,{})
        self.assertEqual(self.s.snapshot()['players'][0]['position'],self.h.pos)
        self.h.position_confirmed=True
        self.cmd(self.h,'event_report',**self.event)
        self.g.position_confirmed=False
        # The confirmed host may still report its own current map.
        self.cmd(self.h,'event_report',**self.event)
        with self.assertRaises(CommandError):self.cmd(self.g,'event_request',map_id=51,event_id=13)
        self.assertIsNone(self.s.event_intents.pending)
        self.g.position_confirmed=True
        self.cmd(self.g,'event_request',map_id=51,event_id=13)
        self.g.position_confirmed=False
        with self.assertRaises(CommandError):self.cmd(self.h,'event_resolve',intent_id=1,accepted=True)
        self.assertIsNotNone(self.s.event_intents.pending)
        self.assertTrue(self.cmd(self.h,'event_resolve',intent_id=1,accepted=False))
        self.assertIsNone(self.s.event_intents.pending)
        self.g.position_confirmed=True
        self.cmd(self.g,'event_request',map_id=51,event_id=13)
        self.h.position_confirmed=False
        with self.assertRaises(CommandError):self.cmd(self.h,'event_resolve',intent_id=2,accepted=True)
        self.h.position_confirmed=True
        self.assertTrue(self.cmd(self.h,'event_resolve',intent_id=2,accepted=True))

    def test_new_dialogue_rejects_stale_host_but_existing_close_and_decision_preserved(self):
        self.h.position_confirmed=False
        with self.assertRaises(CommandError):self.s.command(self.h,self.dialogue)
        self.assertEqual(self.s.dialogue.seq,0)
        self.h.position_confirmed=True
        self.s.command(self.h,self.dialogue)
        self.h.position_confirmed=False
        self.assertIsNone(self.s.world_query({'type':'dialogue_status'},2)['dialogue'])
        with self.assertRaises(CommandError):self.s.command(self.h,dict(self.dialogue,seq=2))
        # Already-held choice resolution and a same-map close are not new
        # spatial actions; they must still settle with an unconfirmed pose.
        self.assertTrue(self.cmd(self.h,'dialogue_cursor',seq=1,index=0,confirmed=True))
        self.assertEqual(self.s.world_query({'type':'dialogue_status'},2)['last_choice'],{'seq':1,'index':0})
        self.assertTrue(self.cmd(self.h,'dialogue_report',seq=2,map_id=51,active=False))
        self.assertIsNone(self.s.dialogue.value)
        self.h.position_confirmed=True
        self.assertTrue(self.s.command(self.h,dict(self.dialogue,seq=3)))

    def test_prototype_battle_requires_both_confirmed_but_native_observation_not_globally_gated(self):
        for player in (self.h,self.g):
            player.position_confirmed=False
            with self.assertRaises(CommandError):self.cmd(self.h,'battle_start',encounter=ENCOUNTER)
            self.assertIsNone(self.s.battle)
            player.position_confirmed=True
        self.assertTrue(self.cmd(self.h,'battle_start',encounter=ENCOUNTER))
        # The original native authoritative observe stream is not blocked by
        # a blanket network-position gate; no new prototype encounter here.
        self.g.position_confirmed=False
        self.assertTrue(self.cmd(self.h,'battle_observe',seq=1,event='start',troop=1,location=[51,22,33],guest_actor=0))

    def test_solo_request_approval_requires_confirmed_positions_terminal_does_not(self):
        for missing_slot in (1,2):
            f=solo_base.SoloBattleTests();f.setUp()
            p=f.s.players[missing_slot];p.position_confirmed=False
            with self.assertRaises(CommandError):f.s.command(f.b,f.req)
            self.assertIsNone(f.s.solo.current())
            p.position_confirmed=True
            f.s.command(f.b,f.req)
            p.position_confirmed=False
            # Revalidation of an already-requested, not-yet-active lease
            # cancels cleanly instead of creating a stale encounter.
            f.s.command(f.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
            self.assertIsNone(f.s.solo.current())
            self.assertEqual(f.s.solo.last_result['outcome'],'cancelled')
        f=solo_base.SoloBattleTests();f.setUp();f.active()
        for p in (f.a,f.b):p.position_confirmed=False
        f.finish()
        self.assertTrue(f.s.progress.values['ss.51.13.D'])
        f.s.command(f.a,dict(type='solo_ack',lease_id=1))
        self.assertFalse(f.s.solo.locked())

    def test_reverse_new_host_offer_escrow_permit_need_current_host_proximity(self):
        f=reverse_base.ReverseBattleTests();f.setUp();f.start();f.a.pos['y']=41
        f.a.position_confirmed=False
        with self.assertRaises(CommandError):f.offer()
        self.assertEqual(f.status()['phase'],'watching')
        f.a.position_confirmed=True
        f.offer()
        f.a.position_confirmed=False
        with self.assertRaises(CommandError):f.cmd(f.a,'reverse_offer_bag',offer_id=1,bag=f.hbag)
        f.a.position_confirmed=True
        f.cmd(f.a,'reverse_offer_bag',offer_id=1,bag=f.hbag)
        f.a.position_confirmed=False
        with self.assertRaises(CommandError):f.ready()
        self.assertEqual(f.status()['phase'],'escrowed')
        # A denial is an existing escrow release, not a new spatial action.
        f.ready(accepted=False,host_actor=0)
        self.assertEqual(f.status()['phase'],'watching')

    def test_new_reverse_owner_escape_and_rejoin_require_fresh_guest_but_reserved_reply_remains(self):
        f=owner_base.ReverseOwnerDepartureTests();f.setUp();f.joined()
        f.f.b.position_confirmed=False
        with self.assertRaises(CommandError):f.intent()
        self.assertEqual(f.status()['phase'],'joined')
        f.f.b.position_confirmed=True;f.intent()
        value=f.report(False)
        f.f.b.position_confirmed=False
        # Already-issued reservation, exact native failed roll result.
        f.f.cmd(f.f.b,'reverse_owner_escape_report',**value)
        self.assertEqual(f.status()['phase'],'joined')
        f.setUp();f.depart();f.move(51,24,46,2);f.move(51,23,46,3)
        f.f.b.position_confirmed=False
        with self.assertRaises(CommandError):f.prepare()
        self.assertEqual(f.status()['phase'],'owner_departed')
        f.f.b.position_confirmed=True;f.prepare()
        value=f.applied();f.f.b.position_confirmed=False
        f.f.cmd(f.f.b,'reverse_owner_rejoin_applied',**value)
        self.assertEqual(f.status()['phase'],'joined')

    def test_reverse_terminal_commit_import_ack_remains_on_reconnect_without_new_map(self):
        f=reverse_base.ReverseBattleTests();f.setUp();f.victory();f.part(2)
        f.a.writer=None;f.s._disconnect_state(1)
        self.assertEqual(f.status()['phase'],'settlement_required')
        f.a.writer=object();f.a.position_confirmed=False
        f.part(1);f.ack(f.b)
        f.b.writer=None;f.s._disconnect_state(2)
        self.assertEqual(f.status()['phase'],'committed')
        f.b.writer=object();f.b.position_confirmed=False
        f.ack(f.a)
        self.assertEqual(f.status()['phase'],'retired')
        self.assertEqual(f.s.progress.revision,1)
        self.assertEqual(f.s.guest_bag.revision,2)
        self.assertFalse(f.ack(f.a));self.assertFalse(f.ack(f.b))

class RealReconnectSpatialTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_authenticated_reconnect_must_publish_position_before_new_event(self):
        s=Session('synthetic-password',event_rules={(51,13)})
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        host,guest,resumed=Client(),Client(),Client()
        async def until(predicate):
            async def poll():
                while not predicate():await asyncio.sleep(.02)
            await asyncio.wait_for(poll(),3)
        try:
            await host.connect('127.0.0.1',port,'Host','synthetic-password',expected_slot=1)
            await guest.connect('127.0.0.1',port,'Guest','synthetic-password',expected_slot=2)
            await host.move(51,22,33,2);await guest.move(51,24,33,4)
            await host.world_request('world_info');await guest.world_request('world_info')
            await host.world_request('event_report',map_id=51,event_id=13,x=24,y=33)
            await guest.world_request('event_request',map_id=51,event_id=13)
            token=guest.token
            await guest.close()
            await until(lambda:s.online()=={1})
            await resumed.connect('127.0.0.1',port,'Guest','synthetic-password',expected_slot=2,resume=token)
            self.assertEqual(s.online(),{1,2})
            self.assertFalse(s.players[2].position_confirmed)
            self.assertEqual(s.players[2].pos['x'],24)
            with self.assertRaises(ProtocolError):await host.world_request('event_resolve',intent_id=1,accepted=True)
            await host.world_request('event_resolve',intent_id=1,accepted=False)
            with self.assertRaises(ProtocolError):await resumed.world_request('event_request',map_id=51,event_id=13)
            self.assertIsNone(s.event_intents.pending)
            # Same coordinates, new sequence; explicit live confirmation is enough.
            await resumed.move(51,24,33,4)
            await resumed.world_request('world_info')
            self.assertTrue(s.players[2].position_confirmed)
            await resumed.world_request('event_request',map_id=51,event_id=13)
            await host.world_request('event_resolve',intent_id=2,accepted=True)
            self.assertIsNone(s.event_intents.pending)
        finally:
            for c in (host,guest,resumed):await c.close()
            listener.close();await listener.wait_closed();await s.close()

if __name__=='__main__':unittest.main()
