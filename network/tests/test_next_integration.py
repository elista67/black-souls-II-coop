"""Combined candidate intersections; no claim of native skill/troop proof."""
from pathlib import Path
import unittest
from gameplay import CommandError
import connection_diagnostics as diag
import test_reverse_multienemy as multi
import test_reverse_skill30 as skill30

class NextIntegration(unittest.TestCase):
    def test_tier1_skill30_keeps_exact_enemy40_rows_and_native_all_target_token(self):
        helper=skill30.ReverseSkill30Tests()
        for troop,hp in ((66,[300,300]),(67,[0,300,200])):
            with self.subTest(troop=troop):
                f=multi.Fixture().configure(troop=troop,tier=1)
                f.hfidelity['skills']=[1,2,14,25,28,30,33]
                f.hfidelity['learned']=[14,25,28,30,33]
                f.hfidelity['params'][1]=120
                f.joined()
                helper.stats(f,hp=hp)
                rows=f.s.reverse.observed.stats['enemies']
                self.assertEqual([(r[0],r[1]) for r in rows],[(40,i) for i in range(len(hp))])
                for invalid in ([0],[1],[-1,0]):
                    with self.assertRaises(CommandError):helper.open(f,[['skill',30,invalid]])
                self.assertTrue(helper.open(f))
                with self.assertRaises(CommandError):helper.choose(f,0)
                self.assertTrue(helper.choose(f))
                # Current all-target roster still uses [-1]; no explicit list.
                self.assertTrue(f.inp(f.b,'finish',input_id=1,accepted=True))
                self.assertTrue(f.obs('action',side='actor',subject=202,item=30))

    def test_optional_monitor_explicit_default_off_and_exact_package_scope(self):
        root=Path(__file__).resolve().parents[2]
        self.assertIn('background_diagnostics.py',diag.PUBLIC_NETWORK_FILES)
        files=[]
        for role in ('host','guest'):
            mod=root/role/'Mods'/'bs2_coop_background_monitor'
            source=(mod/'main.rb').read_text(encoding='utf-8')
            files.append(source)
            self.assertIn('bs2_coop_background_monitor',diag.PUBLIC_ROLE_MODULES[role])
            self.assertFalse((mod/'background-monitor-on.txt').exists())
            self.assertIn("File.file?(File.join(ROOT,'background-monitor-on.txt'))",source)
            self.assertNotIn('alias_method',source.split('if BS2CoopBackgroundMonitor.enabled?')[0])
            self.assertNotIn('rand(',source)
        self.assertEqual(*files)
        self.assertIsNotNone(diag.public_parity_codes(False))

if __name__=='__main__':unittest.main()
