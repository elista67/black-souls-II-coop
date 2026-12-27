import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from gameplay import CommandError
from world_progress_store import ProgressStore,MAX_DELTAS

class ProgressStoreTests(unittest.TestCase):
    def setUp(self):
        self.rules={'s.1':'bool','v.54':'int','ss.51.13.D':'bool'}
    def test_typed_atomic_patch_and_revisions(self):
        s=ProgressStore(self.rules)
        r=s.patch(0,[['s.1',True],['v.54',9]])
        self.assertEqual(r['revision'],1)
        self.assertEqual(s.patch(1,[['s.1',True]])['changed'],False)
        for changes in ([['s.1',1]],[['v.54',True]],[['s.1',False],['ss.2.1.A',True]],[['s.1',True],['s.1',False]]):
            with self.assertRaises(CommandError):s.patch(1,changes)
        with self.assertRaises(CommandError):s.patch(0,[['s.1',False]])
        self.assertEqual(s.values,{'s.1':True,'v.54':9})
        self.assertEqual(s.revision,1)
    def test_page_stays_at_revision(self):
        s=ProgressStore(self.rules);s.patch(0,[['s.1',True],['v.54',9],['ss.51.13.D',False]])
        first=s.page(1,0,1);self.assertEqual(first['next_cursor'],1)
        s.patch(1,[['v.54',0]])
        with self.assertRaises(CommandError):s.page(1,1,1)
        rows=s.page(2,0,3)['entries'];self.assertEqual(len(rows),3)
    def test_delta_expiration(self):
        s=ProgressStore(self.rules)
        for i in range(MAX_DELTAS+1):s.patch(s.revision,[['v.54',i]])
        with self.assertRaises(CommandError):s.after(0)
        self.assertEqual(len(s.after(s.revision-4)),4)
    def test_disk_rollback_and_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'world-progress.json';s=ProgressStore(self.rules,p)
            s.patch(0,[['ss.51.13.D',True]])
            previous=p.read_bytes()
            with patch('world_progress_store.os.replace',side_effect=OSError('blocked')):
                with self.assertRaises(CommandError):s.patch(1,[['ss.51.13.D',False]])
            self.assertEqual(p.read_bytes(),previous);self.assertEqual(s.revision,1)
            self.assertTrue(ProgressStore(self.rules,p).values['ss.51.13.D'])
            p.write_text(json.dumps({'schema':1,'revision':1,'values':{'bad':True}}))
            previous=p.read_bytes()
            with self.assertRaises(CommandError):ProgressStore(self.rules,p)
            self.assertEqual(p.read_bytes(),previous)

if __name__=='__main__':unittest.main()
