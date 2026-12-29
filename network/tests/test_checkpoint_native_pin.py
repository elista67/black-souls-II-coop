"""Python launch and static RGSS source contract; native boundary smoke is separate."""
import argparse
import asyncio
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from checkpoint_repo import CheckpointRepository,CheckpointPathError,checkpoint_local_path
from checkpoint_picker import CheckpointSelectionError,verify_checkpoint_choice,index_checkpoints
from story_progress_rules import STORY_RULES,LEGACY_STORY_RULES
from test_checkpoint_picker import stage_checkpoint,OLD,NEW,LEGACY
import portable_session as ps
from launcher import launch_plan

ROOT=Path(__file__).resolve().parents[2]
OWNER=ROOT/'host'/'Mods'/'bs2_coop_checkpoint'/'main.rb'
DIGEST_KEY='BS2_COOP_RESUME_ENGINE_SHA256'
SIZE_KEY='BS2_COOP_RESUME_ENGINE_SIZE'

class NativePinContract(unittest.TestCase):
    def test_native_single_bounded_read_digest_before_same_bytes_marshal(self):
        source=OWNER.read_text(encoding='utf-8')
        pin=source.split('  def self.pinned_resume_bytes(path,gen)\n',1)[1].split('  def self.restore(gen)\n',1)[0]
        order=("pin_reject('missing_proof')", "pin_reject('invalid_size')",'File.lstat(path)',
               "File.open(path,'rb'){|f|f.read(MAX_BYTES+1)}",'raw.bytesize==size',
               'windows_sha256(raw,windows_functions)',"pin_reject('verification_unavailable')",
               'actual==digest',"log('CHECKPOINT_PIN_VERIFIED'")
        indices=[pin.index(token) for token in order]
        self.assertEqual(indices,sorted(indices))
        self.assertEqual(pin.count('File.open('),1)
        self.assertIn("digest=~/\\A[0-9a-f]{64}\\z/",pin)
        self.assertIn('!info.symlink? && info.nlink==1',pin)
        restore=source.split('  def self.restore(gen)\n',1)[1].split("BS2CoopCheckpoint.log('HOOK installed')",1)[0]
        self.assertIn('bytes=pinned_resume_bytes(path,gen)\n    return false unless bytes',restore)
        self.assertEqual(restore.count('Marshal.load('),1)
        self.assertIn('data=Marshal.load(bytes)',restore)
        self.assertNotIn('File.open(path',restore)
        self.assertIn("Win32API.new('kernel32','GetSystemDirectoryA'",source)
        self.assertIn("File.join(out[0,n],'advapi32.dll')",source)
        self.assertIn('0x800c',source)
        self.assertIn('api[:destroy].call(hash)',source)
        self.assertIn('api[:release].call(provider,0)',source)

class NativePinLaunchTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.game=self.root/'game';self.game.mkdir();(self.game/'Game.exe').touch()
        self.work=self.root/'work'
    def tearDown(self):self.temp.cleanup()
    def test_host_pins_exact_verified_manifest_normal_reverse_and_legacy(self):
        stage_checkpoint(self.work,OLD);stage_checkpoint(self.work,NEW)
        stage_checkpoint(self.work,LEGACY,rules=LEGACY_STORY_RULES)
        for gen,reverse in ((OLD,False),(NEW,True),(LEGACY,False)):
            with self.subTest(gen=gen,reverse=reverse):
                manifest=CheckpointRepository(self.work/'checkpoints',STORY_RULES,create=False).load(gen)
                plan=launch_plan('host',self.game,self.work,'127.0.0.1','Host','local',checkpoint=gen,reverse_alpha=reverse)
                env={}
                prepared=(self.game,self.work,self.work/'ipc',env,'a'*64)
                # Stop at the actual listener boundary; no sockets or game.
                with patch('portable_session.prepare',return_value=prepared),patch('portable_session.asyncio.start_server',side_effect=RuntimeError('stop before listener')),patch('portable_session.subprocess.Popen') as gameproc:
                    with self.assertRaisesRegex(RuntimeError,'stop before listener'):asyncio.run(ps.host(plan,'local'))
                self.assertEqual(env['BS2_COOP_RESUME_GENERATION'],gen)
                self.assertEqual(env[DIGEST_KEY],manifest['engine_sha256'])
                self.assertEqual(env[SIZE_KEY],str(manifest['engine_size']))
                self.assertEqual(env['BS2_COOP_CHECKPOINT_DIR'],str(self.work/'checkpoints'))
                gameproc.assert_not_called()
    def test_new_host_session_does_not_create_pin(self):
        plan=launch_plan('host',self.game,self.work,'127.0.0.1','Host','local')
        env={};prepared=(self.game,self.work,self.work/'ipc',env,'a'*64)
        with patch('portable_session.prepare',return_value=prepared),patch('portable_session.asyncio.start_server',side_effect=RuntimeError('stop before listener')):
            with self.assertRaisesRegex(RuntimeError,'stop before listener'):asyncio.run(ps.host(plan,'local'))
        self.assertNotIn(DIGEST_KEY,env);self.assertNotIn(SIZE_KEY,env)
        self.assertNotIn('BS2_COOP_RESUME_GENERATION',env)
    def test_host_work_ancestor_reparse_rejected_before_traversing_children(self):
        linked=self.root/'link';work=linked/'work'
        original=Path.lstat;seen=[]
        def fake_lstat(path,*args,**kwargs):
            seen.append(path)
            if path==linked:return SimpleNamespace(st_mode=stat.S_IFDIR,st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,st_nlink=1)
            if linked in path.parents:self.fail('traversed linked ancestor')
            return original(path,*args,**kwargs)
        with patch.object(Path,'lstat',fake_lstat):
            for call in (lambda:index_checkpoints(work),lambda:verify_checkpoint_choice(work,OLD),
                         lambda:launch_plan('host',self.game,work,'127.0.0.1','Host','local',checkpoint=OLD)):
                with self.assertRaises(CheckpointSelectionError) as caught:call()
                self.assertEqual(caught.exception.code,'unsafe')
            args=argparse.Namespace(resume_checkpoint=OLD,address='127.0.0.1',game=self.game,work=work,reverse_alpha=False)
            with patch('portable_session.prepare') as prepare:
                with self.assertRaises(CheckpointSelectionError) as caught:asyncio.run(ps.host(args,'local'))
                self.assertEqual(caught.exception.code,'unsafe');prepare.assert_not_called()
        self.assertIn(linked,seen);self.assertFalse(linked.exists())
    def test_open_repository_rechecks_ancestor_before_read(self):
        repo=stage_checkpoint(self.work,OLD)
        original=Path.lstat
        def fake_lstat(path,*args,**kwargs):
            if path==self.work:return SimpleNamespace(st_mode=stat.S_IFDIR,st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,st_nlink=1)
            return original(path,*args,**kwargs)
        with patch.object(Path,'lstat',fake_lstat),patch.object(Path,'open',side_effect=AssertionError('checkpoint read')):
            with self.assertRaises(CheckpointPathError):repo.load(OLD)
    def test_remote_mapped_work_drive_rejected_before_path_access(self):
        with patch('checkpoint_repo.checkpoint_local_drive',return_value=False),patch.object(Path,'lstat',side_effect=AssertionError('must not inspect remote drive')):
            with self.assertRaises(CheckpointPathError):checkpoint_local_path(self.work)
    @unittest.skipUnless(os.name=='nt','Windows UNC grammar')
    def test_unc_rejected_without_stat_or_network(self):
        with patch.object(Path,'lstat',side_effect=AssertionError('must not inspect UNC path')):
            with self.assertRaises(CheckpointPathError):checkpoint_local_path(r'\\untrusted.invalid\share\work')

if __name__=='__main__':unittest.main()