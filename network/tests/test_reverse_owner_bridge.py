import asyncio,tempfile,unittest
from pathlib import Path
from bridge import run_bridge,write_atomic
from protocol import MAX_FRAME
from server import Session
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES

class ReverseOwnerBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_bridges_owner_depart_rejoin_host_only_win(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'host';b=root/'guest';a.mkdir();b.mkdir()
            s=Session(reverse_enabled=True,progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES,reverse_parity=True,reverse_owner_escape=True)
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
                out=await wait(folder/(kind+'-receipt.tsv'),req+'\t')
                self.assertIn(req+'\t'+receipt,out)
                return out
            try:
                write_atomic(a/'reverse-command.tsv','OLD\treverse_observe\t1\t1\tstart\t1\t51\t18\t46\t10\n')
                for name,folder in [('Host',a),('Guest',b)]:
                    ready=asyncio.Event()
                    tasks.append(asyncio.create_task(run_bridge('127.0.0.1',port,name,folder,ready=ready,solo_enabled=True,reverse_enabled=True,reverse_parity_enabled=True,reverse_owner_escape_enabled=True)))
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
                await cmd(b,'FRESH','reverse_observe\t1\t5\tstats\t10,0,100,100,3,10,0,800|202,1,80,100,3,10,0,900\t1,0,40,100,0,0,0,800')
                await cmd(b,'I1','reverse_owner_escape_intent\t1\t1\t5\t10\t1\t1\t1')
                await wait(b/'reverse-owner.tsv','\towner_escape_reserved\t1\t1\tescape')
                original=dict(s.players[2].pos)
                write_atomic(b/'position.tsv','51\t24\t46\t2\n')
                await asyncio.sleep(.6)
                self.assertEqual(s.players[2].pos,original)
                await cmd(b,'I2','reverse_owner_escape_report\t1\t1\t5\t1\t10\t1\t1\t10\t9\t4\t150\t100\t3\t0\t90\nC\t0\tW\t2\nT\t202,0,80,100,3,10,0,900\t1,0,40,100,0,0,0,800')
                await wait(b/'reverse-owner.tsv','\towner_departed\t0\t0\tnone\t1\t')
                await wait_cond(lambda:s.reverse.owner_departure['outside_seen'])
                self.assertEqual(s.players[2].pos['x'],24)
                await wait(a/'reverse-observation.tsv','H\t1')
                write_atomic(b/'position.tsv','53\t23\t46\t2\n')
                await asyncio.sleep(.6)
                self.assertEqual(s.players[2].pos['map_id'],51)
                write_atomic(b/'position.tsv','51\t23\t46\t2\n')
                await wait_cond(lambda:s.players[2].pos['x']==23)
                await cmd(b,'I3','reverse_owner_rejoin_prepare\t1\t1\t7\t1\t10\t1\t10\t9\t4\t150\t100\t3\t0\t90\nC\t0\tW\t2')
                await wait(b/'reverse-owner.tsv','\towner_rejoin_permitted\t0\t2\trejoin')
                original=dict(s.players[2].pos)
                write_atomic(b/'position.tsv','51\t22\t46\t2\n')
                await asyncio.sleep(.6)
                self.assertEqual(s.players[2].pos,original)
                await cmd(b,'I4','reverse_owner_rejoin_applied\t1\t1\t7\t1\t2\t10\t1\nT\t10,0,100,100,3,10,0,0|202,1,80,100,3,10,0,900\t1,0,40,100,0,0,0,800')
                await wait(b/'reverse-owner.tsv','\tjoined\t1\t0\tnone\t0\t0\t0\t2\trejoined')
                await wait_cond(lambda:s.players[2].pos['x']==22)
                await cmd(b,'I5','reverse_owner_escape_intent\t1\t1\t9\t10\t1\t1\t1')
                await cmd(b,'I6','reverse_owner_escape_report\t1\t1\t9\t3\t10\t1\t1\t10\t9\t4\t150\t100\t3\t0\t90\nC\t0\tW\t2\nT\t202,0,80,100,3,10,0,900\t1,0,40,100,0,0,0,800')
                await wait(b/'reverse-owner.tsv','\towner_departed\t0\t0\tnone\t3\t')
                await cmd(b,'I7','reverse_input_open\t1\t1\t11\t1\t202\tskill:1:0')
                await wait(a/'reverse-input.tsv','O\tskill\t1\t0')
                await cmd(a,'I8','reverse_input_choose\t1\t1\t11\t1\tskill\t1\t0')
                await wait(b/'reverse-input.tsv','S\tskill\t1\t0')
                await cmd(b,'I9','reverse_input_finish\t1\t1\t11\t1\ttrue')
                await cmd(b,'IA','reverse_observe\t1\t12\taction\tactor\t202\t1')
                await cmd(b,'IB','reverse_observe\t1\t13\tstats\t202,0,79,100,2,10,0,0\t1,0,0,100,0,0,0,0')
                await cmd(b,'IC','reverse_observe\t1\t14\thost_only_victory_proof\t202\t3\t13\t1')
                await cmd(b,'ID','reverse_observe\t1\t15\tend\t0')
                await wait(b/'reverse-owner.tsv','\tsettlement_required\t0')
                await cmd(b,'IE','reverse_host_only_finish\t1\t1\t15\t14\t3\t0\t1\t1\t11\t9\t5\t180\t79\t2\t0\t125\nC\t0\tW\t2\nB\tI\t1\t3')
                self.assertEqual(s.progress.revision,0)
                await cmd(b,'IF','reverse_host_only_owner_confirm\t1\t1\t15\t14\t3\t0\t1\t1\t10\t9\t4\t150\t100\t3\t0\t90\nC\t0\tW\t2')
                await wait(a/'reverse-result-host.tsv','BS2REVRESULT1\tonline\t1\t1\t1\t15\t0\t1\t2\t2')
                await wait(b/'reverse-result-guest.tsv','BS2REVRESULT1\tonline\t2\t1\t1\t15\t0\t2\t2\t2')
                await cmd(a,'IG','reverse_settle_ack\t1\t1\t15\t2\t2')
                await cmd(b,'IH','reverse_settle_ack\t1\t1\t15\t2\t2')
                await wait(a/'reverse-settlement.tsv','\tretired\t1\t1\t1\t1\t2\t2')
                self.assertEqual(s.progress.revision,1);self.assertEqual(s.guest_bag.bag['gold'],90)
            finally:
                for task in tasks:task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                listener.close();await listener.wait_closed();await s.close()
