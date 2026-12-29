import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES

class ReversePartialBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_partial_host_dead(self):
        await self.run_pair(1)
    async def test_real_bridges_partial_guest_dead(self):
        await self.run_pair(2)
    async def run_pair(self,dead):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'host';b=root/'guest';a.mkdir();b.mkdir()
            s=Session(reverse_enabled=True,progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES,reverse_parity=True,reverse_partial_death=True)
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
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,solo_enabled=True,reverse_enabled=True,reverse_parity_enabled=True,reverse_partial_death_enabled=True)))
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
                hp_host=0 if dead==1 else 79;hp_guest=0 if dead==2 else 90
                await cmd(b,'P1',f'reverse_observe\t1\t5\tstats\t10,0,{hp_guest},100,3,10,0,0|202,1,{hp_host},100,2,10,0,0\t1,0,0,100,0,0,0,0')
                await cmd(b,'P2',f'reverse_observe\t1\t6\tpartial_victory_proof\t202\t{202 if dead==1 else 10}\t13\t1')
                await cmd(b,'P3','reverse_observe\t1\t7\tend\t0')
                await wait(a/'reverse-partial.tsv',f'BS2REVPART1\tonline\t1\t1\t1\t1\t7\tsettlement_required\t{dead}\t{202 if dead==1 else 10}\t6')
                await cmd(b,'P4',f'reverse_partial_reward_host\t1\t1\t7\t6\t0\t1\t1\t11\t9\t6\t180\t{1 if dead==1 else 79}\t2\t0\t123\nC\t0\tW\t2\nB\tI\t1\t3\nB\tI\t19\t1')
                self.assertEqual(s.progress.revision,0);self.assertEqual(s.guest_bag.revision,1)
                await cmd(b,'P5',f'reverse_partial_reward_guest\t1\t1\t7\t6\t0\t1\t1\t10\t9\t5\t180\t{1 if dead==2 else 90}\t3\t0\t148\nC\t0\tW\t2\nB\tI\t19\t1')
                target=a if dead==1 else b;other=b if dead==1 else a
                mid=await wait(target/'reverse-partial-reward.tsv',f'BS2REVPREWARD1\tonline\t{dead}\t1\t1\t7\t6\t{dead}\t1\t1')
                self.assertIn('B\tI\t19\t1',mid)
                empty=(other/'reverse-partial-reward.tsv').read_text().splitlines()[0].split('\t')
                self.assertEqual(empty[7],'0')
                self.assertEqual(s.progress.revision,0);self.assertEqual(s.guest_bag.revision,1)
                self.assertEqual(s.reverse.settlement['parts'],{})
                if dead==1:
                    await cmd(a,'P6','reverse_partial_death_finish\t1\t1\t7\t6\t0\t1\t1\t11\t9\t6\t180\t80\t2\t0\t0\t1\t11\nC\t0\tW\t2\nB\tI\t1\t3\nB\tI\t17\t1\nB\tI\t19\t1')
                else:
                    await cmd(b,'P6','reverse_partial_death_finish\t1\t1\t7\t6\t0\t1\t1\t10\t9\t5\t180\t80\t3\t0\t0\t1\t11\nC\t0\tW\t2\nB\tI\t17\t1\nB\tI\t19\t1')
                await wait(a/'reverse-result-host.tsv','BS2REVRESULT1\tonline\t1\t1\t1\t7\t0\t1\t2\t2')
                await wait(b/'reverse-result-guest.tsv','BS2REVRESULT1\tonline\t2\t1\t1\t7\t0\t2\t2\t2')
                self.assertEqual(s.reverse.settlement['parts'][dead]['bag']['gold'],0)
                self.assertEqual(s.reverse.settlement['parts'][3-dead]['bag']['gold'],148 if dead==1 else 123)
                self.assertTrue(s.progress.values['ss.51.13.D']);self.assertEqual(s.progress.revision,1)
                await cmd(a,'P7','reverse_settle_ack\t1\t1\t7\t2\t2')
                await cmd(b,'P8','reverse_settle_ack\t1\t1\t7\t2\t2')
                await wait(a/'reverse-partial.tsv',f'\tretired\t{dead}\t{202 if dead==1 else 10}\t6\t1\t1\t1\t2\t2')
                self.assertIsNone(s.solo.current());self.assertEqual(s.progress.revision,1)
            finally:
                for task in tasks:task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
