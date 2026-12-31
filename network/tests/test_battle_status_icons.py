import unittest
from battle_command_ipc import parse_battle_command
from battle_stats import encode_stats
from battle_observation import BattleObservation
from reverse_ipc import encode_reverse_stats
from gameplay import CommandError
STATS={'actors':[[10,0,50,100,10,20,0,800],[202,1,80,100,3,10,0,0]],'enemies':[[5,0,200,300,0,0,0,0]]}
ICONS='A,10,0,B56:2,S90:-1|A,202,1|E,5,0,S17:0'
UPDATE='A,10,0|A,202,1,B57:1|E,5,0'
class StatusIconTests(unittest.TestCase):
 def setUp(self):
  self.o=BattleObservation()
  self.o.apply({'seq':1,'event':'start','troop':4})
 def stats(self,value,seq=2):
  self.o.apply({'seq':seq,'event':'stats','stats':STATS,'icons':value})
 def test_file_parser_and_exact_native_pairs(self):
  msg=parse_battle_command('battle_observe',['2','stats','10,0,50,100,10,20,0,800|202,1,80,100,3,10,0,0','5,0,200,300,0,0,0,0',ICONS])
  self.assertIsNotNone(msg)
  self.o.apply(msg)
  obs=self.o.snapshot({1,2})
  self.assertEqual(obs['icons'],ICONS)
  self.assertEqual(obs['stats'],STATS)
  text=encode_stats(obs['stats'],'online',2,2,obs['icons'])
  self.assertIn('I\tA,10,0,B56:2,S90:-1\n',text)
  self.assertIn('I\tA,202,1\n',text)
  reverse=encode_reverse_stats('online',1,{'lease_id':1,'offer_id':1,'observation':obs})
  self.assertIn('I\tE,5,0,S17:0\n',reverse)
 def test_clear_and_replace(self):
  self.stats(ICONS)
  self.stats(UPDATE,3)
  self.assertEqual(self.o.snapshot({1,2})['icons'],UPDATE)
  self.o.apply({'seq':4,'event':'stats','stats':STATS})
  self.assertNotIn('icons',self.o.snapshot({1,2}))
 def test_malformed_wrong_roster_or_duplicate(self):
  for malformed in ('A,10,0,56:2','A,10,0|A,10,0|E,5,0','A,10,0,B56:-2|A,202,1|E,5,0','A,10,0|A,202,1|E,6,0','A,10,0,S99999:1|A,202,1|E,5,0','A,10,0,'+','.join(['S1:0']*25)+'|A,202,1|E,5,0'):
   with self.assertRaises(CommandError):self.stats(malformed)
   self.assertEqual(self.o.seq,1)
 def test_end_and_restart_do_not_reuse_icons(self):
  self.stats(ICONS)
  self.o.apply({'seq':3,'event':'end','result':0})
  self.assertNotIn('icons',self.o.snapshot({1,2}))
  self.o.apply({'seq':4,'event':'start','troop':4})
  self.assertNotIn('icons',self.o.snapshot({1,2}))
