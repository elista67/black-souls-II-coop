"""Loopback role binding: a reconnect cannot cross native host/guest authority."""
import asyncio
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch
from bridge import run_bridge
from connection_errors import ConnectionFailure

from client import Client
from protocol import VERSION,MAX_FRAME,ProtocolError,receive,send
from server import Session
import portable_session as ps


class RoleReconnect(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session=Session('synthetic-password')
        self.listener=await asyncio.start_server(self.session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        self.port=self.listener.sockets[0].getsockname()[1]
        self.clients=[]
    async def asyncTearDown(self):
        for c in self.clients:await c.close()
        self.listener.close();await self.listener.wait_closed();await self.session.close()
    async def raw(self,expected,**fields):
        r,w=await asyncio.open_connection('127.0.0.1',self.port,limit=MAX_FRAME)
        try:
            await send(w,dict(type='hello',version=VERSION,name='Test',password='synthetic-password',expected_slot=expected,**fields))
            return await asyncio.wait_for(receive(r),2)
        finally:
            w.close();await w.wait_closed()
    async def connect(self,name,**kwargs):
        c=Client();self.clients.append(c)
        await c.connect('127.0.0.1',self.port,name,'synthetic-password',**kwargs)
        return c
    async def watch(self,c,predicate):
        async def run():
            while True:
                m=await c.next_message()
                if m['type']=='snapshot' and predicate(m):return m
        return await asyncio.wait_for(run(),3)

    async def test_empty_wrong_role_does_not_reserve_or_modify_session(self):
        for expected in (2,True,0,'1',None):
            result=await self.raw(expected)
            self.assertEqual(result['type'],'error')
            self.assertEqual(result['reason'],'session role mismatch')
            self.assertEqual(self.session.players,{})
            self.assertEqual(self.session.revision,0)
        host=await self.connect('Host') # legacy API remains valid
        guest=await self.connect('Guest')
        self.assertEqual((host.id,guest.id),(1,2))

    async def test_wrong_role_token_cannot_attach_or_unpause_pending_battle(self):
        host=await self.connect('Host');guest=await self.connect('Guest')
        token=guest.token
        await send(host.writer,{'type':'battle_observe','seq':1,'event':'start','troop':1})
        await self.watch(guest,lambda m:m['battle_observation']['state']=='active')
        await send(host.writer,{'type':'battle_input_open','input_id':1,'actor':7,'options':[['skill',1,[0,1]]]})
        await self.watch(guest,lambda m:m['battle_input'] is not None)
        await guest.close()
        before=await self.watch(host,lambda m:bool(m.get('battle_input') and m['battle_input']['paused']))
        rev=self.session.revision
        result=await self.raw(1,resume=token)
        self.assertEqual(result,{'type':'error','reason':'session role mismatch'})
        self.assertEqual(self.session.online(),{1})
        self.assertEqual(self.session.revision,rev)
        self.assertEqual(self.session.snapshot()['battle_input'],before['battle_input'])
        resumed=await self.connect('Ignored',resume=token,expected_slot=2)
        m=await self.watch(resumed,lambda m:bool(m.get('battle_input') and not m['battle_input']['paused']))
        self.assertEqual((resumed.id,m['battle_input']['id']),(2,1))
        await send(resumed.writer,{'type':'battle_input_choose','input_id':1,'kind':'skill','item':1,'target':1})
        m=await self.watch(host,lambda m:bool((m.get('battle_input') or {}).get('choice')))
        self.assertEqual(m['battle_input']['choice'],['skill',1,1])

    async def test_missing_local_resume_token_leaves_ipc_preparation_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);args=Namespace(address='127.0.0.1',game=root/'game',work=root/'work',reconnect=True,port=self.port,name='Guest')
            with patch('portable_session.prepare',side_effect=AssertionError('prepare called too early')) as prepare,patch('portable_session.subprocess.Popen') as launch:
                with self.assertRaises(ConnectionFailure) as refused:
                    await ps.guest(args,'synthetic-password')
                self.assertEqual(refused.exception.code,'game-resume-invalid')
                work=root/'work';work.mkdir();token_file=work/'guest-token.txt'
                for invalid in (b'short', b'x'*131,b'a'*16+b'\xff',b'a'*8+b' '+b'a'*8):
                    token_file.write_bytes(invalid)
                    with self.assertRaises(ConnectionFailure) as refused:
                        await ps.guest(args,'synthetic-password')
                    self.assertEqual(refused.exception.code,'game-resume-invalid')
                prepare.assert_not_called();launch.assert_not_called()

    async def test_old_endpoint_wrong_welcome_cannot_overwrite_token_or_set_ready(self):
        stopped=asyncio.Event();hello={}
        async def old_server(reader,writer):
            try:
                hello.update(await receive(reader))
                await send(writer,{'type':'welcome','id':1,'resume':'f'*24,'next_seq':0})
                await receive(reader)
            finally:
                writer.close();await writer.wait_closed();stopped.set()
        listener=await asyncio.start_server(old_server,'127.0.0.1',0,limit=MAX_FRAME)
        try:
            with tempfile.TemporaryDirectory() as d:
                folder=Path(d);ready=asyncio.Event();token=folder/'guest-token.txt';sentinel=b'original-synthetic-token\n';token.write_bytes(sentinel)
                with self.assertRaises(ConnectionFailure) as refused:
                    await run_bridge('127.0.0.1',listener.sockets[0].getsockname()[1],'Guest',folder,ready=ready,expected_slot=2,resume_token_file=token)
                self.assertEqual(refused.exception.code,'game-role-mismatch')
                self.assertEqual(hello['expected_slot'],2)
                self.assertFalse(ready.is_set());self.assertEqual(token.read_bytes(),sentinel)
                await asyncio.wait_for(stopped.wait(),2)
        finally:listener.close();await listener.wait_closed()

    async def test_portable_guest_wrong_host_token_never_starts_native_process(self):
        host=await self.connect('Host',expected_slot=1);token=host.token
        await host.close()
        async def offline():
            while self.session.players[1].writer is not None:await asyncio.sleep(.02)
        await asyncio.wait_for(offline(),2)
        rev=self.session.revision
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);work=root/'work';work.mkdir();ipc=root/'ipc';ipc.mkdir();game=root/'game';game.mkdir()
            token_file=work/'guest-token.txt';token_file.write_text(token+'\n',encoding='ascii')
            before=token_file.read_bytes()
            args=Namespace(address='127.0.0.1',game=game,work=work,reconnect=True,port=self.port,name='Guest')
            with patch('portable_session.prepare',return_value=(game,work,ipc,{},None)),patch('portable_session.subprocess.Popen') as launch:
                with self.assertRaises(ConnectionFailure) as refused:
                    await ps.guest(args,'synthetic-password')
                self.assertEqual(refused.exception.code,'game-role-mismatch')
                launch.assert_not_called()
            self.assertEqual(token_file.read_bytes(),before)
            self.assertEqual(self.session.revision,rev);self.assertEqual(self.session.online(),set())


if __name__=='__main__':unittest.main()
