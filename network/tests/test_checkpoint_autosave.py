"""Opt-in native idle autosave contract. No native game is started."""
import asyncio
import os
import sys
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from gameplay import CommandError
from checkpoint_idle import NativeIdle,read_native_idle,FRESH,STABLE
from checkpoint_repo import CheckpointRepository
from bridge import run_bridge,write_atomic
from server import Session,Player
from protocol import MAX_FRAME
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from launcher import launch_plan
import portable_session as ps

ROOT=Path(__file__).resolve().parents[2]
RULES={'ss.51.14.D':'bool'}
GEN='coop-20261229012345-12345678'
BAG={'gold':65,'entries':[['item',21,2]]}
CHAR={'template':10,'class_id':1,'level':12,'exp':100,'hp':20,'mp':5,'tp':0,'equips':[[0,'none',0]]}

class IdlePolicyTests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.idle=NativeIdle(lambda:self.now)
    def heartbeat(self,idle=True):
        self.idle.report(1,idle);self.idle.report(2,idle)
    def stable(self):
        self.heartbeat()
        while self.now<STABLE:
            self.now+=.25;self.heartbeat()
    def test_require_both_continuously_fresh_until_stable(self):
        self.idle.report(1,True);self.assertFalse(self.idle.ready())
        self.heartbeat()
        while self.now<STABLE-.25:
            self.now+=.25;self.heartbeat()
            self.assertFalse(self.idle.ready())
        self.now+=.25;self.heartbeat();self.assertTrue(self.idle.ready())
    def test_busy_and_disconnect_reset_full_window(self):
        self.stable()
        self.idle.report(2,False);self.assertFalse(self.idle.ready())
        self.idle.report(2,True);self.assertFalse(self.idle.ready())
        self.idle.disconnect(1);self.assertFalse(self.idle.ready())
        self.idle.report(1,True);self.assertFalse(self.idle.ready())
    def test_stalled_or_reconnect_gap_fails_closed(self):
        self.stable();self.now+=FRESH+.01
        self.assertFalse(self.idle.ready())
        self.heartbeat();self.assertFalse(self.idle.ready())
        self.now=-1;self.assertFalse(self.idle.ready())
    def test_invalid_report(self):
        for slot,value in ((3,True),(1,1),(2,'true'),(2,None)):
            with self.assertRaises(CommandError):self.idle.report(slot,value)

class NativeIdleIPC(unittest.TestCase):
    def test_bounded_exact_ascii_and_timestamp(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'heartbeat.tsv'
            self.assertIsNone(read_native_idle(p))
            for bad in (b'',b'BS2CHECKPOINTIDLE1\t1\t1',b'BS2CHECKPOINTIDLE1\t0\t1\n',
                        b'BS2CHECKPOINTIDLE1\t1\t2\n',b'BS2CHECKPOINTIDLE1\t1\t1\nextra',
                        b'BS2CHECKPOINTIDLE1\t12345678901234567\t1\n',b'x'*65):
                p.write_bytes(bad);self.assertIsNone(read_native_idle(p))
            for seq,state in ((1,True),(2,False)):
                p.write_bytes(f'BS2CHECKPOINTIDLE1\t{seq}\t{int(state)}\n'.encode())
                self.assertEqual(read_native_idle(p),(seq,state))
            now=time.time();os.utime(p,(now-2,now-2));self.assertIsNone(read_native_idle(p))
            os.utime(p,(now+2,now+2));self.assertIsNone(read_native_idle(p))

def make_session(enabled=True):
    s=Session(progress_rules=RULES,autosave_enabled=enabled)
    s.progress.patch(0,[['ss.51.14.D',True]])
    s.guest_bag.seed(BAG);s.guest_character.seed(CHAR)
    return s
def stage(repo,gen=GEN):
    repo.path(gen,'.rvdata2').write_bytes(b'local opaque test checkpoint only')
    write_atomic(repo.path(gen,'.tsv'),
        f'BS2CHECKPOINT1\t{gen}\t51\t18\t46\t201\t1\n'
        'F\tss.51.14.D\t1\nG\t65\nB\titem\t21\t2\n'
        'P\t10\t1\t12\t100\t20\t5\t0\nE\t0\tnone\t0\n')

class ServerIdleCommit(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.repo=CheckpointRepository(Path(self.temp.name),RULES)
        self.s=make_session()
        self.s.players={i:Player(i,'test','unused',object()) for i in (1,2)}
        self.now=0
        self.s.native_idle=NativeIdle(lambda:self.now)
        stage(self.repo)
    def tearDown(self):self.temp.cleanup()
    def ready(self):
        for _ in range(17):
            for slot in (1,2):
                changed=self.s.command(self.s.players[slot],{'type':'checkpoint_native_idle','request_id':'q','idle':True})
                self.assertFalse(changed)
            self.now+=.25
        self.assertTrue(self.s.autosave_ready())
    async def test_unavailable_then_exact_commit(self):
        with self.assertRaisesRegex(ValueError,'not idle'):await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertFalse(self.repo.path(GEN,'.json').exists())
        self.ready()
        value=await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertEqual(value,self.repo.load(GEN))
        self.assertEqual(value['guest_character'],CHAR)
    async def test_busy_even_when_both_heartbeats_report_idle(self):
        self.ready()
        def mutations():
            yield ('observed',self.s.observed_battle,'state','active')
            yield ('dialogue',self.s.dialogue,'value',{})
            yield ('battle_input',self.s.battle_input,'pending',{})
            yield ('solo',self.s.solo,'record',{'id':1,'phase':'active','kind':'encounter','created':time.monotonic()})
        for name,obj,attr,value in mutations():
            with self.subTest(name=name):
                original=getattr(obj,attr);setattr(obj,attr,value)
                try:
                    self.assertFalse(self.s.autosave_ready())
                    with self.assertRaisesRegex(ValueError,'not idle'):await self.s.commit_local_checkpoint(self.repo,GEN)
                    self.assertFalse(self.repo.path(GEN,'.json').exists())
                finally:setattr(obj,attr,original)
        self.s.guest_character.value['hp']=0
        self.assertFalse(self.s.autosave_ready())
        with self.assertRaisesRegex(ValueError,'not idle'):await self.s.commit_local_checkpoint(self.repo,GEN)
    async def test_disconnect_and_stale_metadata_rejected(self):
        self.ready()
        self.s.players[2].writer=None
        self.s._disconnect_state(2)
        with self.assertRaisesRegex(ValueError,'not idle'):await self.s.commit_local_checkpoint(self.repo,GEN)
        self.s.players[2].writer=object();self.ready()
        self.s.progress.patch(1,[['ss.51.14.D',False]])
        with self.assertRaisesRegex(ValueError,'stale'):await self.s.commit_local_checkpoint(self.repo,GEN)
        self.assertFalse(self.repo.path(GEN,'.json').exists())
    def test_host_only_query_and_default_off(self):
        self.ready()
        q={'type':'checkpoint_ready','request_id':'q'}
        self.assertEqual(self.s.world_query(q,1),{'type':'checkpoint_ready','ready':True})
        with self.assertRaises(CommandError):self.s.world_query(q,2)
        self.s.autosave_enabled=False
        self.assertFalse(self.s.world_query(q,1)['ready'])
        self.assertFalse(Session().autosave_enabled)
        self.assertFalse(self.s.world_query({'type':'checkpoint_monitor','request_id':'q'},2)['enabled'])
        self.s.autosave_enabled=True
        self.assertTrue(self.s.world_query({'type':'checkpoint_monitor','request_id':'q'},2)['enabled'])
        for msg in ({'type':'checkpoint_native_idle','idle':True},{'type':'checkpoint_native_idle','request_id':'q','idle':1},
                    {'type':'checkpoint_native_idle','request_id':'q','idle':True,'slot':2}):
            with self.assertRaises(CommandError):self.s.command(self.s.players[1],msg)

class PortableOptIn(unittest.TestCase):
    def test_host_opt_in_only_and_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            g=Path(d)/'game';g.mkdir();(g/'Game.exe').touch()
            self.assertFalse(launch_plan('host',g,'','127.0.0.1','host','').autosave)
            self.assertTrue(launch_plan('host',g,'','127.0.0.1','host','',autosave=True).autosave)
            for role,value in (('guest',True),('host',1)):
                with self.assertRaises(ValueError):launch_plan(role,g,'','127.0.0.1','player','',autosave=value)
    def test_inherited_flags_not_used(self):
        with tempfile.TemporaryDirectory() as d:
            from test_release_install_gate import make_game
            root=Path(d)
            for role in ('host','guest'):
                game=root/role
                make_game(game,role)
                with patch.dict(os.environ,{'BS2_COOP_AUTOSAVE':'1','BS2_COOP_IDLE_REPORTING':'1'}),patch.object(ps,'game_fingerprint',return_value='a'*64):
                    _,_,ipc,env,_=ps.prepare(game,root/'work',role)
                    self.assertNotIn('BS2_COOP_AUTOSAVE',env)
                    self.assertNotIn('BS2_COOP_IDLE_REPORTING',env)
                    self.assertEqual((ipc/'checkpoint-idle.tsv').read_text(),'')
                    self.assertEqual((ipc/'checkpoint-autosave.tsv').read_text(),'')
                    self.assertEqual((ipc/'checkpoint-monitor.tsv').read_text(),'')
    def test_host_env_pins_autosave_only_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);game=root/'game';game.mkdir();(game/'Game.exe').touch()
            work=root/'work'
            for enabled in (False,True):
                plan=launch_plan('host',game,work,'127.0.0.1','host','',autosave=enabled)
                env={}
                prepared=(game,work,work/'ipc',env,'a'*64)
                with patch('portable_session.prepare',return_value=prepared),patch('portable_session.asyncio.start_server',side_effect=RuntimeError('stop before listen')),patch('portable_session.subprocess.Popen') as launch:
                    with self.assertRaisesRegex(RuntimeError,'stop before listen'):asyncio.run(ps.host(plan,''))
                self.assertEqual(env.get('BS2_COOP_AUTOSAVE'), '1' if enabled else None)
                self.assertEqual(env.get('BS2_COOP_IDLE_REPORTING'), '1' if enabled else None)
                self.assertNotIn('BS2_COOP_RESUME_GENERATION',env)
                launch.assert_not_called()
    def test_native_static_guards(self):
        for role in ('host','guest'):
            text=(ROOT/role/'Mods/bs2_coop_probe/main.rb').read_text(encoding='utf-8')
            for term in ('BS2_COOP_IDLE_REPORTING','scene_changing?','BS2Progress.safe_map?',
                         '$game_party.in_battle','$game_party.leader.hp>0','event.starting',
                         'BS2CoopSolo.state', 'BS2CoopDialogue.read_state','!event[:intent]',
                         'BS2CoopGuestCharacter.capture','BS2CoopProbe.report_checkpoint_idle(false)',
                         'def self.checkpoint_tick'):
                self.assertIn(term,text)
        text=(ROOT/'host/Mods/bs2_coop_checkpoint/main.rb').read_text(encoding='utf-8')
        auto=text.split('  def self.autosave_tick\n',1)[1].split('  def self.save\n',1)[0]
        self.assertIn("ENV['BS2_COOP_AUTOSAVE']=='1'",auto)
        self.assertIn('BS2CoopProbe.checkpoint_idle? && writer_idle?',auto)
        self.assertIn('now+300',auto);self.assertIn('>=24',auto);self.assertIn('gen=save',auto)
        self.assertNotIn('restore(',auto);self.assertNotIn('save_game(',auto);self.assertNotIn('File.delete',auto)

class BridgeIdleIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_default_off_guest_reports_no_native_heartbeat(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ipc=root/'guest';ipc.mkdir()
            s=make_session(False)
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1]
            from client import Client
            host=Client();guest_task=None
            try:
                await host.connect('127.0.0.1',port,'Host')
                ready=asyncio.Event()
                guest_task=asyncio.create_task(run_bridge('127.0.0.1',port,'Guest',ipc,ready=ready,
                    checkpoint_idle_reporting=True,resume_token_file=root/'guest-token.txt'))
                await asyncio.wait_for(ready.wait(),3)
                self.assertEqual((ipc/'checkpoint-monitor.tsv').read_text(),'BS2CHECKPOINTMONITOR1\toff\n')
                for i in range(3):
                    write_atomic(ipc/'checkpoint-idle.tsv',f'BS2CHECKPOINTIDLE1\t{i+1}\t1\n')
                    await asyncio.sleep(.2)
                self.assertEqual(s.native_idle.rows,{})
                self.assertFalse(guest_task.done())
            finally:
                if guest_task:
                    guest_task.cancel();await asyncio.gather(guest_task,return_exceptions=True)
                await host.close();listener.close();await listener.wait_closed();await s.close()

    async def test_both_fresh_and_commit_then_guest_busy_and_replay_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);host=root/'host';guest=root/'guest';host.mkdir();guest.mkdir()
            repo=CheckpointRepository(root/'repo',RULES)
            s=make_session()
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1]
            hr=asyncio.Event();gr=asyncio.Event()
            htask=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',host,ready=hr,checkpoint_repo=repo,
                         checkpoint_commit=s.commit_local_checkpoint,checkpoint_idle_reporting=True,autosave_enabled=True,resume_token_file=root/'host-token.txt'))
            gtask=None;heart=None;guest_mode=True;seq=0;freeze=False
            async def heartbeat():
                nonlocal seq
                while True:
                    seq+=1
                    write_atomic(host/'checkpoint-idle.tsv',f'BS2CHECKPOINTIDLE1\t{seq}\t1\n')
                    if not freeze:
                        write_atomic(guest/'checkpoint-idle.tsv',f'BS2CHECKPOINTIDLE1\t{seq}\t{int(guest_mode)}\n')
                    await asyncio.sleep(.2)
            async def waittext(path,predicate):
                for _ in range(160):
                    if htask.done():htask.result()
                    if gtask and gtask.done():gtask.result()
                    if path.exists() and predicate(path.read_text()):return
                    await asyncio.sleep(.05)
                self.fail('idle/status timeout')
            try:
                await asyncio.wait_for(hr.wait(),3)
                gtask=asyncio.create_task(run_bridge('127.0.0.1',port,'Guest',guest,ready=gr,checkpoint_idle_reporting=True,
                                                    resume_token_file=root/'guest-token.txt'))
                await asyncio.wait_for(gr.wait(),3)
                self.assertEqual((host/'checkpoint-monitor.tsv').read_text(),'BS2CHECKPOINTMONITOR1\ton\n')
                self.assertEqual((guest/'checkpoint-monitor.tsv').read_text(),'BS2CHECKPOINTMONITOR1\ton\n')
                heart=asyncio.create_task(heartbeat())
                status=host/'checkpoint-autosave.tsv';result=host/'checkpoint-result.tsv'
                await waittext(status,lambda v:v=='BS2AUTOSAVE1\tready\n')
                stage(repo)
                await waittext(result,lambda v:v==GEN+'\tcommitted\n')
                self.assertEqual(repo.latest()['generation'],GEN)
                guest_mode=False
                await waittext(status,lambda v:v=='BS2AUTOSAVE1\tbusy\n')
                rejected='coop-20261229012346-12345678';stage(repo,rejected)
                await waittext(result,lambda v:v.startswith(rejected+'\trejected\t'))
                self.assertFalse(repo.path(rejected,'.json').exists())
                guest_mode=True
                await waittext(status,lambda v:v=='BS2AUTOSAVE1\tready\n')
                freeze=True
                await waittext(status,lambda v:v=='BS2AUTOSAVE1\tbusy\n')
                # A touched old idle row cannot renew its server lease.
                for _ in range(5):
                    os.utime(guest/'checkpoint-idle.tsv',None);await asyncio.sleep(.2)
                self.assertFalse(s.autosave_ready())
                self.assertFalse(repo.path(rejected,'.json').exists())
            finally:
                tasks=[t for t in (heart,gtask,htask) if t]
                for t in tasks:t.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()

if __name__=='__main__':unittest.main()
