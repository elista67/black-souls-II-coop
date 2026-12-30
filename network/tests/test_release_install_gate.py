"""Disposable release-install preflight contract; no native game launch."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import AsyncMock, patch

import install_mods as installer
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

class InstallerRollbackTests(unittest.TestCase):
    MONITOR='bs2_coop_background_monitor'

    def prior_game(self, root, role, prior=True):
        root.mkdir()
        (root/'Game.exe').touch()
        (root/'Game.rgss3a').write_bytes(b'synthetic archive')
        (root/'Save01.rvdata2').write_bytes(b'ordinary save untouched')
        mods=root/'Mods';mods.mkdir()
        manifest=mods/'.bs2-coop-install.json'
        old={}
        if prior:
            # Synthetic v0.42 metadata: same role module set except the new
            # monitor, with different valid previous bytes and exact hashes.
            for src in (installer.ROOT/role/'Mods').glob('bs2_coop_*/main.rb'):
                name=src.parent.name
                if name==self.MONITOR:continue
                dst=mods/name/'main.rb';dst.parent.mkdir()
                data=src.read_bytes()+b"\n# synthetic previous version\n"
                dst.write_bytes(data);old[name]=hashlib.sha256(data).hexdigest()
            manifest.write_text(json.dumps({'role':role,'version':'0.42-alpha','files':old}),encoding='utf-8')
            (mods/next(iter(old))/'user-data.txt').write_bytes(b'local custom data')
        (mods/'unrelated-user-mod').mkdir()
        (mods/'unrelated-user-mod'/'user-data.txt').write_bytes(b'unrelated mod content')
        return manifest,old

    def bytes_before(self, game):
        # Only synthetic game fixture files. Installer backups are expected
        # on failed updates and deliberately not counted as lost prior data.
        return {p.relative_to(game):p.read_bytes() for p in game.rglob('*')
                if p.is_file() and 'BS2-Coop-install-backups' not in p.parts}

    def inject_once(self, target, foreign=None):
        original=installer.atomic;hit=[]
        def one_shot(path,data):
            if path==target and not hit:
                hit.append(path)
                if foreign is not None:foreign.write_bytes(b'foreign file, keep it')
                raise OSError('synthetic one-shot installer failure')
            return original(path,data)
        return one_shot,hit

    def test_update_failure_before_new_module_replace_and_manifest_retries(self):
        for role in ('host','guest'):
            for stage in ('new-module','manifest'):
                with self.subTest(role=role,stage=stage),tempfile.TemporaryDirectory() as d:
                    game=Path(d)/'game'; manifest,old=self.prior_game(game,role)
                    self.assertEqual(len(old),18 if role=='host' else 17)
                    before=self.bytes_before(game);monitor=game/'Mods'/self.MONITOR
                    target=monitor/'main.rb' if stage=='new-module' else manifest
                    fail,hit=self.inject_once(target)
                    with patch.object(installer,'atomic',side_effect=fail):
                        with self.assertRaisesRegex(OSError,'synthetic one-shot'):
                            installer.install(game,role,update=True,verify=lambda _:None)
                    self.assertEqual(hit,[target])
                    self.assertEqual(before,self.bytes_before(game))
                    self.assertFalse(monitor.exists())
                    installer.install(game,role,update=True,verify=lambda _:None)
                    self.assertEqual(diag.require_current_install(game,role),game)
                    current=json.loads(manifest.read_text(encoding='utf-8'))
                    self.assertEqual(current['version'],installer.VERSION)
                    self.assertEqual(len(current['files']),19 if role=='host' else 18)
                    self.assertTrue(monitor.is_dir())
                    self.assertEqual((game/'Save01.rvdata2').read_bytes(),b'ordinary save untouched')
                    self.assertEqual((game/'Mods'/next(iter(old))/'user-data.txt').read_bytes(),b'local custom data')

    def test_clean_install_failure_removes_only_created_empty_modules(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';manifest,_=self.prior_game(game,'host',prior=False)
            before=self.bytes_before(game)
            fail,hit=self.inject_once(manifest)
            with patch.object(installer,'atomic',side_effect=fail):
                with self.assertRaisesRegex(OSError,'synthetic one-shot'):
                    installer.install(game,'host',verify=lambda _:None)
            self.assertEqual(hit,[manifest])
            self.assertEqual(before,self.bytes_before(game))
            self.assertEqual(list((game/'Mods').glob('bs2_coop_*')),[])
            self.assertTrue((game/'Mods'/'unrelated-user-mod').is_dir())
            installer.install(game,'host',verify=lambda _:None)
            self.assertEqual(diag.require_current_install(game,'host'),game)

    def test_foreign_file_in_created_directory_is_never_deleted(self):
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'game';manifest,old=self.prior_game(game,'guest')
            before=self.bytes_before(game);monitor=game/'Mods'/self.MONITOR
            foreign=monitor/'user-data.txt';target=monitor/'main.rb'
            fail,hit=self.inject_once(target,foreign)
            with patch.object(installer,'atomic',side_effect=fail):
                with self.assertRaisesRegex(OSError,'synthetic one-shot'):
                    installer.install(game,'guest',update=True,verify=lambda _:None)
            self.assertEqual(hit,[target])
            after=self.bytes_before(game)
            self.assertEqual(after.pop(foreign.relative_to(game)),b'foreign file, keep it')
            self.assertEqual(before,after)
            self.assertTrue(monitor.is_dir())
            with self.assertRaisesRegex(ValueError,'Unmanaged co-op mods'):
                installer.install(game,'guest',update=True,verify=lambda _:None)
            self.assertEqual(foreign.read_bytes(),b'foreign file, keep it')
