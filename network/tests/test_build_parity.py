"""Read-only, shareable role-independent build parity diagnostics."""
import asyncio
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import connection_diagnostics as diag
import portable_session as ps

ARCHIVE=b'synthetic public test archive'
ARCHIVE_HASH=hashlib.sha256(ARCHIVE).hexdigest()


def make_game(folder,role):
    folder.mkdir();(folder/'Game.exe').touch()
    (folder/'Game.rgss3a').write_bytes(ARCHIVE)
    files={}
    for name in diag.PUBLIC_ROLE_MODULES[role]:
        data=(diag.PACKAGE_ROOT/role/'Mods'/name/'main.rb').read_bytes()
        p=folder/'Mods'/name/'main.rb';p.parent.mkdir(parents=True);p.write_bytes(data)
        files[name]=hashlib.sha256(data).hexdigest()
    (folder/'Mods'/'.bs2-coop-install.json').write_text(json.dumps({
        'role':role,'version':diag.VERSION_LABEL,'files':files}),encoding='utf-8')
    # Private-looking synthetic files are never accessed or hashed by parity.
    (folder/'Save01.rvdata2').write_bytes(b'synthetic-private-save-marker')
    (folder/'guest-token.txt').write_bytes(b'synthetic-private-token-marker')


def disk_bytes(folder):
    return {p.relative_to(folder).as_posix():p.read_bytes() for p in folder.rglob('*') if p.is_file()}


def copy_public_package(root):
    paths=list(diag.PUBLIC_ROOT_FILES)+['network/'+n for n in diag.PUBLIC_NETWORK_FILES]
    for role,modules in diag.PUBLIC_ROLE_MODULES.items():
        paths.extend(role+'/Mods/'+name+'/main.rb' for name in modules)
    for rel in paths:
        dst=root/rel;dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(diag.PACKAGE_ROOT/rel,dst)


class BuildParityTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_verified_host_guest_share_codes_no_network_or_private_reads(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);host=root/'private-host-path';guest=root/'private-guest-path'
            make_game(host,'host');make_game(guest,'guest')
            before=(disk_bytes(host),disk_bytes(guest))
            opened=[];original_open=Path.open
            def tracked(path,*args,**kwargs):
                opened.append(path)
                if path.name.startswith('Save') or path.name.endswith('token.txt'):
                    raise AssertionError('private file read')
                return original_open(path,*args,**kwargs)
            with patch.object(diag,'EXPECTED_PATCHED',ARCHIVE_HASH),patch.object(ps,'EXPECTED_PATCHED',ARCHIVE_HASH),patch.object(Path,'open',tracked),patch('connection_diagnostics.asyncio.open_connection',new_callable=AsyncMock) as connector:
                h=await diag.diagnose(host,'host',False)
                g=await diag.diagnose(guest,'guest',False)
                connector.assert_not_called()
                expected_session=ps.game_fingerprint(host,False)[:diag.PARITY_CODE_LENGTH]
            self.assertEqual(h.local.manifest,'manifest-matches');self.assertEqual(g.local.manifest,'manifest-matches')
            self.assertIsNotNone(h.parity);self.assertEqual(h.parity,g.parity)
            self.assertEqual(h.parity.session,expected_session)
            for report in (h,g):
                output=diag.render_report(report)
                self.assertIn('Session code: '+h.parity.session,output)
                self.assertIn('Package code: '+h.parity.package,output)
                self.assertIn('Matching short codes do not prove connectivity or authenticity.',output)
                self.assertNotIn('private-guest-path',output);self.assertNotIn('private-host-path',output)
                self.assertNotIn(str(root),output);self.assertNotIn('synthetic-private-',output)
                self.assertRegex(report.parity.session,r'^[0-9a-f]{16}$')
                self.assertRegex(report.parity.package,r'^[0-9a-f]{16}$')
            self.assertEqual(before,(disk_bytes(host),disk_bytes(guest)))
            self.assertTrue(opened)

    async def test_mode_affects_session_not_same_package_code(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'guest';make_game(game,'guest')
            with patch.object(diag,'EXPECTED_PATCHED',ARCHIVE_HASH):
                normal=await diag.diagnose(game,'guest',False)
                reverse=await diag.diagnose(game,'guest',True)
            self.assertIsNotNone(normal.parity);self.assertIsNotNone(reverse.parity)
            self.assertNotEqual(normal.parity.session,reverse.parity.session)
            self.assertEqual(normal.parity.package,reverse.parity.package)

    async def test_unverified_manifest_or_archive_never_produces_or_computes_codes(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'guest';make_game(game,'guest')
            (game/'Mods'/diag.PUBLIC_ROLE_MODULES['guest'][0]/'main.rb').write_bytes(b'synthetic changed module')
            with patch.object(diag,'EXPECTED_PATCHED',ARCHIVE_HASH),patch('connection_diagnostics.public_parity_codes') as parity:
                result=await diag.diagnose(game,'guest')
                self.assertEqual(result.local.manifest,'manifest-content-mismatch')
                self.assertIsNone(result.parity);parity.assert_not_called()
                output=diag.render_report(result)
                self.assertIn('Comparison codes unavailable',output);self.assertNotIn('Session code: ',output)
            with patch('connection_diagnostics.public_parity_codes') as parity:
                result=await diag.diagnose(game,'guest')
                self.assertEqual(result.local.code,'unsupported-archive');self.assertIsNone(result.parity)
                parity.assert_not_called()

    async def test_same_version_public_source_changes_detected_across_package_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);first=root/'package-a';second=root/'package-b'
            copy_public_package(first);copy_public_package(second)
            with patch.object(diag,'PACKAGE_ROOT',first):
                a=diag.public_parity_codes(False)
            with patch.object(diag,'PACKAGE_ROOT',second):
                b=diag.public_parity_codes(False)
                self.assertIsNotNone(a);self.assertEqual(a,b)
                source=second/'network'/'protocol.py';source.write_bytes(source.read_bytes()+b'\n# synthetic change\n')
                changed=diag.public_parity_codes(False)
                self.assertIsNotNone(changed);self.assertEqual(a.session,changed.session)
                self.assertNotEqual(a.package,changed.package)
                # Even the opposite role source contributes to the common code,
                # so two self-consistent packages with different role modules
                # cannot falsely claim the same exact package.
                src=second/'guest'/'Mods'/diag.PUBLIC_ROLE_MODULES['guest'][0]/'main.rb'
                src.write_bytes(src.read_bytes()+b'\n# synthetic role change\n')
                changed_again=diag.public_parity_codes(False)
                self.assertNotEqual(changed.package,changed_again.package)

    async def test_unknown_or_missing_public_source_layout_is_safe_and_unavailable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'package';copy_public_package(root)
            extra=root/'network'/'secret_user_notes.py';extra.write_bytes(b'private fixture marker')
            opened=[];original_open=Path.open
            def tracked(path,*args,**kwargs):
                opened.append(path)
                if path==extra:raise AssertionError('unknown source read')
                return original_open(path,*args,**kwargs)
            with patch.object(diag,'PACKAGE_ROOT',root),patch.object(Path,'open',tracked):
                self.assertIsNone(diag.public_parity_codes(False))
            self.assertNotIn(extra,opened)
            extra.unlink();(root/'network'/'protocol.py').unlink()
            with patch.object(diag,'PACKAGE_ROOT',root):
                self.assertIsNone(diag.public_parity_codes(False))

    async def test_render_sanitizes_injected_or_unverified_code(self):
        local=diag.LocalResult('local-compatible','manifest-matches')
        tcp=diag.TcpResult('tcp-not-requested')
        for p in (diag.ParityCodes('private-token-marker','b'*16),diag.ParityCodes('a'*16,'invalid'),None):
            output=diag.render_report(diag.Report('guest',False,local,tcp,p))
            self.assertIn('Comparison codes unavailable',output)
            self.assertNotIn('private-token-marker',output);self.assertNotIn('Session code: ',output)
        output=diag.render_report(diag.Report('guest',False,diag.LocalResult('local-compatible','manifest-unavailable'),tcp,diag.ParityCodes('a'*16,'b'*16)))
        self.assertNotIn('Session code: ',output)


if __name__=='__main__':unittest.main()
