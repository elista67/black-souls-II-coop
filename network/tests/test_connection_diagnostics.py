import asyncio
import errno
import hashlib
import io
import json
import socket
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import connection_diagnostics as diag
from client import Client
from connection_errors import ConnectionFailure, bind_error_code, join_error_code
from portable_session import required_role_modules
from protocol import MAX_FRAME, receive, send
from server import Session


def contents(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob('*') if p.is_file()}


class ReadOnlyTests(unittest.TestCase):
    def make_game(self, folder, role='host', reverse_alpha=True, manifest=True):
        (folder/'Game.exe').touch()
        (folder/'Game.rgss3a').write_bytes(b'synthetic archive')
        files={}
        for src in (diag.PACKAGE_ROOT/role/'Mods').glob('bs2_coop_*/main.rb'):
            name=src.parent.name
            dst=folder/'Mods'/name/'main.rb'
            dst.parent.mkdir(parents=True)
            data=src.read_bytes()
            dst.write_bytes(data)
            files[name]=hashlib.sha256(data).hexdigest()
        if manifest:
            (folder/'Mods'/'.bs2-coop-install.json').write_text(json.dumps({
                'version':diag.VERSION_LABEL, 'role':role, 'files':files}), encoding='utf-8')
        (folder/'Save01.rvdata2').write_bytes(b'untouched synthetic save')

    def test_exact_local_files_and_unchanged(self):
        for role in ('host','guest'):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as d:
                folder=Path(d)
                self.make_game(folder,role)
                before=contents(folder)
                with patch.object(diag,'EXPECTED_PATCHED',hashlib.sha256(b'synthetic archive').hexdigest()):
                    result=diag.local_preflight(folder,role,True)
                self.assertEqual(result,diag.LocalResult('local-compatible','manifest-matches'))
                self.assertEqual(before,contents(folder))

    def test_local_missing_invalid_unknown_and_mode(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            self.assertEqual(diag.local_preflight(folder,'host').code,'missing-game-exe')
            self.assertEqual(diag.local_preflight(folder,'invalid').code,'bad-selection')
            self.assertEqual(diag.local_preflight(folder,'host','true').code,'bad-selection')
            self.make_game(folder,'host',manifest=False)
            path=folder/'Mods'/'bs2_coop_reverse_host_join'/'main.rb'
            path.unlink()
            with patch.object(diag,'EXPECTED_PATCHED',hashlib.sha256(b'synthetic archive').hexdigest()):
                self.assertEqual(diag.local_preflight(folder,'host',False).code,'local-compatible')
                self.assertEqual(diag.local_preflight(folder,'host',True).code,'missing-role-mod')
            self.assertEqual(diag.local_preflight(folder,'host').code,'unsupported-archive')
            with patch('connection_diagnostics._archive_hash',side_effect=PermissionError('private path')):
                self.assertEqual(diag.local_preflight(folder,'host').code,'local-check-unavailable')
            self.assertIn('bs2_coop_reverse_wire',required_role_modules('host',True))
            self.assertNotIn('bs2_coop_reverse_wire',required_role_modules('host',False))

    def test_manifest_not_source_authority(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); self.make_game(folder,'guest')
            manifest=folder/'Mods'/'.bs2-coop-install.json'
            original=json.loads(manifest.read_text())
            with patch.object(diag,'EXPECTED_PATCHED',hashlib.sha256(b'synthetic archive').hexdigest()):
                bad=dict(original,role='host');manifest.write_text(json.dumps(bad))
                self.assertEqual(diag.local_preflight(folder,'guest').manifest,'manifest-role-mismatch')
                bad=dict(original,version='0.00');manifest.write_text(json.dumps(bad))
                self.assertEqual(diag.local_preflight(folder,'guest').manifest,'manifest-version-mismatch')
                bad=dict(original,files={'../sensitive': 'f'*64});manifest.write_text(json.dumps(bad))
                self.assertEqual(diag.local_preflight(folder,'guest').manifest,'manifest-unavailable')
                manifest.write_text(json.dumps(original))
                (folder/'Mods'/'bs2_coop_avatar'/'main.rb').write_bytes(b'changed source')
                self.assertEqual(diag.local_preflight(folder,'guest').manifest,'manifest-content-mismatch')
                manifest.write_bytes(b' '* (diag.MAX_MANIFEST+1))
                self.assertEqual(diag.local_preflight(folder,'guest').manifest,'manifest-unavailable')

    def test_remote_mapped_drive_rejected_before_path_access(self):
        with tempfile.TemporaryDirectory() as d, patch('connection_diagnostics._local_drive',return_value=False), patch('connection_diagnostics._safe_stat') as check:
            self.assertEqual(diag.local_preflight(d,'host').code,'local-check-unavailable')
            check.assert_not_called()

    def test_unc_or_reparse_blocked_without_probe(self):
        with patch('connection_diagnostics._safe_stat') as check:
            self.assertEqual(diag.local_preflight(r'\\server\share', 'host').code,'local-check-unavailable')
            check.assert_not_called()
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); self.make_game(folder)
            with patch('connection_diagnostics._archive_hash') as fingerprint, patch(
                    'connection_diagnostics._checked_file',side_effect=diag.LocalUnsafe('reparse')):
                self.assertEqual(diag.local_preflight(folder,'host').code,'local-check-unavailable')
                fingerprint.assert_not_called()

    def test_backup_hash_checked_when_present(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); self.make_game(folder)
            backup=folder/'Game.rgss3a.original.bak'
            backup.write_bytes(b'wrong')
            with patch.object(diag,'EXPECTED_PATCHED',hashlib.sha256(b'synthetic archive').hexdigest()), patch.object(diag,'EXPECTED_ORIGINAL',hashlib.sha256(b'backup').hexdigest()):
                self.assertEqual(diag.local_preflight(folder,'host').code,'unsupported-archive')
                backup.write_bytes(b'backup')
                self.assertEqual(diag.local_preflight(folder,'host').code,'local-compatible')
                backup.unlink()
                self.assertEqual(diag.local_preflight(folder,'host').code,'local-compatible')

    def test_archive_growth_during_read_is_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'archive';path.write_bytes(b'1234')
            original_open=Path.open
            reads=[]
            class GrowingReader:
                def __init__(self, stream):self.stream=stream
                def __enter__(self):self.stream.__enter__();return self
                def __exit__(self,*args):return self.stream.__exit__(*args)
                def fileno(self):return self.stream.fileno()
                def read(self, amount):
                    reads.append(amount)
                    if len(reads)==1:
                        with original_open(path,'ab') as extra:extra.write(b'0123456789')
                    return self.stream.read(amount)
            def open_file(p,*args,**kw):
                stream=original_open(p,*args,**kw)
                return GrowingReader(stream) if p==path and args==('rb',) else stream
            with patch.object(Path,'open',open_file):
                with self.assertRaises(diag.LocalUnsafe):diag._archive_hash(path,8)
            self.assertEqual(reads,[9])

    def test_archive_replacement_detected_between_stat_and_open(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'archive';path.write_bytes(b'1234')
            original_stat=diag._safe_stat
            calls=[]
            def replace_after_stat(p):
                info=original_stat(p)
                calls.append(p)
                if len(calls)==1:
                    path.write_bytes(b'new size')
                return info
            with patch.object(diag,'_safe_stat',replace_after_stat):
                with self.assertRaises(diag.LocalUnsafe):diag._archive_hash(path,16)


class TcpTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_connection_for_invalid_or_not_requested(self):
        for address,port,role,trust,request,code in (
            ('8.8.8.8',38765,'guest',True,True,'bad-address'),
            ('0.0.0.0',38765,'guest',True,True,'bad-address'),
            ('::',38765,'guest',True,True,'bad-address'),
            ('224.0.0.1',38765,'guest',True,True,'bad-address'),
            ('localhost',38765,'guest',True,True,'bad-address'),
            ('fe80::1%12',38765,'guest',True,True,'bad-address'),
            ('::ffff:192.168.1.1',38765,'guest',True,True,'bad-address'),
            ('127.0.0.2',38765,'guest',True,True,'bad-address'),
            ('::1',38765,'guest',True,True,'bad-address'),
            ('192.168.1.1',0,'guest',True,True,'bad-port'),
            ('192.168.1.1',False,'guest',True,True,'bad-port'),
            ('192.168.1.1',38765,'guest',False,True,'trust-required'),
            ('192.168.1.1',38765,'guest',True,False,'tcp-not-requested'),
            ('127.0.0.1',38765,'host',True,True,'host-local-only'),
        ):
            with self.subTest(code=code,address=address),patch('connection_diagnostics.asyncio.open_connection',new_callable=AsyncMock) as connector:
                result=await diag.tcp_check(address,port,role,trust,request)
                self.assertEqual(result.code,code)
                connector.assert_not_called()

    async def test_one_private_numeric_connection_no_payload(self):
        for address,family in (('192.168.1.8',socket.AF_INET),('100.64.10.20',socket.AF_INET),('fc00::1',socket.AF_INET6)):
            with self.subTest(address=address),patch('connection_diagnostics.asyncio.open_connection',new_callable=AsyncMock) as connector:
                writer=MagicMock();writer.wait_closed=AsyncMock()
                connector.return_value=(None,writer)
                result=await diag.tcp_check(address,38765,'guest',True,True)
                self.assertEqual(result.code,'tcp-accepted')
                self.assertGreaterEqual(result.elapsed_ms,0)
                connector.assert_awaited_once_with(address,38765,family=family,flags=socket.AI_NUMERICHOST)
                writer.write.assert_not_called()
                writer.close.assert_called_once()
                writer.wait_closed.assert_awaited_once()
                self.assertNotIn(address,repr(result))

    async def test_exact_os_categories_and_cleanup(self):
        cases=((ConnectionRefusedError(errno.ECONNREFUSED,'private address'),'tcp-refused'),
               (TimeoutError(),'tcp-timeout'),
               (OSError(10061,'private address'),'tcp-refused'),
               (OSError(10060,'private address'),'tcp-timeout'),
               (OSError(errno.EHOSTUNREACH,'private address'),'tcp-unreachable'),
               (OSError(10051,'private address'),'tcp-unreachable'),
               (OSError(123,'password=secret'),'tcp-other-error'))
        for exc,code in cases:
            with self.subTest(code=code),patch('connection_diagnostics.asyncio.open_connection',new_callable=AsyncMock) as connector:
                connector.side_effect=exc
                result=await diag.tcp_check('127.0.0.1',12345,'guest',False,True)
                self.assertEqual(result.code,code)
                self.assertNotIn('secret',repr(result))

    async def test_timeout_and_cancel_only_owned_writer(self):
        async def stalled(*args,**kw):
            await asyncio.sleep(.2)
        with patch('connection_diagnostics.asyncio.open_connection',side_effect=stalled):
            self.assertEqual((await diag.tcp_check('127.0.0.1',12345,'guest',False,True,timeout=.01)).code,'tcp-timeout')
        writer=MagicMock();started=asyncio.Event()
        async def wait_closed():
            started.set();await asyncio.Event().wait()
        writer.wait_closed=wait_closed
        with patch('connection_diagnostics.asyncio.open_connection',new_callable=AsyncMock,return_value=(None,writer)):
            task=asyncio.create_task(diag.tcp_check('127.0.0.1',12345,'guest',False,True))
            await asyncio.wait_for(started.wait(),1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):await task
        writer.write.assert_not_called()
        writer.close.assert_called_once()
        writer.transport.abort.assert_called_once()

    async def test_real_loopback_payload_zero_and_normal_join_after_probe(self):
        s=Session('private-test-only',build_id='a'*64)
        accepted=[];probe_done=asyncio.Event()
        # Real Session handles this connection. The test only measures remote
        # EOF and ensures no gameplay slot/token/state is allocated.
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1]
        host,guest=Client(),Client()
        try:
            await host.connect('127.0.0.1',port,'Host','private-test-only',build_id='a'*64)
            before=(s.revision,s.progress.revision,s.guest_bag.revision,s.guest_character.revision,set(s.players))
            result=await diag.tcp_check('127.0.0.1',port,'guest',False,True)
            self.assertEqual(result.code,'tcp-accepted')
            for _ in range(100):
                if len(s.connections)==1:break
                await asyncio.sleep(.01)
            self.assertEqual(len(s.connections),1)
            self.assertEqual(before,(s.revision,s.progress.revision,s.guest_bag.revision,s.guest_character.revision,set(s.players)))
            await guest.connect('127.0.0.1',port,'Guest','private-test-only',build_id='a'*64)
            self.assertEqual((host.id,guest.id),(1,2))
        finally:
            await host.close();await guest.close()
            listener.close();await listener.wait_closed();await s.close()

        async def raw_accept(reader,writer):
            accepted.append(await reader.read(1024))
            writer.close();await writer.wait_closed();probe_done.set()
        raw_listener=await asyncio.start_server(raw_accept,'127.0.0.1',0)
        try:
            port=raw_listener.sockets[0].getsockname()[1]
            self.assertEqual((await diag.tcp_check('127.0.0.1',port,'guest',False,True)).code,'tcp-accepted')
            await asyncio.wait_for(probe_done.wait(),2)
            self.assertEqual(accepted,[b''])
        finally:
            raw_listener.close();await raw_listener.wait_closed()

    async def test_malicious_login_reason_not_forwarded(self):
        async def malicious(reader,writer):
            await receive(reader)
            await send(writer,{'type':'error','reason':'secret-token on 192.168.1.5 C:/Users/example'})
            writer.close(); await writer.wait_closed()
        listener=await asyncio.start_server(malicious,'127.0.0.1',0,limit=MAX_FRAME)
        c=Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            with self.assertRaises(ConnectionFailure) as error:
                await c.connect('127.0.0.1',port,'Guest','test-only')
            self.assertEqual(error.exception.code,'game-response-invalid')
            text=diag.render_start_failure(error.exception)
            for secret in ('secret-token','192.168.1.5','C:/Users/example'):
                self.assertNotIn(secret,str(error.exception))
                self.assertNotIn(secret,text)
        finally:
            await c.close();listener.close();await listener.wait_closed()

    async def test_real_login_known_wrong_password(self):
        s=Session('private-test-password',build_id='a'*64)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        c=Client()
        try:
            port=listener.sockets[0].getsockname()[1]
            with self.assertRaises(ConnectionFailure) as error:
                await c.connect('127.0.0.1',port,'Guest','incorrect-test-value',build_id='a'*64)
            self.assertEqual(error.exception.code,'game-password-rejected')
            self.assertNotIn('incorrect-test-value',diag.render_start_failure(error.exception))
            self.assertEqual(s.players,{})
        finally:
            await c.close();listener.close();await listener.wait_closed();await s.close()


class DiagnosticOutputTests(unittest.TestCase):
    def test_safe_report_and_exact_errors(self):
        report=diag.Report('guest',True,diag.LocalResult('local-compatible','manifest-matches'),diag.TcpResult('tcp-accepted',True,123))
        msg=diag.render_report(report)
        self.assertIn('TCP port accepted',msg)
        self.assertIn('Not in-game ping',msg)
        self.assertIn('Same-PC test only',msg)
        self.assertIn('123 ms',msg)
        self.assertNotIn('127.0.0.1',msg)
        self.assertEqual(join_error_code({'type':'error','reason':'game/mod build mismatch'}),'game-build-mismatch')
        self.assertEqual(join_error_code({'type':'snapshot','reason':'game/mod build mismatch'}),'game-response-invalid')
        self.assertEqual(join_error_code({'type':'error','reason':'game/mod build mismatch appended'}),'game-response-invalid')
        self.assertEqual(join_error_code({'type':'error','reason':'game/mod build mismatch','extra':'secret'}),'game-response-invalid')
        self.assertEqual(bind_error_code(OSError(10048,'secret-address')),'host-bind-port-in-use')
        self.assertEqual(bind_error_code(OSError(10049,'secret-address')),'host-bind-address-unavailable')
        self.assertNotIn('secret-address',diag.render_start_failure(OSError('secret-address')))

    def test_cli_no_network_by_default(self):
        result=diag.Report('guest',False,diag.LocalResult('local-compatible','manifest-matches'),diag.TcpResult('tcp-not-requested'))
        with patch('connection_diagnostics.diagnose',new_callable=AsyncMock,return_value=result) as run, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(diag.main(['guest','--game','D:/synthetic']),0)
            run.assert_awaited_once_with('D:/synthetic','guest',False,'',False,False,38765)
        self.assertIn('Network test not requested.',out.getvalue())
        self.assertNotIn('D:/synthetic',out.getvalue())
