"""Static source contract; native RGSS execution remains a separate proof."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
OWNER=ROOT/'guest'/'Mods'/'bs2_coop_reverse_owner'/'main.rb'

class ReverseNativeVictoryContractTests(unittest.TestCase):
    def test_standard_native_victory_explicit_result_matches_retired_flag(self):
        source=OWNER.read_text(encoding='utf-8')
        victory=source.split('  def self.prepare_victory(result)\n',1)[1].split('  def self.settlement_rows(part)\n',1)[0]
        # nil previously fell into the committed victory branch, wrote D=true,
        # then contradicted the exact retired expectation (nil == 0 is false).
        self.assertRegex(victory,r'@victory\s*=\s*\{\s*:result\s*=>\s*0\s*,')
        self.assertIn(':host=>',victory)
        self.assertIn(':guest=>',victory)
        retired=source.split("    when 'retired'\n",1)[1].split('  rescue StandardError=>e',1)[0]
        self.assertIn('expected_flag=@victory[:result]==0',retired)
        self.assertIn("@victory[:ack_proof]==proof && @victory[:flag_applied] && $game_self_switches[[@map,@event,'D']]==expected_flag",retired)

if __name__=='__main__':unittest.main()