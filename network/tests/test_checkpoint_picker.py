"""Read-only launcher save picker and exact-selection regression fixtures."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from checkpoint_repo import CheckpointRepository
from checkpoint_picker import (index_checkpoints,checkpoint_page,verify_checkpoint_choice,
                               CheckpointSelectionError,NEW_LABEL)
from story_progress_rules import STORY_RULES,LEGACY_STORY_RULES
import portable_session as ps
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from launcher import (choose_checkpoint_console,checkpoint_input,launch_plan,console,
                      UNSELECTED_LABEL)

OLD='coop-20261229034200-12345678'
NEW='coop-20261230002809-12345678'
CORRUPT='coop-20261230003000-12345678'
INCOMPLETE='coop-20261230004000-12345678'
FUTURE='coop-20261230005000-12345678'
LEGACY='coop-20261228003000-12345678'

def stage_checkpoint(work,generation,map_id=51,x=22,y=33,rules=STORY_RULES,commit=True):
    """Synthetic opaque engine data, never native user save contents."""
    repo=CheckpointRepository(work/'checkpoints',rules)
    rows=[f'BS2CHECKPOINT1\t{generation}\t{map_id}\t{x}\t{y}\t201\t4']
    rows.extend(f'{"V" if kind=="int" else "F"}\t{k}\t0' for k,kind in sorted(rules.items()))
    rows.extend(('G\t65','B\titem\t21\t2','P\t10\t1\t12\t100\t20\t5\t0','E\t0\tnone\t0'))
    repo.path(generation,'.tsv').write_text('\n'.join(rows)+'\n')
    repo.path(generation,'.rvdata2').write_bytes(b'synthetic opaque local engine data')
    if commit:repo.commit(generation)
    return repo

def files_digest(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}

class CheckpointPickerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.work=self.root/'work'
    def tearDown(self):self.temp.cleanup()
    def assert_code(self,code,func,*args):
        with self.assertRaises(CheckpointSelectionError) as caught:func(*args)
        self.assertEqual(caught.exception.code,code)
    def test_missing_empty_and_invalid_input_no_writes(self):
        self.assertEqual(checkpoint_page(index_checkpoints(self.work)).choices,())
        self.assertFalse(self.work.exists())
        self.assert_code('missing',verify_checkpoint_choice,self.work,OLD)
        self.assert_code('invalid_id',verify_checkpoint_choice,self.work,'../Save01.rvdata2')
        self.assertFalse(self.work.exists())
        (self.work/'checkpoints').mkdir(parents=True)
        self.assertEqual(checkpoint_page(index_checkpoints(self.work)).choices,())
        self.assertEqual(list((self.work/'checkpoints').iterdir()),[])
    def test_verified_sort_order_and_bad_rows_without_changing_any_file(self):
        stage_checkpoint(self.work,OLD,101,21,32)
        stage_checkpoint(self.work,NEW)
        repo=stage_checkpoint(self.work,CORRUPT);repo.path(CORRUPT,'.rvdata2').write_bytes(b'tampered')
        stage_checkpoint(self.work,INCOMPLETE,commit=False)
        repo=stage_checkpoint(self.work,FUTURE);manifest=repo.path(FUTURE,'.json');value=json.loads(manifest.read_text());value['schema']=2;manifest.write_text(json.dumps(value))
        stage_checkpoint(self.work,LEGACY,rules=LEGACY_STORY_RULES)
        ordinary=self.work/'checkpoints'/'Save01.rvdata2';ordinary.write_bytes(b'ordinary save ignored')
        (self.work/'checkpoints'/'unrelated.json').write_text('not a checkpoint')
        before=files_digest(self.root)
        page=checkpoint_page(index_checkpoints(self.work))
        self.assertEqual([c.generation for c in page.choices],[NEW,OLD,LEGACY])
        self.assertEqual(dict(page.skipped),{'damaged':1,'incomplete':1,'unsupported':1})
        self.assertEqual((page.choices[1].timestamp_local,page.choices[1].map_id,page.choices[1].x,page.choices[1].y),('29.12.2026 03:42:00',101,21,32))
        self.assertTrue(page.choices[2].legacy)
        self.assertIn('Map 101',page.choices[1].label)
        self.assertNotIn('gold',repr(page.choices))
        self.assertEqual(files_digest(self.root),before)
    def test_incomplete_bad_schema_hash_and_malformed_date(self):
        repo=stage_checkpoint(self.work,OLD,commit=False)
        self.assert_code('incomplete',verify_checkpoint_choice,self.work,OLD)
        repo.commit(OLD)
        self.assert_code('invalid_id',verify_checkpoint_choice,self.work,'coop-20261330002809-12345678')
        path=repo.path(OLD,'.json');value=json.loads(path.read_text());value['schema']=True;path.write_text(json.dumps(value))
        self.assert_code('damaged',verify_checkpoint_choice,self.work,OLD)
        value['schema']=99;path.write_text(json.dumps(value))
        self.assert_code('unsupported',verify_checkpoint_choice,self.work,OLD)
    def test_missing_companion_and_typed_metadata_tamper(self):
        repo=stage_checkpoint(self.work,OLD)
        repo.path(OLD,'.tsv').unlink()
        self.assert_code('damaged',verify_checkpoint_choice,self.work,OLD)
        repo=stage_checkpoint(self.work,NEW)
        p=repo.path(NEW,'.tsv');p.write_text(p.read_text()+'F\tss.99.99.D\t1\n')
        self.assert_code('damaged',verify_checkpoint_choice,self.work,NEW)
    def test_links_rejected_without_touching_target(self):
        repo=stage_checkpoint(self.work,OLD)
        ordinary=self.root/'Save01.rvdata2';ordinary.write_bytes(b'private ordinary')
        p=repo.path(OLD,'.rvdata2');p.unlink()
        try:p.symlink_to(ordinary)
        except OSError:self.skipTest('Windows symlink permission unavailable')
        self.assert_code('unsafe',verify_checkpoint_choice,self.work,OLD)
        self.assertEqual(ordinary.read_bytes(),b'private ordinary')
    def test_windows_reparse_member_rejected_before_target_open(self):
        import stat
        from types import SimpleNamespace
        repo=stage_checkpoint(self.work,OLD);member=repo.path(OLD,'.rvdata2')
        lstat=Path.lstat;open_file=Path.open
        def fake_lstat(path,*args,**kw):
            if path==member:return SimpleNamespace(st_mode=stat.S_IFREG,st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,st_nlink=1)
            return lstat(path,*args,**kw)
        def guard_open(path,*args,**kw):
            if path==member:self.fail('unsafe linked member read')
            return open_file(path,*args,**kw)
        with patch.object(Path,'lstat',fake_lstat),patch.object(Path,'open',guard_open):
            self.assert_code('unsafe',verify_checkpoint_choice,self.work,OLD)
    def test_read_only_repository_cannot_commit(self):
        stage_checkpoint(self.work,OLD,commit=False)
        before=files_digest(self.root)
        repo=CheckpointRepository(self.work/'checkpoints',STORY_RULES,create=False)
        with self.assertRaisesRegex(ValueError,'read-only'):repo.commit(OLD)
        self.assertEqual(files_digest(self.root),before)
    def test_page_order_cap_and_exact_manual_beyond_cap(self):
        for i in range(1,23):stage_checkpoint(self.work,f'coop-202612300028{i:02d}-12345678')
        index=index_checkpoints(self.work);first=checkpoint_page(index);second=checkpoint_page(index,first.next_offset)
        self.assertEqual(len(first.choices),20);self.assertEqual(len(second.choices),2)
        self.assertEqual(first.choices[0].generation,'coop-20261230002822-12345678')
        self.assertEqual(second.choices[-1].generation,'coop-20261230002801-12345678')
        with patch('checkpoint_picker.MAX_GENERATIONS',2):limited=index_checkpoints(self.work)
        self.assertTrue(limited.truncated);self.assertEqual(len(limited.generations),2)
        self.assertEqual(verify_checkpoint_choice(self.work,'coop-20261230002801-12345678').map_id,51)
    def test_selected_fingerprint_rejects_changed_valid_replacement(self):
        repo=stage_checkpoint(self.work,OLD);choice=verify_checkpoint_choice(self.work,OLD)
        # Same valid ID but replaced synthetic companion and matching manifest.
        changed=b'new valid opaque state';repo.path(OLD,'.rvdata2').write_bytes(changed)
        p=repo.path(OLD,'.json');value=json.loads(p.read_text());value['engine_sha256']=hashlib.sha256(changed).hexdigest();value['engine_size']=len(changed);p.write_text(json.dumps(value))
        self.assertNotEqual(verify_checkpoint_choice(self.work,OLD).fingerprint,choice.fingerprint)
        self.assert_code('changed',verify_checkpoint_choice,self.work,OLD,choice.fingerprint)
    def test_console_number_manual_cancel_and_refresh_select_exact(self):
        stage_checkpoint(self.work,OLD);stage_checkpoint(self.work,NEW)
        with patch('builtins.input',side_effect=['999','n','r','2','n','m',OLD,'y']),patch('builtins.print'):
            generation,proof=choose_checkpoint_console(self.work)
        self.assertEqual(generation,OLD);self.assertEqual(proof,verify_checkpoint_choice(self.work,OLD).fingerprint)
        for inputs,expected in ((['q'],None),([''],('',None)),(['0'],('',None))):
            with patch('builtins.input',side_effect=inputs),patch('builtins.print'):
                self.assertEqual(choose_checkpoint_console(self.work),expected)
    def test_gui_choice_mapping_blank_manual_and_stale(self):
        stage_checkpoint(self.work,OLD);choice=verify_checkpoint_choice(self.work,OLD);label='2. '+choice.label
        self.assertEqual(checkpoint_input('host',label,{label:choice}),(OLD,choice.fingerprint))
        self.assertEqual(checkpoint_input('host',OLD,{}),(OLD,None))
        self.assertEqual(checkpoint_input('host',NEW_LABEL,{}),('',None))
        with self.assertRaises(ValueError):checkpoint_input('host',UNSELECTED_LABEL,{})
        with self.assertRaises(ValueError):checkpoint_input('guest',OLD,{})
        # Stale dropdown row cannot turn into a different generation.
        stale,proof=checkpoint_input('host',label,{})
        self.assert_code('invalid_id',verify_checkpoint_choice,self.work,stale,proof)
    def test_actual_console_entrypoint_passes_exact_confirmed_generation(self):
        game=self.root/'game';game.mkdir();(game/'Game.exe').touch()
        stage_checkpoint(self.work,OLD);stage_checkpoint(self.work,NEW)
        answers=['1',str(game),'2','y','127.0.0.1','Host',str(self.work),'2','y','n','n','local-password']
        with patch('builtins.input',side_effect=answers),patch('builtins.print'),patch('launcher.run_plan') as launch:
            console()
        plan,password=launch.call_args.args
        self.assertEqual(plan.resume_checkpoint,OLD);self.assertEqual(plan.checkpoint_fingerprint,verify_checkpoint_choice(self.work,OLD).fingerprint)
        self.assertFalse(plan.autosave);self.assertEqual(password,'local-password')
        answers=['1',str(game),'2','y','127.0.0.1','Host',str(self.work),'q']
        with patch('builtins.input',side_effect=answers),patch('builtins.print'),patch('launcher.run_plan') as launch:
            console()
        launch.assert_not_called()
    def test_launch_plan_and_portable_host_reverify_before_any_game_or_listener(self):
        game=self.root/'game';game.mkdir();(game/'Game.exe').touch();repo=stage_checkpoint(self.work,OLD)
        plan=launch_plan('host',game,self.work,'127.0.0.1','Host','local',checkpoint=OLD)
        repo.path(OLD,'.rvdata2').write_bytes(b'tampered')
        with patch('portable_session.prepare') as prepare,patch('portable_session.asyncio.start_server') as listener,patch('portable_session.subprocess.Popen') as gameproc:
            with self.assertRaises(CheckpointSelectionError):asyncio.run(ps.host(plan,'local'))
        prepare.assert_not_called();listener.assert_not_called();gameproc.assert_not_called()
        args=argparse.Namespace(resume_checkpoint=OLD,address='127.0.0.1',game=game,work=self.work,reverse_alpha=False)
        with patch('portable_session.prepare') as prepare:
            with self.assertRaises(CheckpointSelectionError):asyncio.run(ps.host(args,'local'))
        prepare.assert_not_called()
    def test_portable_host_detects_race_after_prepare_before_listener(self):
        game=self.root/'game';game.mkdir();(game/'Game.exe').touch();repo=stage_checkpoint(self.work,OLD)
        plan=launch_plan('host',game,self.work,'127.0.0.1','Host','local',checkpoint=OLD)
        def prepare(*args):
            repo.path(OLD,'.rvdata2').write_bytes(b'tampered during prepare')
            return game,self.work,self.work/'ipc',{},'a'*64
        with patch('portable_session.prepare',side_effect=prepare),patch('portable_session.asyncio.start_server') as listener,patch('portable_session.subprocess.Popen') as gameproc:
            with self.assertRaises(CheckpointSelectionError):asyncio.run(ps.host(plan,'local'))
        listener.assert_not_called();gameproc.assert_not_called()

if __name__=='__main__':unittest.main()