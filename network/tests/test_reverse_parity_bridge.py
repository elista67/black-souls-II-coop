import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES

class ReverseParityBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_escape(self):
        await self.run_pair(False)
    async def test_real_bridges_dual_death(self):
        await self.run_pair(True)
    async def run_pair(self,death):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'host';b=root/'guest';a.mkdir();b.mkdir()
            s=Session(reverse_enabled=True,progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES,reverse_parity=True)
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
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,solo_enabled=True,reverse_enabled=True,reverse_parity_enabled=True)))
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
                if death:
                    await cmd(b,'D1','reverse_observe\t1\t5\tstats\t10,0,0,100,3,10,0,0|202,1,0,100,2,10,0,0\t1,0,40,100,0,0,0,800')
                    await cmd(b,'D2','reverse_observe\t1\t6\tdefeat_proof\t202\t13\t1')
                    await cmd(b,'D3','reverse_observe\t1\t7\tstats\t10,0,1,100,3,10,0,0|202,1,1,100,2,10,0,0\t1,0,40,100,0,0,0,800')
                    await cmd(b,'D4','reverse_observe\t1\t8\tend\t2')
                    await wait(a/'reverse-parity.tsv','BS2REVPAR1\tonline\t1\t1\t1\t1\t2\t6')
                    # Actual local death adapter may transfer to a bonfire
                    # before either result import ACK. Leave the file
                    # unchanged thereafter; it must publish on exact unlock.
                    reserved_pos=dict(s.players[1].pos)
                    write_atomic(a/'position.tsv','101\t9\t8\t2\n')
                    await asyncio.sleep(.8)
                    self.assertEqual(s.players[1].pos,reserved_pos)
                    await cmd(a,'D5','reverse_settle_host\t1\t1\t8\t2\t1\t1\t11\t9\t5\t150\t80\t3\t0\t0\t1\t11\nC\t0\tW\t2\nB\tI\t17\t1')
                    await cmd(b,'D6','reverse_settle_guest\t1\t1\t8\t2\t1\t1\t10\t9\t4\t150\t100\t3\t0\t0\t1\t11\nC\t0\tW\t2\nB\tI\t17\t1')
                    await wait(a/'reverse-result-host.tsv','BS2REVRESULT1\tonline\t1\t1\t1\t8\t2\t1\t2\t2')
                    await wait(b/'reverse-result-guest.tsv','BS2REVRESULT1\tonline\t2\t1\t1\t8\t2\t2\t2\t2')
                    await cmd(a,'D7','reverse_settle_ack\t1\t1\t8\t2\t2')
                    await cmd(b,'D8','reverse_settle_ack\t1\t1\t8\t2\t2')
                    await wait(a/'reverse-settlement.tsv','\tretired\t1\t1\t1\t1\t2\t2')
                    self.assertIsNone(s.solo.current());self.assertEqual(s.progress.revision,0)
                    await wait_cond(lambda: s.players[1].pos and s.players[1].pos['map_id']==101)
                    self.assertEqual([s.players[1].pos[k] for k in ('x','y')],[9,8])
                    self.assertGreater(s.players[1].pos['seq'],reserved_pos['seq'])
                else:
                    await cmd(b,'E1','reverse_input_open\t1\t1\t4\t1\t202\tescape:0:-1')
                    await cmd(a,'E2','reverse_input_choose\t1\t1\t4\t1\tescape\t0\t-1')
                    await cmd(b,'E3','reverse_input_finish\t1\t1\t4\t1\ttrue')
                    await wait(b/'reverse-parity.tsv','\t-1\t0\t1\t202\t4\t0')
                    # Confirm actual authority failed attempt first, then retry.
                    await cmd(b,'E4','reverse_escape_report\t1\t1\t4\t1\t202\t0\t1')
                    await wait(a/'reverse-status.tsv','\tjoined\t1\t2\t1\t10\t202')
                    await cmd(b,'E5','reverse_input_open\t1\t1\t5\t2\t202\tescape:0:-1')
                    await cmd(a,'E6','reverse_input_choose\t1\t1\t5\t2\tescape\t0\t-1')
                    await cmd(b,'E7','reverse_input_finish\t1\t1\t5\t2\ttrue')
                    await cmd(b,'E8','reverse_escape_report\t1\t1\t5\t2\t202\t1\t1\t11\t9\t5\t150\t79\t2\t0\t70\nC\t0\tW\t2\nB\tI\t1\t3\nT\t10,0,90,100,3,10,0,0\t1,0,40,100,0,0,0,800')
                    await wait(a/'reverse-escape-result.tsv','BS2REVESC1\tonline\t1\t1\t1\t7\t2\t1\t1\t11\t9\t5\t150\t79\t2\t0\t70')
                    self.assertEqual(s.reverse.phase,'escape_committed')
                    self.assertEqual(s.guest_bag.revision,1);self.assertEqual(s.progress.revision,0)
                    await cmd(a,'E9','reverse_escape_ack\t1\t1\t7\t2')
                    await wait(b/'reverse-parity.tsv','\t0\t0\t0\t0\t1\t1\t7\t2')
                    self.assertEqual(s.reverse.phase,'watching')
                    self.assertFalse(s.reverse.host_locked(s))
                    await cmd(b,'EA','reverse_observe\t1\t8\tstats\t10,0,90,100,3,10,0,0\t1,0,0,100,0,0,0,0')
                    await cmd(b,'EB','reverse_observe\t1\t9\tend\t0')
                    await cmd(b,'EC','finish\t1\t0\t150\t10\t9\t4\t150\t90\t3\t0\nC\t0\tW\t2',kind='solo')
                    self.assertEqual(s.progress.revision,1);self.assertTrue(s.progress.values['ss.51.13.D'])
                    self.assertEqual(s.guest_bag.bag['gold'],150)
                    await cmd(a,'ED','ack\t1',kind='solo')
                    self.assertIsNone(s.solo.current())
                    await wait(a/'reverse-status.tsv','\tescape_retired\t0')
                    await wait(a/'reverse-parity.tsv','\t0\t0\t0\t0\t1\t1\t7\t2')
                    self.assertEqual(s.reverse.last_escape,{'lease_id':1,'offer_id':1,'observation_seq':7,'input_id':2})
            finally:
                for task in tasks:task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
