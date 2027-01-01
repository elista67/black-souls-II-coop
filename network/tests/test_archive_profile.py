"""Synthetic-only exact archive profile/manifest regression tests."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import archive_profile as ap
import portable_session as ps
import connection_diagnostics as diag
import install_mods as installer
from test_release_install_gate import make_game

class ArchiveProfileTests(unittest.TestCase):
    def test_exact_profiles_and_legacy_no_backup(self):
        for p in (ap.LEGACY_17,ap.FULL_1_4):
            self.assertIs(ap.classify_pristine_sha256(p.pristine_sha256),p)
            self.assertIs(ap.classify_archive_hashes(p.patched_sha256,p.pristine_sha256),p)
        self.assertIs(ap.classify_archive_hashes(ap.LEGACY_17.patched_sha256),ap.LEGACY_17)
        with self.assertRaises(ValueError):ap.classify_archive_hashes(ap.FULL_1_4.patched_sha256)

    def test_unknown_typo_pristine_as_patched_and_mixed_backup(self):
        for x in ('f'*64,'legacy_17','full_1_4',ap.FULL_1_4.patched_sha256.upper(),ap.FULL_1_4.pristine_sha256,None,True):
            with self.subTest(x=x),self.assertRaises(ValueError):ap.classify_archive_hashes(x)
        for p,q in ((ap.LEGACY_17,ap.FULL_1_4),(ap.FULL_1_4,ap.LEGACY_17)):
            with self.assertRaises(ValueError):ap.classify_archive_hashes(p.patched_sha256,q.pristine_sha256)

    def test_candidate_metadata_never_qualifies_and_forged_object_rejected(self):
        p=ap.FULL_1_4
        self.assertFalse(p.launch_qualified)
        for profile in (p,ap.ArchiveProfile(p.profile_id,p.pristine_sha256,p.patched_sha256,True),ap.ArchiveProfile(**ap.LEGACY_17.__dict__)):
            with self.assertRaises(ValueError):ap.require_launch_profile(profile)
        self.assertIs(ap.require_launch_profile(ap.LEGACY_17),ap.LEGACY_17)
        for reverse in (False,True):
            with self.assertRaises(ValueError):ps.session_build_id(reverse,p.patched_sha256)

    def test_manifest_binds_role_exact_hashes_and_profile(self):
        bare={'role':'host','version':'0.51-alpha','files':{}}
        self.assertIs(ap.bind_install_manifest(bare,ap.LEGACY_17,'host'),ap.LEGACY_17)
        with self.assertRaises(ValueError):ap.bind_install_manifest(bare,ap.FULL_1_4,'host')
        for p in (ap.LEGACY_17,ap.FULL_1_4):
            m=dict(bare,archive_profile=ap.manifest_profile_binding(p))
            self.assertIs(ap.bind_install_manifest(m,p,'host'),p)
            with self.assertRaises(ValueError):ap.bind_install_manifest(m,p,'guest')
            with self.assertRaises(ValueError):ap.bind_install_manifest(dict(m,archive_profile=dict(m['archive_profile'],id='full-1-4')),p,'host')
            with self.assertRaises(ValueError):ap.bind_install_manifest(dict(m,archive_profile=dict(m['archive_profile'],patched_sha256='0'*64)),p,'host')
            with self.assertRaises(ValueError):ap.bind_install_manifest(dict(m,archive_profile=dict(m['archive_profile'],launch_qualified=True)),p,'host')

    def test_prepare_full_rejected_before_ipc_profile_and_launch(self):
        p=ap.FULL_1_4
        for role in ('host','guest'):
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);game=root/'game';work=root/'work';path,m=make_game(game,role)
                (game/'Game.rgss3a.original.bak').touch()
                digests=[p.patched_sha256,p.pristine_sha256]
                with patch.object(ps,'digest_file',side_effect=digests),patch.object(ps,'write_atomic') as write,patch.object(ps.subprocess,'Popen') as launch:
                    with self.assertRaisesRegex(ValueError,'not launch qualified'):ps.prepare(game,work,role)
                    write.assert_not_called();launch.assert_not_called()
                    self.assertFalse(work.exists())
                with patch.object(diag,'_archive_hash',side_effect=digests):
                    self.assertEqual(diag.local_preflight(game,role).code,'full-candidate-unqualified')
                with patch.object(installer,'game_fingerprint',side_effect=ValueError('not launch qualified')),patch.object(installer,'atomic') as write:
                    # Explicit verify dependency is passed for fixture only.
                    with self.assertRaises(ValueError):installer._install(game,role,update=True,verify=installer.game_fingerprint)
                    write.assert_not_called()
                self.assertEqual((game/'Save01.rvdata2').read_bytes(),b'ordinary save untouched')

    def test_manifest_mixed_profile_rejected_before_archive_or_ipc(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);game=root/'game';work=root/'work';path,m=make_game(game,'guest')
            path.write_text(json.dumps(dict(m,archive_profile=ap.manifest_profile_binding(ap.FULL_1_4))))
            with patch.object(ps,'game_fingerprint') as fingerprint,patch.object(ps,'write_atomic') as write:
                with self.assertRaises(diag.ConnectionFailure) as err:ps.prepare(game,work,'guest')
                self.assertEqual(err.exception.code,'manifest-content-mismatch')
                fingerprint.assert_not_called();write.assert_not_called();self.assertFalse(work.exists())
            with patch.object(installer,'atomic') as write:
                with self.assertRaises(ValueError):installer._install(game,'guest',update=True,verify=lambda _:None)
                write.assert_not_called()

    def test_explicit_legacy_accepted_and_retained_on_install(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);game=root/'game';path,m=make_game(game,'host')
            binding=ap.manifest_profile_binding(ap.LEGACY_17)
            path.write_text(json.dumps(dict(m,archive_profile=binding,version='0.50-alpha')))
            installer._install(game,'host',update=True,verify=lambda _:None)
            self.assertEqual(json.loads(path.read_text())['archive_profile'],binding)
            self.assertEqual(diag.require_current_install(game,'host'),game)
            with patch.object(ps,'digest_file',return_value=ps.EXPECTED_PATCHED):
                actual=ps.game_fingerprint(game)
            self.assertEqual(actual,hashlib.sha256(ps.BUILD_TAG+b':'+ps.EXPECTED_PATCHED.encode('ascii')).hexdigest())

    def test_canonical_profile_session_digest(self):
        for reverse in (False,True):
            tag=ps.BUILD_TAG+(ps.REVERSE_BUILD_TAG if reverse else b'')
            legacy=ap.profile_session_build_id(ap.LEGACY_17,ps.BUILD_TAG,reverse)
            full=ap.profile_session_build_id(ap.FULL_1_4,ps.BUILD_TAG,reverse)
            self.assertEqual(legacy,ps.session_build_id(reverse))
            self.assertEqual(full,hashlib.sha256(tag+b':profile:full_1_4:'+ap.FULL_1_4.patched_sha256.encode('ascii')).hexdigest())
            self.assertNotEqual(legacy,full)
        with self.assertRaises(ValueError):ap.profile_session_build_id(ap.FULL_1_4,ps.BUILD_TAG,'false')
