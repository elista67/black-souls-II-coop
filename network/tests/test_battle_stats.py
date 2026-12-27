import unittest
from battle_stats import validate_stats,encode_stats
from gameplay import CommandError

class StatsTests(unittest.TestCase):
    def test_numeric_snapshot_and_order(self):
        data={'actors':[[15,1,90,100,10,20,5,500],[10,0,50,100,4,10,10,900]],'enemies':[[3,0,0,20,0,0,0,0]]}
        clean=validate_stats(data)
        self.assertEqual(clean['actors'][0][0],10)
        out=encode_stats(data,'online',2,14)
        self.assertIn('BS2STATS1\tonline\t2\t14',out)
        self.assertIn('A\t10\t0\t50\t100\t4\t10\t10\t900',out)
    def test_no_stats_offline(self):
        data={'actors':[[10,0,10,10,0,0,0,0]],'enemies':[]}
        self.assertEqual(encode_stats(data,'offline',2,14),'BS2STATS1\toffline\t2\t14\n')
    def test_reject_invalid_and_duplicate(self):
        for row in ([10,0,11,10,0,0,0,0],[10,0,0,10,0,0,0,1001],[True,0,0,10,0,0,0,0],[10,0,-1,10,0,0,0,0]):
            with self.assertRaises(CommandError):validate_stats({'actors':[row],'enemies':[]})
        row=[10,0,10,10,0,0,0,0]
        with self.assertRaises(CommandError):validate_stats({'actors':[row,row],'enemies':[]})
