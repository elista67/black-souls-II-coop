"""Cross-feature gate for role-bound resume + rendering fence + parity."""
import asyncio
import unittest
from client import Client
from connection_errors import ConnectionFailure
from connection_diagnostics import public_parity_codes
from portable_session import session_build_id
from protocol import MAX_FRAME
from server import Session

class IntegratedNetwork(unittest.IsolatedAsyncioTestCase):
    async def test_exact_role_guard_before_rejoin_render_fence(self):
        session=Session('synthetic-password')
        listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        host,guest,wrong,resumed=Client(),Client(),Client(),Client()
        async def watch(predicate):
            async def poll():
                while not predicate():await asyncio.sleep(.025)
            await asyncio.wait_for(poll(),3)
        async def next_snapshot(predicate):
            async def poll():
                while True:
                    m=await host.next_message()
                    if m['type']=='snapshot' and predicate(m):return m
            return await asyncio.wait_for(poll(),3)
        try:
            await host.connect('127.0.0.1',port,'Host','synthetic-password',expected_slot=1)
            await guest.connect('127.0.0.1',port,'Guest','synthetic-password',expected_slot=2)
            await host.move(51,22,33,2);await guest.move(51,24,33,4)
            await watch(lambda:session.players[1].pos and session.players[2].pos)
            token=guest.token;position=session.players[2].pos.copy()
            await guest.close()
            await next_snapshot(lambda m:len(m['players'])==2 and not m['players'][1]['online'])
            revision=session.revision
            self.assertTrue(session.players[2].position_confirmed)
            with self.assertRaises(ConnectionFailure) as refused:
                await wrong.connect('127.0.0.1',port,'Guest','synthetic-password',resume=token,expected_slot=1)
            self.assertEqual(refused.exception.code,'game-role-mismatch')
            self.assertEqual(session.revision,revision)
            self.assertTrue(session.players[2].position_confirmed)
            self.assertEqual(session.players[2].pos,position)
            self.assertEqual(session.online(),{1})
            await resumed.connect('127.0.0.1',port,'Guest','synthetic-password',resume=token,expected_slot=2)
            m=await next_snapshot(lambda m:m['players'][1]['online'])
            self.assertFalse(m['players'][1]['position_ready'])
            self.assertEqual(m['players'][1]['position'],position)
            self.assertEqual(host.visible_peers(51),[])
            self.assertFalse(session.map_signals.same_map(1,session.players))
            self.assertEqual(resumed.seq,position['seq']+1)
            await resumed.move(51,24,33,4)
            await next_snapshot(lambda m:m['players'][1]['position']['seq']==resumed.seq-1)
            self.assertEqual(host.visible_peers(51)[0]['id'],2)
            self.assertTrue(session.map_signals.same_map(1,session.players))
        finally:
            for c in (host,guest,wrong,resumed):await c.close()
            listener.close();await listener.wait_closed();await session.close()

    async def test_actual_integrated_public_layout_has_common_parity(self):
        normal=public_parity_codes(False);reverse=public_parity_codes(True)
        self.assertIsNotNone(normal);self.assertIsNotNone(reverse)
        self.assertEqual(normal.session,session_build_id(False)[:16])
        self.assertEqual(reverse.session,session_build_id(True)[:16])
        self.assertNotEqual(normal.session,reverse.session)
        self.assertEqual(normal.package,reverse.package)

    async def test_native_probe_transfer_guard_keeps_real_engine_globals(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[2]
        for role in ('host','guest'):
            source=(root/role/'Mods'/'bs2_coop_probe'/'main.rb').read_text(encoding='utf-8')
            self.assertIn('return if $game_player.transfer?',source)
            self.assertIn('row = [$game_map.map_id, $game_player.x, $game_player.y, $game_player.direction]',source)
            self.assertIn('return if row == @last && @ticks%30!=1',source)
            self.assertNotIn('return if .transfer?',source);self.assertNotIn('row = [.map_id',source)

if __name__=='__main__':unittest.main()
