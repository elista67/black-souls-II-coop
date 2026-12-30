"""Static native gate and disposable launcher contract tests."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import portable_session as ps

ROOT=Path(__file__).resolve().parents[2]
NATIVE_REVERSE={
    'host':('bs2_coop_reverse_host_join','bs2_coop_reverse_wire','bs2_coop_reverse_preview'),
    'guest':('bs2_coop_reverse_owner','bs2_coop_reverse_departed_map'),
}
ORDINARY=('bs2_coop_probe','bs2_coop_event_interaction','bs2_coop_shared_event','bs2_coop_avatar',
          'bs2_coop_map','bs2_coop_guest_inventory','bs2_coop_dialogue','bs2_coop_guest_character','bs2_coop_solo')
ROLE={'host':('bs2_coop_host_attack','bs2_coop_guest_slot','bs2_coop_checkpoint'),
      'guest':('bs2_coop_native_preview','bs2_coop_follow_host')}
EXPECTED_REVERSE=('JOIN','ACTION','PARITY','ESCAPE','DEATH','PARTIAL','OWNER_ESCAPE','RAISE',
                  'SKILL14','ITEM1','OWNER_TERMINAL','RAISE34','SKILL15','SKILL25','SKILL28','SKILL30','SKILL9')

class ReversePortableGateTests(unittest.TestCase):
    def test_native_modules_guard_entire_file_before_any_executable_code(self):
        for role,names in NATIVE_REVERSE.items():
            actual=tuple(sorted(p.parent.name for p in (ROOT/role/'Mods').glob('bs2_coop_reverse_*/main.rb')))
            self.assertEqual(actual,tuple(sorted(names)))
            for name in names:
                with self.subTest(role=role,name=name):
                    lines=(ROOT/role/'Mods'/name/'main.rb').read_text(encoding='utf-8').splitlines()
                    self.assertEqual(lines[0],'# encoding: UTF-8')
                    code=[line for line in lines if line.strip() and not line.lstrip().startswith('#')]
                    self.assertEqual(code[0],"if ENV['BS2_REVERSE_JOIN_PRIVATE']=='1'")
                    self.assertTrue(code[1].startswith('module BS2CoopReverse'))
                    self.assertEqual(code[-1],'end')
                    self.assertGreater(len(code),10)

    def test_disposable_prepare_modes_environment_and_fingerprint(self):
        # No game execution or real game data; mocked compatible archive digest.
        self.assertEqual(set(ps.REVERSE_ENV),set(EXPECTED_REVERSE))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for role in ROLE:
                game=root/role;game.mkdir();(game/'Game.exe').touch()
                (game/'Game.rgss3a').write_bytes(b'disposable fixture')
                files={}
                for src in (ROOT/role/'Mods').glob('bs2_coop_*/main.rb'):
                    name=src.parent.name; folder=game/'Mods'/name;folder.mkdir(parents=True)
                    data=src.read_bytes(); (folder/'main.rb').write_bytes(data)
                    files[name]=hashlib.sha256(data).hexdigest()
                (game/'Mods'/'.bs2-coop-install.json').write_text(json.dumps({'role':role,'version':ps.BUILD_TAG.decode('ascii').removeprefix('BS2-coop-v'),'files':files}),encoding='utf-8')
                work=root/(role+'-work')
                inherited={'BS2_REVERSE_JOIN_PRIVATE':'1','BS2_REVERSE_UNRECOGNIZED_PRIVATE':'1',
                           'BS2_COOP_RESUME_GENERATION':'stale','BS2_COOP_CHECKPOINT_DIR':'stale',
                           'BS2_COOP_RESUME_ENGINE_SHA256':'stale','BS2_COOP_RESUME_ENGINE_SIZE':'stale',
                           'BS2_COOP_AUTO_JOIN':'1'}
                with patch.dict(os.environ,inherited),patch.object(ps,'digest_file',return_value=ps.EXPECTED_PATCHED):
                    _,_,ipc,env,normal=ps.prepare(game,work,role,False)
                    self.assertFalse(any(k.startswith('BS2_REVERSE_') and k.endswith('_PRIVATE') for k in env))
                    for key in ('BS2_COOP_RESUME_GENERATION','BS2_COOP_RESUME_ENGINE_SHA256','BS2_COOP_RESUME_ENGINE_SIZE','BS2_COOP_CHECKPOINT_DIR','BS2_COOP_AUTO_JOIN'):
                        self.assertNotIn(key,env)
                    self.assertEqual(normal,hashlib.sha256(ps.BUILD_TAG+b':'+ps.EXPECTED_PATCHED.encode('ascii')).hexdigest())
                    module=game/'Mods'/NATIVE_REVERSE[role][0]/'main.rb'
                    data=module.read_bytes();module.unlink()
                    with self.assertRaisesRegex(ValueError,'installed co-op'):
                        ps.prepare(game,work,role,True)
                    with self.assertRaisesRegex(ValueError,'installed co-op'):
                        ps.prepare(game,work,role,False)
                    module.write_bytes(data)
                    (ipc/'reverse-command.tsv').write_text('stale fixture')
                    _,_,_,env,reverse=ps.prepare(game,work,role,True)
                    self.assertNotEqual(reverse,normal)
                    self.assertEqual(reverse,hashlib.sha256(ps.BUILD_TAG+ps.REVERSE_BUILD_TAG+b':'+ps.EXPECTED_PATCHED.encode('ascii')).hexdigest())
                    self.assertEqual({k:v for k,v in env.items() if k.startswith('BS2_REVERSE_') and k.endswith('_PRIVATE')},
                                     {'BS2_REVERSE_'+k+'_PRIVATE':'1' for k in EXPECTED_REVERSE})
                    self.assertEqual((ipc/'reverse-command.tsv').read_text(),'')
                    self.assertTrue(all(ps.reverse_bridge_options(True).values()))
                    self.assertFalse(any(ps.reverse_bridge_options(False).values()))
