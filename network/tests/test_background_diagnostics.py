import os,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from background_diagnostics import Sample,Report,MAX_COUNTER,parse,sample,classify,observe,render
from partner_hud import PeerDisplay,read_local,TTL as HUD_TTL
from map_signals import MapSignals,TTL as SIGNAL_TTL
from map_signal_ipc import read_signal_command,encode_signals

def samp(gfx,m=0,b=0,scene='map',epoch='testboot',stamp=100):
    return Sample(epoch,gfx,m,b,scene,stamp)

class UpdateDiagnosticTest(unittest.TestCase):
    def test_strict_row_and_counter_bounds(self):
        raw=b'BS2BG1\ttestboot\t100\t90\t0\tmap\n'
        self.assertEqual(parse(raw,1),samp(100,90,stamp=1))
        for bad in (raw[:-1],raw+b'extra\n',raw.replace(b'testboot',b'../name'),
                    raw.replace(b'map',b'192.168.1.5'),raw.replace(b'100',str(MAX_COUNTER+1).encode()),
                    raw.replace(b'100',b'-1'),raw.replace(b'100',b'NaN'),b'X'*161):
            self.assertIsNone(parse(bad,1))

    def test_status_distinguishes_scene_callback_from_graphics_and_restarts(self):
        first=samp(100,80)
        self.assertEqual(classify(first,samp(180,160,stamp=101)),Report('map-progress','map',80))
        self.assertEqual(classify(first,samp(180,80,stamp=101)),Report('graphics-only','map',80))
        self.assertEqual(classify(first,samp(180,80,scene='menu',stamp=101)),Report('graphics-only','menu',80))
        self.assertEqual(classify(samp(100,0,9,'battle'),samp(120,0,29,'battle',stamp=101)),
                         Report('battle-progress','battle',20))
        self.assertEqual(classify(first,first),Report('no-new-update'))
        self.assertEqual(classify(first,samp(10,8,stamp=101)),Report('runtime-changed'))
        self.assertEqual(classify(first,samp(180,160,epoch='newboot',stamp=101)),Report('runtime-changed'))
        self.assertEqual(classify(first,None),Report('insufficient-samples'))
        self.assertEqual(classify(None,first),Report('insufficient-samples'))

    def test_selected_file_only_no_old_future_hardlink_or_reparse(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ipc=root/'Mods'/'bs2_coop_probe';ipc.mkdir(parents=True)
            file=ipc/'engine-heartbeat.tsv'
            self.assertIsNone(sample(root))
            file.write_bytes(b'BS2BG1\ttestboot\t123\t120\t0\tmap\n')
            stamp=file.stat().st_mtime_ns
            self.assertEqual(sample(root,stamp),samp(123,120,stamp=stamp))
            self.assertIsNone(sample(root,stamp-1))
            self.assertIsNone(sample(root,stamp+3_000_000_000))
            # Hard links must not allow a heartbeat to refer to another file.
            second=ipc/'mock-external.tmp';os.link(file,second)
            self.assertIsNone(sample(root,stamp))
            second.unlink()
            file.write_bytes(b'x'*161)
            self.assertIsNone(sample(root,file.stat().st_mtime_ns))

    def test_two_samples_no_private_data_in_report(self):
        samples=iter([samp(1,1),samp(41,40,stamp=101)])
        result=observe('unused-private-path',2,sleep=lambda _:None,reader=lambda _:next(samples))
        self.assertEqual(result.status,'map-progress')
        text=render(result);self.assertNotIn('testboot',text);self.assertNotIn('unused-private-path',text)
        with self.assertRaises(ValueError):observe('unused',500,sleep=lambda _:None)

class PausedEngineDisplayTest(unittest.TestCase):
    def test_existing_hud_and_signal_expire_while_bridge_remains_online(self):
        # Both sockets stay connected and accepted server positions stay the same.
        players={1:SimpleNamespace(writer=object(),pos={'map_id':51,'x':22,'y':33}),
                 2:SimpleNamespace(writer=object(),pos={'map_id':51,'x':24,'y':33})}
        clock=[100.]
        state=MapSignals(clock=lambda:clock[0])
        self.assertTrue(state.submit(2,{'type':'signal_send','request_id':'request1','signal_id':'signal1',
                                       'signal_kind':'here','map_id':51,'x':24,'y':33},players))
        hud=PeerDisplay()
        snapshot={'players':[{'id':2,'online':True}]}
        hud.presence(snapshot,1)
        self.assertTrue(hud.receive({'type':'hud_peer','role':2,
          'data':{'map_id':51,'x':24,'y':33,'hp':5,'mhp':10,'mp':3,'mmp':5}},1,now=100.))
        def signal_row():return encode_signals('online',1,state.status(1,{'type':'signal_status','request_id':'poll'},players))
        self.assertIn('BS2HUD1\tonline\t1\n51\t24\t33\t5\t10\t3\t5\n',hud.encode('online',1,now=clock[0]))
        self.assertIn('here\t51\t24\t33\t8000',signal_row())
        # Minimized or paused engine doesn't publish new map data, but repeated
        # cached network snapshots must NOT renew peer HUD freshness.
        clock[0]+=HUD_TTL+.01
        hud.presence(snapshot,1)
        self.assertEqual(hud.encode('online',1,now=clock[0]),'BS2HUD1\tstale\t1\n')
        self.assertIn('here',signal_row()) # a real prior cue still valid until TTL
        clock[0]=100.+SIGNAL_TTL+.01
        self.assertEqual(signal_row(),'BS2SIGNAL1\tonline\t1\n')
        self.assertEqual(hud.encode('online',1,now=clock[0]),'BS2HUD1\tstale\t1\n')
        # Old local output cannot be treated as a fresh report or key after a pause.
        with tempfile.TemporaryDirectory() as d:
            local=Path(d)/'hud-local.tsv';local.write_bytes(b'BS2HUDLOCAL1\t51\t24\t33\t5\t10\t3\t5\n')
            stamp=local.stat().st_mtime_ns
            self.assertIsNone(read_local(local,stamp,now_ns=stamp+1))
            self.assertIsNone(read_local(local,now_ns=stamp+int(HUD_TTL*1e9)))
            cmd=Path(d)/'signal-command.tsv';cmd.write_bytes(b'BS2SIGNAL1\told1\there\t51\t24\t33\n')
            self.assertIsNone(read_signal_command(cmd,now=cmd.stat().st_mtime+2.01))
        # Fresh data after resuming restores HUD, not the expired cue.
        self.assertTrue(hud.receive({'type':'hud_peer','role':2,
          'data':{'map_id':51,'x':25,'y':33,'hp':4,'mhp':10,'mp':3,'mmp':5}},1,now=clock[0]))
        self.assertIn('51\t25\t33\t4',hud.encode('online',1,now=clock[0]))
        self.assertEqual(signal_row(),'BS2SIGNAL1\tonline\t1\n')

if __name__=='__main__':unittest.main()
