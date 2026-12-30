import asyncio,tempfile,unittest,copy
from client import Client
from connection_errors import ConnectionFailure
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES

class ReverseBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_separate_observation_escrow_permit_input_hold(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'host';b=root/'guest';a.mkdir();b.mkdir()
            s=Session(reverse_enabled=True,progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES)
            s.guest_bag.seed({'gold':100,'entries':[]})
            s.guest_character.seed({'template':10,'class_id':9,'level':4,'exp':150,'hp':100,'mp':3,'tp':0,'equips':[[0,'weapon',2]]})
            listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
            port=listener.sockets[0].getsockname()[1];tasks=[]
            async def wait_cond(predicate):
                async def poll():
                    while not predicate():
                        for task in tasks:
                            if task.done():task.result()
                        await asyncio.sleep(.05)
                    return predicate()
                return await asyncio.wait_for(poll(),10)
            async def wait(path,needle):
                return await wait_cond(lambda:path.read_text(encoding='ascii') if path.exists() and needle in path.read_text(encoding='ascii') else None)
            async def cmd(folder,req,row,kind='reverse',receipt='changed'):
                path=folder/(kind+'-command.tsv')
                write_atomic(path,req+'\t'+row+'\n')
                return await wait(folder/(kind+'-receipt.tsv'),req+'\t'+receipt)
            try:
                write_atomic(a/'reverse-command.tsv','OLD\treverse_observe\t1\t1\tstart\t1\t51\t18\t46\t10\n')
                for name,folder in [('Host',a),('Guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,solo_enabled=True,reverse_enabled=True)))
                    await asyncio.wait_for(ready.wait(),5)
                write_atomic(a/'position.tsv','51\t18\t40\t2\n')
                write_atomic(b/'position.tsv','51\t18\t46\t2\n')
                await wait_cond(lambda:all(p.pos for p in s.players.values()) and len(s.players)==2)
                await cmd(b,'S1','request\t51\t13\t1\t1\t1',kind='solo')
                await cmd(a,'S2','approve\t1\t1\t1\t1',kind='solo')
                await wait(b/'reverse-status.tsv','BS2REVERSE1\tonline\t2\t1\tavailable')
                await cmd(b,'R1','reverse_observe\t1\t1\tstart\t1\t51\t18\t46\t10')
                await cmd(b,'R2','reverse_observe\t1\t2\tstats\t10,0,100,100,3,10,0,800\t1,0,40,100,0,0,0,800')
                await wait(a/'reverse-status.tsv','BS2REVERSE1\tonline\t1\t1\twatching')
                await wait(a/'reverse-stats.tsv','A\t10\t0\t100')
                self.assertEqual(s.observed_battle.seq,0)
                write_atomic(a/'position.tsv','51\t18\t41\t2\n')
                await wait_cond(lambda:s.players[1].pos['y']==41)
                await cmd(a,'H1','reverse_offer\t1\t2\t0\t1\t1\t11\t9\t5\t150\t80\t3\t0\nC\t0\tW\t2\nP\t100\t10\t20\t20\t20\t20\t20\t20\nS\t1\t2\t33\nL\t33\nF\t1\t2\t1')
                await cmd(a,'H2','reverse_offer_bag\t1\t1\t75\nB\tI\t1\t3')
                await wait(b/'reverse-bag-state.tsv','I\t1\t3')
                await wait(b/'reverse-character-state.tsv','C\t0\tW\t2')
                await cmd(b,'G1','reverse_ready\t1\t1\t2\t1\t202\t1\t11\t9\t5\t150\t80\t3\t0\nC\t0\tW\t2\nP\t100\t10\t20\t20\t20\t20\t20\t20\nS\t1\t2\t33\nL\t33\nF\t1\t2\t1')
                await wait(a/'reverse-status.tsv','\tpermitted\t1\t2\t1\t10\t202')
                await cmd(b,'G2','reverse_observe\t1\t3\tstats\t10,0,100,100,3,10,0,800|202,1,80,100,3,10,0,900\t1,0,40,100,0,0,0,800')
                await cmd(b,'G3','reverse_join_applied\t1\t1\t3\t202\t1')
                await wait(a/'reverse-observation.tsv','P\t51\t18\t46\t202')
                await wait(a/'reverse-status.tsv','\tjoined\t1\t2\t1\t10\t202')
                opts=';'.join('skill:'+str(i)+':0' for i in range(1,65))
                await cmd(b,'G4','reverse_input_open\t1\t1\t4\t1\t202\t'+opts)
                out=await wait(a/'reverse-input.tsv','O\tskill\t64\t0')
                self.assertEqual(sum(row.startswith('O\t') for row in out.splitlines()),64)
                await cmd(a,'H3','reverse_input_choose\t1\t1\t4\t1\tskill\t64\t0')
                await wait(b/'reverse-input.tsv','S\tskill\t64\t0')
                await cmd(b,'G5','reverse_input_finish\t1\t1\t4\t1\ttrue')
                await cmd(b,'G6','reverse_observe\t1\t5\taction\tactor\t202\t64')
                await cmd(b,'G7','reverse_observe\t1\t6\tstats\t10,0,90,100,3,10,0,0|202,1,79,100,2,10,0,0\t1,0,0,100,0,0,0,0')
                await cmd(b,'G8','reverse_observe\t1\t7\tend\t0')
                await wait(a/'reverse-status.tsv','\tsettlement_required\t1')
                self.assertEqual(s.observed_battle.seq,0)
                self.assertEqual(s.solo.current()['phase'],'active')
                self.assertEqual(s.progress.values,{})
                self.assertEqual(s.reverse.offer['bag']['gold'],75)
                self.assertEqual(s.reverse.observed.result,0)
                await cmd(b,'G9','reverse_settle_host\t1\t1\t7\t0\t1\t1\t11\t9\t5\t180\t79\t2\t0\t125\nC\t0\tW\t2\nB\tI\t1\t3')
                await wait(a/'reverse-settlement.tsv','\tsettlement_required\t1\t0\t0\t0\t1\t1')
                self.assertEqual(s.progress.revision,0)
                await cmd(b,'GA','reverse_settle_guest\t1\t1\t7\t0\t1\t1\t10\t9\t4\t180\t90\t3\t0\t150\nC\t0\tW\t2')
                await wait(a/'reverse-result-host.tsv','BS2REVRESULT1\tonline\t1\t1\t1\t7\t0\t1\t2\t2\t11\t9\t5\t180\t79\t2\t0\t125')
                await wait(b/'reverse-result-guest.tsv','BS2REVRESULT1\tonline\t2\t1\t1\t7\t0\t2\t2\t2\t10\t9\t4\t180\t90\t3\t0\t150')
                await cmd(b,'GB','reverse_settle_ack\t1\t1\t7\t2\t2')
                # Lose and resume the host socket before its import ACK;
                # both committed result payloads must still be queryable.
                host_task=tasks.pop(0);host_task.cancel()
                await asyncio.gather(host_task,return_exceptions=True)
                await wait_cond(lambda:s.players[1].writer is None)
                self.assertEqual(s.reverse.phase,'committed')
                # A misplaced host token in a guest launcher cannot attach,
                # import either terminal result, or unpause the held authority.
                prior=(copy.deepcopy(s.reverse.settlement),s.progress.revision,s.revision)
                wrong=Client()
                try:
                    with self.assertRaises(ConnectionFailure) as refused:
                        await wrong.connect('127.0.0.1',port,'Wrong role',resume=s.players[1].token,expected_slot=2)
                    self.assertEqual(refused.exception.code,'game-role-mismatch')
                    self.assertIsNone(s.players[1].writer)
                    self.assertEqual((s.reverse.settlement,s.progress.revision,s.revision),prior)
                finally:await wrong.close()
                ready=asyncio.Event()
                tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,'Host',a,resume=s.players[1].token,
                                                          ready=ready,solo_enabled=True,reverse_enabled=True,expected_slot=1)))
                await asyncio.wait_for(ready.wait(),5)
                await wait(a/'reverse-result-host.tsv','BS2REVRESULT1\tonline\t1\t1\t1\t7\t0\t1\t2\t2')
                await cmd(a,'H4','reverse_settle_ack\t1\t1\t7\t2\t2')
                await wait(a/'reverse-settlement.tsv','\tretired\t1\t1\t1\t1\t2\t2')
                self.assertIsNone(s.solo.current());self.assertEqual(s.progress.revision,1)
            finally:
                for task in tasks:task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
