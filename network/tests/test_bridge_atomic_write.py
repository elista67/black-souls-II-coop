"""Synthetic alias/cleanup tests: no actual game or save files accessed."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import bridge


class AtomicIpcTests(unittest.TestCase):
    def test_existing_predictable_hardlink_cannot_truncate_sentinel(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);target=folder/'peer.tsv';sentinel=folder/'synthetic-sentinel'
            sentinel.write_bytes(b'protected bytes');old=target.with_name(target.name+f'.{os.getpid()}.tmp')
            os.link(sentinel,old)
            bridge.write_atomic(target,'1\tready\n')
            self.assertEqual(sentinel.read_bytes(),b'protected bytes')
            self.assertEqual(old.read_bytes(),b'protected bytes')
            self.assertEqual(target.read_bytes(),b'1\tready\n')
            self.assertEqual(set(folder.iterdir()),{target,sentinel,old})

    def test_existing_final_hardlink_is_replaced_not_truncated(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);target=folder/'peer.tsv';sentinel=folder/'synthetic-sentinel'
            sentinel.write_bytes(b'protected bytes');os.link(sentinel,target)
            bridge.write_atomic(target,'ready\n')
            self.assertEqual(target.read_bytes(),b'ready\n')
            self.assertEqual(sentinel.read_bytes(),b'protected bytes')
            self.assertEqual(set(folder.iterdir()),{target,sentinel})

    def test_repeated_replace_denial_preserves_target_and_cleans_owned_temp(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);target=folder/'peer.tsv';target.write_bytes(b'prior')
            with patch.object(bridge.os,'replace',side_effect=PermissionError('synthetic denied')) as replace,patch.object(bridge.time,'sleep'):
                with self.assertRaises(PermissionError):bridge.write_atomic(target,'ready\n')
                self.assertEqual(replace.call_count,5)
            self.assertEqual(target.read_bytes(),b'prior')
            self.assertEqual(list(folder.iterdir()),[target])

    def test_transient_replace_denial_keeps_retry(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);target=folder/'peer.tsv';target.write_bytes(b'prior');real=bridge.os.replace;attempts=[]
            def replace(source,destination):
                attempts.append(source)
                if len(attempts)<3:raise PermissionError('synthetic busy')
                return real(source,destination)
            with patch.object(bridge.os,'replace',side_effect=replace),patch.object(bridge.time,'sleep'):
                bridge.write_atomic(target,'ready\n')
            self.assertEqual(len(attempts),3)
            self.assertEqual(target.read_bytes(),b'ready\n')
            self.assertEqual(list(folder.iterdir()),[target])

    def test_encoding_failure_preserves_target_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);target=folder/'peer.tsv';target.write_bytes(b'prior')
            with self.assertRaises(UnicodeEncodeError):bridge.write_atomic(target,'\u00ff')
            self.assertEqual(target.read_bytes(),b'prior')
            self.assertEqual(list(folder.iterdir()),[target])
