"""Local loopback regression: dead transports cannot reserve an ONLINE slot forever."""
import asyncio
import tempfile
import unittest
from contextlib import suppress
from pathlib import Path
from unittest.mock import patch

import bridge
import server
from client import Client
from protocol import MAX_FRAME, ProtocolError, receive, send


async def until(predicate, timeout=2):
    async def poll():
        while not predicate():
            await asyncio.sleep(.02)
    await asyncio.wait_for(poll(), timeout)


async def close_listener(listener, session):
    listener.close()
    await listener.wait_closed()
    await session.close()


class LivenessTests(unittest.IsolatedAsyncioTestCase):
    async def test_silent_established_socket_releases_online_slot_but_preserves_resume(self):
        with patch.object(server, 'ESTABLISHED_IDLE_TIMEOUT', .8, create=True):
            session=server.Session('synthetic-password')
            listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1]
            host,guest,rejoined=Client(),Client(),Client()
            keepalive=None
            try:
                await host.connect('127.0.0.1',port,'Host','synthetic-password')
                await guest.connect('127.0.0.1',port,'Guest','synthetic-password')
                await guest.move(7,8,9,6)
                await until(lambda:session.players[2].pos is not None)
                token=guest.token
                original=session.players[2].pos.copy()
                # Host stays active. Guest deliberately sends nothing further but
                # leaves the TCP connection open, reproducing a half-open peer.
                async def pulse():
                    while True:
                        await send(host.writer,{'type':'ping'})
                        await asyncio.sleep(.1)
                keepalive=asyncio.create_task(pulse())
                await until(lambda:session.players[2].writer is None)
                self.assertEqual(session.online(),{1})
                self.assertEqual(session.players[2].pos,original)
                self.assertEqual(session.players[2].token,token)
                with self.assertRaisesRegex(ProtocolError,'session full'):
                    await rejoined.connect('127.0.0.1',port,'Fresh','synthetic-password')
                await rejoined.connect('127.0.0.1',port,'Ignored','synthetic-password',resume=token)
                self.assertEqual((rejoined.id,rejoined.seq),(2,1))
                await rejoined.move(7,10,9,6)
                await until(lambda:session.players[2].pos['x']==10)
                self.assertEqual(session.players[2].pos['seq'],1)
            finally:
                if keepalive:
                    keepalive.cancel()
                    await asyncio.gather(keepalive,return_exceptions=True)
                for client in (host,guest,rejoined):await client.close()
                await close_listener(listener,session)

    async def test_bridge_does_not_refresh_online_forever_when_server_never_answers_ping(self):
        stopped=asyncio.Event()
        session=server.Session()
        async def unresponsive(reader,writer):
            try:
                self.assertEqual((await receive(reader))['type'],'hello')
                await send(writer,{'type':'welcome','id':1,'resume':'f'*24,'next_seq':0})
                await send(writer,session.snapshot())
                # Consume actual traffic but never answer. TCP remains open.
                while await receive(reader) is not None:pass
            except (OSError,ProtocolError):pass
            finally:
                writer.close()
                with suppress(OSError):await writer.wait_closed()
                stopped.set()
        listener=await asyncio.start_server(unresponsive,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        task=None
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);ready=asyncio.Event();out=folder/'peers.tsv'
            with patch.object(bridge,'HEARTBEAT_INTERVAL',.1,create=True),patch.object(bridge,'HEARTBEAT_TIMEOUT',.6,create=True):
                try:
                    task=asyncio.create_task(bridge.run_bridge('127.0.0.1',port,'Silent',folder,ready=ready,resume_token_file=folder/'synthetic-token.txt'))
                    await asyncio.wait_for(ready.wait(),1)
                    await until(lambda:out.exists() and 'BS2COOP1\tonline\t1\t' in out.read_text())
                    with self.assertRaisesRegex(ProtocolError,'connection heartbeat timed out'):
                        await asyncio.wait_for(asyncio.shield(task),2)
                    self.assertTrue(out.read_text().startswith('BS2COOP1\toffline\t1\t'))
                    self.assertEqual((folder/'hud-peer.tsv').read_text(),'BS2HUD1\toffline\t1\n')
                    self.assertEqual((folder/'signals.tsv').read_text(),'BS2SIGNAL1\toffline\t1\n')
                    await asyncio.wait_for(stopped.wait(),1)
                finally:
                    if task:
                        task.cancel();await asyncio.gather(task,return_exceptions=True)
                    listener.close();await listener.wait_closed()

    async def test_idle_healthy_bridge_sends_periodic_keepalive_without_world_revisions(self):
        with patch.object(server,'ESTABLISHED_IDLE_TIMEOUT',.8,create=True),patch.object(bridge,'HEARTBEAT_INTERVAL',.1,create=True),patch.object(bridge,'HEARTBEAT_TIMEOUT',.6,create=True):
            session=server.Session()
            listener=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1]
            task=None
            with tempfile.TemporaryDirectory() as d:
                folder=Path(d);ready=asyncio.Event();out=folder/'peers.tsv'
                try:
                    task=asyncio.create_task(bridge.run_bridge('127.0.0.1',port,'Healthy',folder,ready=ready,resume_token_file=folder/'synthetic-token.txt'))
                    await asyncio.wait_for(ready.wait(),1)
                    await until(lambda:out.exists() and 'BS2COOP1\tonline\t1\t' in out.read_text())
                    rev=session.revision
                    await asyncio.sleep(1.7)
                    self.assertFalse(task.done())
                    self.assertEqual(session.online(),{1})
                    self.assertEqual(session.revision,rev)
                    self.assertTrue(out.read_text().startswith('BS2COOP1\tonline\t1\t'))
                finally:
                    if task:
                        task.cancel();await asyncio.gather(task,return_exceptions=True)
                    await close_listener(listener,session)


if __name__=='__main__':unittest.main()
