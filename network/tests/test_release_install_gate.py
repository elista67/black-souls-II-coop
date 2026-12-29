"""Disposable release-install preflight contract; no native game launch."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import AsyncMock, patch

import connection_diagnostics as diag
from connection_errors import ConnectionFailure
import portable_session as ps


def make_game(root, role):
    root.mkdir()
    (root/'Game.exe').touch()
    (root/'Game.rgss3a').write_bytes(b'synthetic archive')
    (root/'Save01.rvdata2').write_bytes(b'ordinary save untouched')
    files={}
    for src in (diag.PACKAGE_ROOT/role/'Mods').glob('bs2_coop_*/main.rb'):
        name=src.parent.name
        dst=root/'Mods'/name/'main.rb';dst.parent.mkdir(parents=True)
        contents=src.read_bytes();dst.write_bytes(contents)
        files[name]=hashlib.sha256(contents).hexdigest()
    path=root/'Mods'/'.bs2-coop-install.json'
    manifest={'role':role,'version':diag.VERSION_LABEL,'files':files}
    path.write_text(json.dumps(manifest),encoding='utf-8')
    return path,manifest


class ReleaseInstallGateTests(unittest.TestCase):
    def failure(self, game, work, role, code):
        with patch.object(ps,'write_atomic') as write,patch.object(ps,'game_fingerprint') as fingerprint:
            with self.assertRaises(ConnectionFailure) as error:
                ps.prepare(game,work,role)
            self.assertEqual(error.exception.code,code)
            self.assertIn('Install/update',diag.render_start_failure(error.exception))
            write.assert_not_called();fingerprint.assert_not_called();self.assertFalse(work.exists())

    def test_exact_package_launch_prepare_both_roles_and_modes(self):
        with tempfile.TemporaryDirectory() as d:
            for role in ('host','guest'):
                base=Path(d)/role;work=Path(d)/(role+'-work')
                manifest,_=make_game(base,role)
                original=manifest.read_bytes()
                with patch.object(ps,'digest_file',return_value=ps.EXPECTED_PATCHED):
                    for reverse in (False,True):
                        folder,returned_work,_,_,_=ps.prepare(base,work,role,reverse)
                        self.assertEqual(folder,base);self.assertEqual(returned_work,work)
                        self.assertEqual(manifest.read_bytes(),original)
                        self.assertEqual((base/'Save01.rvdata2').read_bytes(),b'ordinary save untouched')

    def test_legacy_wrong_role_version_missing_optional_and_content(self):
        with tempfile.TemporaryDirectory() as d:
            parent=Path(d);game=parent/'game';work=parent/'work';path,valid=make_game(game,'guest')
            path.unlink();self.failure(game,work,'guest','manifest-unavailable')
            for field,value,code in (('role','host','manifest-role-mismatch'),('version','0.40-alpha','manifest-version-mismatch')):
                path.write_text(json.dumps(dict(valid,**{field:value})))
                self.failure(game,work,'guest',code)
            path.write_text(json.dumps(valid))
            role_only=next(iter(set(valid['files'])-set(ps.required_role_modules('guest',False))))
            module=game/'Mods'/role_only/'main.rb';data=module.read_bytes()
            module.unlink();self.failure(game,work,'guest','manifest-unavailable')
            module.write_bytes(data+b'\n# changed')
            self.failure(game,work,'guest','manifest-content-mismatch')
            module.write_bytes(data)
            extra=game/'Mods'/'bs2_coop_old_hook';extra.mkdir();(extra/'main.rb').write_bytes(b'not read')
            self.failure(game,work,'guest','manifest-content-mismatch')
            self.assertEqual((game/'Save01.rvdata2').read_bytes(),b'ordinary save untouched')

    def test_remote_and_reparse_rejected_before_io(self):
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)/'not-created'
            with patch('connection_diagnostics._safe_stat') as stat:
                self.failure(r'\\server\share',work,'host','manifest-unavailable')
                stat.assert_not_called()
            with patch('connection_diagnostics._local_drive',return_value=False),patch('connection_diagnostics._safe_stat') as stat:
                self.failure(Path(d),work,'host','manifest-unavailable')
                stat.assert_not_called()

    def test_cli_diagnostic_unknown_version_is_nonzero(self):
        report=diag.Report('guest',False,diag.LocalResult('local-compatible','manifest-unavailable'),diag.TcpResult('tcp-not-requested'))
        with patch('connection_diagnostics.diagnose',new_callable=AsyncMock,return_value=report),redirect_stdout(io.StringIO()):
            self.assertEqual(diag.main(['guest','--game','D:/synthetic']),1)
