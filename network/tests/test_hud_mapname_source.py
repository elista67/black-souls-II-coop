"""Static delta/contract checks. Ruby-native execution is a separate fixture gate."""
from pathlib import Path
import hashlib
import unittest
CANDIDATE=Path(__file__).resolve().parents[2]

class MapLabelSourceTests(unittest.TestCase):
    def source(self,role):
        f=Path(role)/'Mods'/'bs2_coop_partner_hud'/'main.rb'
        return (CANDIDATE/f).read_text(encoding='utf-8')

    def test_identical_role_modules_and_telemetry_unchanged(self):
        host=self.source('host')
        guest=self.source('guest')
        self.assertEqual(host,guest)
        # Portable fingerprints of the reviewed pre-map-name implementation.
        # Prefix covers numeric telemetry, parser, capture and publish; suffix
        # covers map scene hooks. Intentional edits require explicit review.
        # read_text normalizes checkout line endings, so the hash is stable.
        prefix=host.split('  # All text comes exclusively',1)[0]
        hook='if defined?(Scene_Map) && Scene_Map.method_defined?(:update)'
        suffix=host[host.index(hook):]
        self.assertEqual(hashlib.sha256(prefix.encode('utf-8')).hexdigest(),
                         '03605d0adb658d48e6416cf55322b8d0fe1ec5609fd0145e3c4ddc0cf8489c01')
        self.assertEqual(hashlib.sha256(suffix.encode('utf-8')).hexdigest(),
                         '7b8cb52c8389fcf92c1a75bed50e0bd344650a7750434906f35bcd9f9f0f78cf')

    def test_local_lookup_allowlist_and_rate_cache_are_explicit(self):
        s=self.source('host')
        section=s[s.index('  def self.remote_name'):s.index('  def self.location')]
        self.assertIn('return nil unless info',section)
        self.assertIn("load_data(sprintf('Data/Map%03d.rvdata2',map_id))",section)
        self.assertLess(section.index('return nil unless info'),section.index('load_data'))
        self.assertLess(section.index('@remote_names.has_key?'),section.index('load_data'))
        self.assertIn('NAME_CACHE_LIMIT=32',s)
        self.assertIn('NAME_READ_INTERVAL=2.0',s)
        self.assertIn("load_data('Data/MapInfos.rvdata2')",s)
        self.assertIn('return current || info_name(map_id) || fallback',section)
        self.assertIn("return 'Map ?' unless numeric?(map_id,1,999999)",section)

    def test_fit_and_distance_lines_have_separate_bounds(self):
        s=self.source('host')
        self.assertIn('WIDTH=212',s);self.assertIn('HEIGHT=94',s)
        self.assertIn("bitmap.text_size(name[0,length]+'...').width>width",s)
        self.assertIn("return [name,'Different map']",s)
        self.assertIn("[name,distance.to_s+' tiles']",s)
        self.assertIn('b.draw_text(8,20,WIDTH-16,17,BS2CoopPartnerHud.fit_name',s)
        self.assertIn('b.draw_text(8,37,WIDTH-16,17,lines[2])',s)
        self.assertIn("[peer+'  '+label,where[0],where[1],'HP --','MP --']",s)

if __name__=='__main__':unittest.main()
