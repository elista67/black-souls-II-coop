"""Private host-native T4 transform protocol tests; no original game load."""
import asyncio
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from battle_command_ipc import parse_battle_command
from battle_input_queue import BattleInputQueue, encode_input
from battle_observation import BattleObservation, encode_observation
from bridge import run_bridge, write_atomic
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session

ROOT=Path(__file__).resolve().parents[2]
ONLINE={1,2}
HOST=[1,0,500,700,25,30,0,700]
GUEST=[201,1,350,400,15,20,0,900]
def enemy(ident,index=0):
    return [ident,index,100,800,20,50,0,200]

def start(obs,map_id=51,event_id=16,troop=4,guest_actor=201,declare=True):
    msg={'seq':obs.seq+1,'event':'start','troop':troop,'location':[map_id,20,24],
         'guest_actor':guest_actor}
    if declare:msg['transform_event']=event_id
    return obs.apply(msg)

def stats(obs,ident=5,rows=None,actors=None):
    if rows is None:rows=[enemy(ident)]
    if actors is None:actors=[HOST,GUEST]
    return obs.apply({'seq':obs.seq+1,'event':'stats','stats':{'actors':actors,'enemies':rows}})

def transform(obs,before=5,after=7,index=0,**changes):
    msg={'seq':obs.seq+1,'event':'transform','index':index,
         'from_enemy':before,'to_enemy':after}
    msg.update(changes)
    return obs.apply(msg)

def open_input(q,obs,rid=1):
    return q.open(1,{'input_id':rid,'actor':201,'options':[['skill',1,[0]]]},
                  obs,ONLINE)

def choose(q,obs,rid=1):
    return q.choose(2,{'input_id':rid,'kind':'skill','item':1,'target':0},
                    obs,ONLINE)

def finish(q,obs,rid=1,accepted=True):
    return q.finish(1,{'input_id':rid,'accepted':accepted},obs,ONLINE)


class TransformObservationTests(unittest.TestCase):
    def assert_rejected_unchanged(self,obs,fn):
        original=deepcopy(obs.snapshot(ONLINE))
        seq=obs.seq
        with self.assertRaises(CommandError):fn()
        self.assertEqual(obs.snapshot(ONLINE),original)
        self.assertEqual(obs.seq,seq)

    def test_exact_native_contexts_both_identities_and_reverse_change(self):
        for map_id,event_id in [(51,16),(53,19)]:
            with self.subTest(map_id=map_id,event_id=event_id):
                obs=BattleObservation()
                self.assertTrue(start(obs,map_id,event_id))
                self.assertFalse(obs.transform_stats_ready())
                self.assertEqual(obs.transform_snapshot(),{'event_id':event_id,'battle_seq':1,'seq':1,'index':0,'enemy_id':5})
                self.assertTrue(stats(obs))
                self.assertTrue(transform(obs))
                self.assertIsNone(obs.stats)
                self.assertFalse(obs.transform_stats_ready())
                self.assertEqual(obs.transform_snapshot()['seq'],3)
                self.assertTrue(stats(obs,7))
                self.assertTrue(obs.transform_stats_ready())
                self.assertTrue(transform(obs,7,5))
                self.assertTrue(stats(obs))
                marker=obs.transform_snapshot()
                self.assertEqual(marker,{'event_id':event_id,'battle_seq':1,'seq':5,'index':0,'enemy_id':5})
                self.assertIn(f'T\t{event_id}\t1\t5\t0\t5\n',encode_observation({'battle_observation':obs.snapshot(ONLINE)},'online',2))

    def test_unknown_troop_map_event_and_types_rejected_at_declaration(self):
        for map_id,event_id,troop in [(51,15,4),(53,16,4),(51,16,174),(47,7,4),
                                     (51,True,4),(51,None,4),(51,0,4),(51,'16',4)]:
            with self.subTest(map_id=map_id,event_id=event_id,troop=troop):
                obs=BattleObservation()
                self.assert_rejected_unchanged(obs,lambda:start(obs,map_id,event_id,troop))
        obs=BattleObservation()
        self.assert_rejected_unchanged(obs,lambda:obs.apply({'seq':1,'event':'start','troop':4,'transform_event':16}))

    def test_legacy_or_other_troop_cannot_claim_transform(self):
        for ctx in [(51,16,4),(51,13,1),(52,23,174)]:
            obs=BattleObservation();start(obs,*ctx,declare=False);stats(obs)
            self.assert_rejected_unchanged(obs,lambda:transform(obs))
            self.assertIsNone(obs.transform_snapshot())
            # Unrelated legacy observation behavior remains unchanged but
            # never produces a marker that authorizes native transform.
            stats(obs,7)
            self.assertIsNone(obs.transform_snapshot())
            self.assertNotIn('\nT\t',encode_observation({'battle_observation':obs.snapshot(ONLINE)},'online',2))

    def test_transform_requires_previous_roster_stats_and_exact_transition(self):
        obs=BattleObservation();start(obs)
        self.assert_rejected_unchanged(obs,lambda:transform(obs))
        stats(obs)
        for before,after,index in [(5,5,0),(7,5,0),(5,8,0),(5,174,0),(5,7,1),(5,7,True),
                                   (True,7,0),(5,False,0),('5',7,0),(5,7,-1)]:
            with self.subTest(before=before,after=after,index=index):
                self.assert_rejected_unchanged(obs,lambda:transform(obs,before,after,index))
        self.assert_rejected_unchanged(obs,lambda:transform(obs,seq=obs.seq))
        transform(obs)
        self.assert_rejected_unchanged(obs,lambda:transform(obs,7,5))
        stats(obs,7)
        self.assert_rejected_unchanged(obs,lambda:transform(obs,5,7))

    def test_raw_stats_cannot_transform_and_only_exact_one_index_allowed(self):
        obs=BattleObservation();start(obs);stats(obs)
        for rows in ([enemy(7)],[enemy(5,1)],[enemy(9)],[enemy(5),enemy(7,1)],[]):
            self.assert_rejected_unchanged(obs,lambda:stats(obs,rows=rows))
        transform(obs)
        for rows in ([enemy(5)],[enemy(7,2)],[enemy(7),enemy(7,1)],[]):
            self.assert_rejected_unchanged(obs,lambda:stats(obs,rows=rows))
        self.assertTrue(stats(obs,7))

    def test_late_join_retains_current_roster_and_start_generation_resets(self):
        obs=BattleObservation();start(obs,guest_actor=0);stats(obs,actors=[HOST])
        transform(obs);stats(obs,7,actors=[HOST])
        self.assertTrue(obs.apply({'seq':obs.seq+1,'event':'join','guest_actor':201}))
        stats(obs,7)
        self.assertEqual(obs.transform_snapshot()['enemy_id'],7)
        self.assertIn('T\t16\t1\t3\t0\t7',encode_observation({'battle_observation':obs.snapshot(ONLINE)},'online',2))
        obs.apply({'seq':obs.seq+1,'event':'end','result':0})
        self.assert_rejected_unchanged(obs,lambda:transform(obs,7,5))
        start(obs,map_id=53,event_id=19)
        self.assertEqual(obs.transform_snapshot()['seq'],obs.seq)
        self.assertEqual(obs.transform_snapshot()['battle_seq'],obs.seq)
        self.assertGreater(obs.transform_snapshot()['battle_seq'],1)
        self.assertEqual(obs.transform_snapshot()['enemy_id'],5)
        stats(obs)
        obs.apply({'seq':obs.seq+1,'event':'end','result':1})
        start(obs,troop=1,declare=False)
        self.assertIsNone(obs.transform_snapshot())
        self.assertEqual(obs.enemy_roster_seq,0)

    def test_encoder_rejects_malformed_or_other_context_marker(self):
        obs=BattleObservation();start(obs);stats(obs)
        snap=obs.snapshot(ONLINE)
        for changes in [{'index':1},{'index':False},{'enemy_id':174},{'event_id':15},{'seq':0},
                        {'seq':snap['seq']+1},{'seq':True},{'enemy_id':True},
                        {'battle_seq':0},{'battle_seq':2},{'battle_seq':True}]:
            broken=dict(snap,transform=dict(snap['transform'],**changes))
            with self.assertRaises(ValueError):encode_observation({'battle_observation':broken},'online',2)
        for changes in [{'troop':1},{'location':[47,20,24]}]:
            with self.assertRaises(ValueError):encode_observation({'battle_observation':dict(snap,**changes)},'online',2)

    def test_strict_new_command_grammar_and_legacy_start(self):
        self.assertEqual(parse_battle_command('battle_observe',['1','start','4','51','20','24','201','0','16']),
                         {'seq':1,'event':'start','troop':4,'location':[51,20,24],'guest_actor':201,'host_left':False,'transform_event':16})
        self.assertEqual(parse_battle_command('battle_observe',['3','transform','0','5','7']),
                         {'seq':3,'event':'transform','index':0,'from_enemy':5,'to_enemy':7})
        for args in (['3','transform','0','5'],['3','transform','0','5','7','8'],
                     ['3','transform','0.0','5','7'],['3','transform','0','False','7'],
                     ['1','start','4','51','20','24','201','2','16']):
            self.assertIsNone(parse_battle_command('battle_observe',args))
        legacy=parse_battle_command('battle_observe',['1','start','4','51','20','24','201','0'])
        self.assertNotIn('transform_event',legacy)


class TransformInputTests(unittest.TestCase):
    def test_selected_input_cannot_finish_after_native_transform_but_local_cancel_can(self):
        obs=BattleObservation();q=BattleInputQueue();start(obs);stats(obs)
        self.assertTrue(open_input(q,obs))
        self.assertTrue(choose(q,obs))
        self.assertIn('T\t1\n',encode_input({'battle_input':q.snapshot(ONLINE)},'online',2))
        transform(obs)
        with self.assertRaises(CommandError):finish(q,obs)
        with self.assertRaises(CommandError):choose(q,obs)
        self.assertTrue(finish(q,obs,accepted=False))
        with self.assertRaises(CommandError):open_input(q,obs,2)
        stats(obs,7)
        self.assertTrue(open_input(q,obs,2))
        self.assertEqual(q.snapshot(ONLINE)['roster_seq'],3)
        with self.assertRaises(CommandError):choose(q,obs,1)
        self.assertTrue(choose(q,obs,2));self.assertTrue(finish(q,obs,2))

    def test_pending_input_stale_even_when_native_enemy_cycles_back(self):
        obs=BattleObservation();q=BattleInputQueue();start(obs);stats(obs);open_input(q,obs)
        transform(obs);stats(obs,7);transform(obs,7,5);stats(obs)
        # Exact same ID5 and same numeric HP do not restore the old offer.
        with self.assertRaises(CommandError):choose(q,obs)
        self.assertTrue(finish(q,obs,accepted=False))
        self.assertTrue(open_input(q,obs,2))
        self.assertEqual(q.snapshot(ONLINE)['roster_seq'],5)

    def test_other_battle_input_wire_unchanged_and_marker_bool_rejected(self):
        obs=BattleObservation();q=BattleInputQueue();start(obs,troop=1,declare=False);stats(obs)
        open_input(q,obs)
        snap=q.snapshot(ONLINE)
        self.assertNotIn('roster_seq',snap)
        self.assertNotIn('\nT\t',encode_input({'battle_input':snap},'online',2))
        with self.assertRaises(ValueError):
            encode_input({'battle_input':dict(snap,roster_seq=True)},'online',2)


class NativeSourceContract(unittest.TestCase):
    def setUp(self):
        self.host=(ROOT/'host/Mods/bs2_coop_host_attack/main.rb').read_text(encoding='utf-8')
        self.guest=(ROOT/'guest/Mods/bs2_coop_native_preview/main.rb').read_text(encoding='utf-8')
        self.input=(ROOT/'guest/Mods/bs2_coop_battle_input_view/main.rb').read_text(encoding='utf-8')

    def test_two_role_local_db_gates_match_exact_reviewed_branch(self):
        marker='  def self.reviewed_t4_database?\n'
        def span(source):
            self.assertEqual(source.count(marker),1)
            start=source.index(marker)
            # This exact local method has only more deeply indented nested
            # block ends. Include its two-space method-level terminator, not
            # comments or helpers following it in either role's source file.
            end=source.index('\n  end\n',start)+len('\n  end\n')
            return source[start:end]
        self.assertEqual(span(self.host),span(self.guest))
        # Verify the boundary still detects a real change near the end of
        # the reviewed native contract, even after nested block closes.
        guard='[4,1,2,3,true,false,false]'
        changed=span(self.guest).replace(guard,'[4,1,2,4,true,false,false]',1)
        self.assertNotEqual(changed,span(self.guest))
        self.assertNotEqual(span(self.host),span(self.guest.replace(span(self.guest),changed,1)))
        self.assertIn('[[5,false]]',span(self.host))
        self.assertIn('[336,1,[0,7]]',span(self.host))
        self.assertIn('[336,1,[0,5]]',span(self.host))
        self.assertIn('[[51,16],[53,19]]',self.host)
        self.assertIn('BS2CoopSolo.original_event?(origin[0],id,4)',self.host)

    def test_host_wraps_original_troop_command_and_fences_old_action(self):
        body=self.host.split('def command_336(*args,&block)',1)[1].split('    end',1)[0]
        self.assertLess(body.index('capture_t4_transform(self)'),body.index('bs2_t4_orig_command_336'))
        self.assertLess(body.index('bs2_t4_orig_command_336'),body.index('observe_t4_transform(proof)'))
        self.assertIn('instance_variable_get(:@interpreter).equal?(interpreter)',self.host)
        self.assertIn('params[1]==(enemy.state?(44) ? 7 : 5)',self.host)
        self.assertIn('$game_troop.members[0].equal?(enemy)',self.host)
        self.assertIn('observe(:transform,[\'transform\',0,before,target])',self.host)
        self.assertIn('[e.index,e.enemy_id,e.alive?]',self.host)
        self.assertIn('@t4_transform_count',self.host)

    def test_guest_calls_native_transform_only_after_marker_check_same_object(self):
        body=self.guest.split('  def apply_t4_transform(snap)',1)[1].split('  def apply_snapshot(snap)',1)[0]
        self.assertLess(body.index('Unreviewed native transform marker'),body.index('enemy.transform('))
        self.assertLess(body.index('Transform already applied or stale'),body.index('enemy.transform('))
        self.assertIn('$game_troop.members[0].equal?(enemy)',body)
        self.assertLess(body.index('Unexpected mirror enemy actions'),body.index('enemy.transform('))
        self.assertIn("@t4_marker[:battle_seq]!=proof[:battle_seq]",body)
        self.assertNotIn('$game_troop.setup',body)
        self.assertNotIn('clear_states',body)
        self.assertNotIn('recover_all',body)
        self.assertIn("stats[1].count{|row|row.start_with?(\"E\\t\")}==1",self.guest)
        self.assertIn('state[:roster_seq]!=@t4_marker[:seq]',self.guest)
        self.assertIn('guest_input_alive?(state[:actor],state[:roster_seq])',self.input)


class TransformBridgeTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_authoritative_marker_and_no_pretransform_action(self):
        session=Session()
        server=await asyncio.start_server(session.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=server.sockets[0].getsockname()[1]
        runs=ROOT/'test-runs';runs.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='bridge-',dir=runs) as base:
            p=Path(base);a=p/'host';b=p/'guest';a.mkdir();b.mkdir()
            ra=asyncio.Event();rb=asyncio.Event()
            ta=asyncio.create_task(run_bridge('127.0.0.1',port,'Host',a,ready=ra))
            tb=None
            async def wait(path,text):
                async def poll():
                    while True:
                        try:
                            if text in path.read_text(encoding='ascii'):return
                        except OSError:pass
                        await asyncio.sleep(.035)
                await asyncio.wait_for(poll(),6)
            async def command(folder,row,request,status='changed'):
                write_atomic(folder/'command.tsv',row+'\n')
                await wait(folder/'receipt.tsv',request+'\t'+status)
            def rows(ident):
                return '|'.join(','.join(map(str,row)) for row in [HOST,GUEST])+'\t'+','.join(map(str,enemy(ident)))
            try:
                await asyncio.wait_for(ra.wait(),6)
                tb=asyncio.create_task(run_bridge('127.0.0.1',port,'Guest',b,ready=rb))
                await asyncio.wait_for(rb.wait(),6)
                await command(a,'s1\tbattle_observe\t1\tstart\t4\t51\t20\t24\t201\t0\t16','s1')
                await command(a,'s2\tbattle_observe\t2\tstats\t'+rows(5),'s2')
                await wait(b/'battle-observation.tsv','T\t16\t1\t1\t0\t5\n')
                await command(a,'o1\tbattle_input_open\t1\t201\tskill:1:0','o1')
                await wait(b/'battle-input.tsv','T\t1\n')
                await command(b,'fake\tbattle_observe\t3\ttransform\t0\t5\t7','fake','rejected')
                self.assertEqual(session.observed_battle.seq,2)
                await command(a,'s3\tbattle_observe\t3\ttransform\t0\t5\t7','s3')
                await wait(b/'battle-observation.tsv','T\t16\t1\t3\t0\t7\n')
                self.assertIsNone(session.observed_battle.stats)
                await command(b,'stale\tbattle_input_choose\t1\tskill\t1\t0','stale','rejected')
                await command(a,'c1\tbattle_input_finish\t1\tfalse','c1')
                await command(a,'bad\tbattle_observe\t4\tstats\t'+rows(5),'bad','rejected')
                self.assertEqual(session.observed_battle.seq,3)
                await command(a,'s4\tbattle_observe\t4\tstats\t'+rows(7),'s4')
                await wait(b/'battle-stats.tsv','E\t7\t0\t100\t800')
                await command(a,'o2\tbattle_input_open\t2\t201\tskill:1:0','o2')
                await wait(b/'battle-input.tsv','T\t3\n')
                await command(b,'g2\tbattle_input_choose\t2\tskill\t1\t0','g2')
                await command(a,'c2\tbattle_input_finish\t2\ttrue','c2')
                await command(a,'s5\tbattle_observe\t5\ttransform\t0\t7\t5','s5')
                await command(a,'s6\tbattle_observe\t6\tstats\t'+rows(5),'s6')
                await wait(b/'battle-observation.tsv','T\t16\t1\t5\t0\t5\n')
                await wait(b/'battle-stats.tsv','E\t5\t0\t100\t800')
                self.assertTrue(session.observed_battle.transform_stats_ready())
            finally:
                tasks=[ta]+([tb] if tb is not None else [])
                for task in tasks:task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                server.close();await server.wait_closed();await session.close()

if __name__=='__main__':unittest.main()
