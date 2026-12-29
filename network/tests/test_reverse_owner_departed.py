import asyncio,copy,unittest
import test_reverse_battle as base
from client import Client
from gameplay import CommandError
from protocol import MAX_FRAME
from server import Session
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES

class ReverseOwnerDepartureTests(unittest.TestCase):
    def setUp(self):
        self.f=base.ReverseBattleTests();self.f.setUp();self.s=self.f.s
        self.s.reverse.parity_enabled=True;self.s.reverse.owner_escape_enabled=True
        self.f.b.pos.update(seq=1,direction=2)
        self.owner_state={'character':dict(self.f.gchar,hp=70),'bag':{'gold':90,'entries':[]}}
    def joined(self):
        self.f.joined();self.f.stats(host=80,guest=70)
    def status(self):
        return self.s.world_query(dict(type='reverse_owner_status'),slot=1)
    def intent(self,player=None,**changes):
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,owner_actor=10,native_input=True,safe_boundary=True,can_escape=True)
        return self.f.cmd(player or self.f.b,'reverse_owner_escape_intent',**(fields|changes))
    def report(self,success=True,**changes):
        stats=copy.deepcopy(self.s.reverse.owner_transition['stats'])
        if success:stats['actors']=[list(stats['actors'][1])];stats['actors'][0][1]=0
        else:stats['actors'][0][7]=0
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,transition_id=self.status()['transition_id'],owner_actor=10,
                    native_escape=True,success=success,stats=stats)
        if success:fields.update(copy.deepcopy(self.owner_state))
        fields.update(changes)
        return fields
    def depart(self):
        self.joined();self.intent();value=self.report()
        self.f.cmd(self.f.b,'reverse_owner_escape_report',**value)
        self.assertEqual(self.status()['phase'],'owner_departed')
        return value
    def move(self,map_id,x,y,seq):
        p=dict(map_id=map_id,x=x,y=y,seq=seq,direction=2)
        if not self.s.reverse.owner_position_allowed(2,p,self.s):return False
        if seq<=self.f.b.pos['seq']:return False
        self.f.b.pos=p;self.s.reverse.owner_position_changed(2,p,self.s);return True
    def prepare(self,**changes):
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,departure_id=self.status()['departure_id'],owner_actor=10,
                    safe_boundary=True,**copy.deepcopy(self.owner_state))
        return self.f.cmd(self.f.b,'reverse_owner_rejoin_prepare',**(fields|changes))
    def applied(self,**changes):
        t=self.s.reverse.owner_transition;stats=copy.deepcopy(t['stats']);stats['actors'][0][1]=1
        stats['actors'].insert(0,[10,0,70,100,3,10,0,0])
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,departure_id=self.status()['departure_id'],
                    transition_id=t['id'],owner_actor=10,native_applied=True,stats=stats)
        fields.update(changes)
        return fields
    def test_owner_escape_default_disabled_and_exact_failure_replay(self):
        self.assertFalse(Session().reverse.owner_escape_enabled)
        with self.assertRaises(ValueError):Session(reverse_owner_escape=True)
        self.joined();self.s.reverse.owner_escape_enabled=False
        with self.assertRaises(CommandError):self.intent()
        self.s.reverse.owner_escape_enabled=True
        for changes in (dict(player=self.f.a),dict(can_escape=False),dict(safe_boundary=False),dict(owner_actor=202),dict(observation_seq=1)):
            with self.assertRaises(CommandError):self.intent(**changes)
        self.f.inp(self.f.b,'open',input_id=1,actor=202,options=[['skill',1,[0]]])
        with self.assertRaises(CommandError):self.intent()
        self.f.inp(self.f.b,'finish',input_id=1,accepted=False)
        self.intent(request_id='A');self.assertFalse(self.intent(request_id='B'))
        self.assertEqual(self.status()['phase'],'owner_escape_reserved')
        with self.assertRaises(CommandError):self.f.obs('action',side='actor',subject=202,item=1)
        value=self.report(False,request_id='F1')
        self.f.cmd(self.f.b,'reverse_owner_escape_report',**value)
        self.assertEqual(self.status()['phase'],'joined')
        self.assertFalse(self.f.cmd(self.f.b,'reverse_owner_escape_report',**dict(value,request_id='F2')))
        self.assertEqual(self.status()['last_transition_outcome'],'failed')
        self.assertIsNone(self.s.reverse.owner_departure)
    def test_owner_escape_exact_host_enemy_state_no_reward_and_host_remote_input(self):
        self.joined();self.intent();good=self.report()
        stale=copy.deepcopy(good);stale['stats']['actors'][0][2]-=1
        dead=copy.deepcopy(good);dead['stats']['actors'][0][2]=0
        enemy=copy.deepcopy(good);enemy['stats']['enemies'][0][2]-=1
        invalid=(dict(good,transition_id=2),dict(good,native_escape=False),dict(good,character=dict(self.owner_state['character'],hp=71)),
                 dict(good,bag={'gold':101,'entries':[]}),dict(good,bag={'gold':90,'entries':[['item',19,1]]}),stale,dead,enemy)
        for v in invalid:
            with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_owner_escape_report',**v)
        with self.assertRaises(CommandError):self.f.cmd(self.f.a,'reverse_owner_escape_report',**good)
        self.f.cmd(self.f.b,'reverse_owner_escape_report',**good)
        self.assertFalse(self.f.cmd(self.f.b,'reverse_owner_escape_report',**dict(good,request_id='retry')))
        self.assertEqual(self.status()['phase'],'owner_departed')
        self.assertFalse(self.status()['owner_present'])
        self.assertTrue(self.s.reverse.observed.host_left);self.assertEqual(self.s.reverse.observed.guest_actor,202)
        self.assertEqual(self.s.reverse.owner_departure['state'],self.owner_state)
        self.assertEqual(self.s.guest_bag.revision,1);self.assertEqual(self.s.progress.revision,0)
        with self.assertRaises(CommandError):self.f.obs('action',side='actor',subject=10,item=1)
        with self.assertRaises(CommandError):self.f.stats(host=80,guest=70)
        with self.assertRaises(CommandError):self.f.inp(self.f.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        self.f.inp(self.f.b,'open',input_id=1,actor=202,options=[['skill',1,[0]]])
        self.f.inp(self.f.a,'choose',input_id=1,kind='skill',item=1,target=0)
        self.f.inp(self.f.b,'finish',input_id=1,accepted=True)
        self.f.obs('action',side='actor',subject=202,item=1)
        self.assertEqual(self.s.reverse.observed.actions[-1]['subject'],202)
    def test_rejoin_requires_actual_new_same_map_out_back_once_and_exact_native_state(self):
        self.depart()
        with self.assertRaises(CommandError):self.prepare()
        self.assertFalse(self.move(53,18,46,2));self.assertFalse(self.status()['outside_seen'])
        self.assertTrue(self.move(51,23,46,2));self.assertFalse(self.status()['outside_seen']) # exactly5
        self.assertFalse(self.move(51,24,46,1));self.assertFalse(self.status()['outside_seen'])
        self.assertTrue(self.move(51,24,46,3));self.assertTrue(self.status()['outside_seen'])
        with self.assertRaises(CommandError):self.prepare()
        self.assertTrue(self.move(51,23,46,4))
        with self.assertRaises(CommandError):self.prepare(character=dict(self.owner_state['character'],hp=71))
        self.prepare(request_id='R1');self.assertFalse(self.prepare(request_id='R2'))
        self.assertEqual(self.status()['phase'],'owner_rejoin_permitted')
        self.assertFalse(self.move(51,22,46,5))
        value=self.applied();bad=copy.deepcopy(value);bad['stats']['actors'][1][7]-=1
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_owner_rejoin_applied',**bad)
        self.f.cmd(self.f.b,'reverse_owner_rejoin_applied',**value)
        self.assertFalse(self.f.cmd(self.f.b,'reverse_owner_rejoin_applied',**dict(value,request_id='retry')))
        self.assertEqual(self.status()['phase'],'joined');self.assertTrue(self.status()['owner_present'])
        self.assertFalse(self.s.reverse.observed.host_left);self.assertEqual(self.s.reverse.observed.guest_actor,202)
        self.assertIsNone(self.s.reverse.owner_departure);self.assertEqual(self.status()['last_transition_outcome'],'rejoined')
        # A second owner escape has its own generation and cannot reuse the
        # first out/back latch.
        self.intent();v=self.report();self.f.cmd(self.f.b,'reverse_owner_escape_report',**v)
        self.assertFalse(self.status()['outside_seen']);self.assertGreater(self.status()['departure_id'],1)
        with self.assertRaises(CommandError):self.prepare()
    def host_only(self):
        self.depart()
        self.f.obs('stats',stats={'actors':[[202,0,79,100,2,10,0,0]],'enemies':[[1,0,0,100,0,0,0,0]]})
        self.f.obs('host_only_victory_proof',host_actor=202,departure_id=1,native_event=13,native_victory=True)
        self.proof_seq=self.s.reverse.observed.seq;self.f.obs('end',result=0)
        self.assertTrue(self.status()['host_only']);self.assertEqual(self.status()['phase'],'settlement_required')
    def part(self,participant,player=None,**changes):
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,departure_id=1,proof_seq=self.proof_seq,
                    result=0,bag_revision=1,character_revision=1)
        if participant==2:fields.update(copy.deepcopy(self.owner_state))
        else:fields.update(character=dict(self.f.hchar,hp=79,exp=180),bag=dict(self.f.hbag,gold=123,entries=self.f.hbag['entries']+[['item',19,1]]))
        return self.f.cmd(player or self.f.b,'reverse_host_only_finish' if participant==1 else 'reverse_host_only_owner_confirm',**(fields|changes))
    def test_host_only_victory_one_host_reward_exact_departed_owner_and_both_ack(self):
        self.host_only()
        with self.assertRaises(CommandError):self.f.part(1)
        with self.assertRaises(CommandError):self.part(1,player=self.f.a)
        with self.assertRaises(CommandError):self.part(2,bag=dict(self.owner_state['bag'],gold=91))
        self.part(1);self.assertFalse(self.part(1))
        with self.assertRaises(CommandError):self.part(1,bag=dict(self.f.hbag,gold=124))
        self.assertEqual(self.s.progress.revision,0);self.assertEqual(self.s.guest_bag.revision,1)
        self.part(2)
        self.assertEqual(self.status()['phase'],'committed')
        self.assertEqual(self.s.guest_bag.bag,self.owner_state['bag']);self.assertEqual(self.s.guest_character.value,self.owner_state['character'])
        self.assertEqual(self.f.result('host')['bag']['gold'],123)
        self.assertEqual(self.f.result('guest')['bag']['gold'],90)
        self.assertTrue(self.s.progress.values['ss.51.13.D']);self.assertEqual(self.s.progress.revision,1)
        self.f.ack(self.f.a);self.f.ack(self.f.b)
        self.assertEqual(self.status()['phase'],'retired');self.assertFalse(self.part(2));self.assertFalse(self.part(1))
        self.assertEqual(self.s.progress.revision,1)
    def test_host_only_disconnect_and_unproven_nonvictory_never_infer_reward(self):
        for result in (1,2):
            # independent fixture for each unsupported native result
            with self.subTest(result=result):
                self.setUp();self.depart();self.f.obs('end',result=result)
                self.assertEqual(self.status()['phase'],'held')
                self.assertIsNone(self.s.reverse.settlement)
                with self.assertRaises(CommandError):self.s.command(self.f.b,dict(type='solo_finish',lease_id=1,result=result,bag=self.f.gbag,character=self.f.gchar))
                self.assertEqual(self.s.progress.revision,0)
        self.setUp();self.joined();self.intent();value=self.report()
        self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.status()['phase'],'held')
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_owner_escape_report',**value)
        self.f.a.writer=object();self.assertEqual(self.status()['phase'],'held')
        self.assertIsNone(self.s.reverse.owner_departure)
        self.setUp();self.depart();self.f.b.writer=None;self.s._disconnect_state(2)
        self.assertEqual(self.status()['phase'],'held');self.f.b.writer=object()
        self.assertEqual(self.status()['phase'],'held')
        self.assertEqual(self.s.reverse.owner_departure['state'],self.owner_state)
    def test_owner_transition_timeout_and_rejoin_disconnect_hold_exactly(self):
        now=[1.0];self.s.reverse.clock=lambda:now[0]
        self.joined();self.intent();report=self.report();now[0]+=16
        self.assertEqual(self.status()['phase'],'held')
        self.assertEqual(self.f.status()['last_outcome'],'owner_transition_timeout')
        self.assertFalse(self.move(51,19,46,2))
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_owner_escape_report',**report)
        self.assertEqual(self.s.progress.revision,0)
        self.setUp();self.depart();self.move(51,24,46,2);self.move(51,23,46,3);self.prepare()
        report=self.applied();self.f.b.writer=None;self.s._disconnect_state(2)
        self.assertEqual(self.status()['phase'],'held')
        self.f.b.writer=object()
        with self.assertRaises(CommandError):self.f.cmd(self.f.b,'reverse_owner_rejoin_applied',**report)
        self.assertFalse(self.status()['owner_present']);self.assertEqual(self.s.progress.revision,0)
    def test_stale_host_only_proof_cannot_end_as_victory(self):
        self.depart()
        self.f.obs('stats',stats={'actors':[[202,0,79,100,2,10,0,0]],'enemies':[[1,0,0,100,0,0,0,0]]})
        self.f.obs('host_only_victory_proof',host_actor=202,departure_id=1,native_event=13,native_victory=True)
        self.f.obs('audio',name='',volume=100,pitch=100)
        self.f.obs('end',result=0)
        self.assertEqual(self.status()['phase'],'held');self.assertIsNone(self.s.reverse.settlement)
        self.assertEqual(self.s.progress.revision,0)
    def test_host_only_atomic_failure_and_reconnect(self):
        from unittest.mock import patch
        self.host_only();self.part(2);self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.status()['phase'],'settlement_required')
        with self.assertRaises(CommandError):self.part(1)
        self.f.a.writer=object()
        with patch.object(self.s.progress,'_persist',side_effect=OSError('simulated disk failure')):
            with self.assertRaises(CommandError):self.part(1)
        self.assertEqual(self.s.progress.revision,0);self.assertEqual(self.s.guest_bag.revision,1)
        self.assertEqual(set(self.s.reverse.settlement['parts']),{2})
        self.part(1);self.f.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.status()['phase'],'committed')
        self.assertEqual(self.f.result('host')['bag']['gold'],123)

class ReverseOwnerPositionSocketTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_socket_owner_position_gate_and_out_back_latch(self):
        s=Session(reverse_enabled=True,progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES,reverse_parity=True,reverse_owner_escape=True)
        s.guest_bag.seed({'gold':100,'entries':[]})
        char={'template':10,'class_id':9,'level':4,'exp':150,'hp':100,'mp':3,'tp':0,'equips':[[0,'weapon',2]]}
        s.guest_character.seed(char)
        listener=await asyncio.start_server(s.handle,'127.0.0.1',0,limit=MAX_FRAME)
        port=listener.sockets[0].getsockname()[1];a=Client();b=Client()
        async def until(pred):
            async def poll():
                while not pred():await asyncio.sleep(.02)
            await asyncio.wait_for(poll(),5)
        try:
            await a.connect('127.0.0.1',port,'Host');await b.connect('127.0.0.1',port,'Guest')
            await a.move(51,18,40,2);await b.move(51,18,46,2)
            await until(lambda:all(p.pos for p in s.players.values()) and len(s.players)==2)
            def cmd(slot,type_,**fields):return s.command(s.players[slot],dict(type=type_,lease_id=1,**fields))
            cmd(2,'solo_request',map_id=51,event_id=13,troop=1,bag_revision=1,character_revision=1)
            cmd(1,'solo_approve',accepted=True,bag_revision=1,character_revision=1)
            cmd(2,'reverse_observe',seq=1,event='start',troop=1,location=[51,18,46],owner_actor=10)
            stats={'actors':[[10,0,100,100,3,10,0,800]],'enemies':[[1,0,40,100,0,0,0,800]]}
            cmd(2,'reverse_observe',seq=2,event='stats',stats=stats)
            await a.move(51,18,41,2);await until(lambda:s.players[1].pos['y']==41)
            hchar=dict(char,template=11,level=5,hp=80)
            fidelity={'params':[100,10,20,20,20,20,20,20],'skills':[1,2],'learned':[],'attack':1,'guard':2,'clean':True}
            cmd(1,'reverse_offer',observation_seq=2,world_revision=0,host_safe=True,checkpoint_idle=True,character=hchar,fidelity=fidelity)
            cmd(1,'reverse_offer_bag',offer_id=1,bag={'gold':75,'entries':[]})
            cmd(2,'reverse_ready',offer_id=1,observation_seq=2,accepted=True,host_actor=202,safe_boundary=True,character=hchar,fidelity=fidelity)
            stats['actors'].append([202,1,80,100,3,10,0,900])
            cmd(2,'reverse_observe',seq=3,event='stats',stats=stats)
            cmd(2,'reverse_join_applied',offer_id=1,observation_seq=3,host_actor=202,applied=True)
            cmd(2,'reverse_observe',seq=5,event='stats',stats=stats)
            cmd(2,'reverse_owner_escape_intent',offer_id=1,observation_seq=5,owner_actor=10,native_input=True,safe_boundary=True,can_escape=True)
            sole={'actors':[[202,0,80,100,3,10,0,900]],'enemies':stats['enemies']}
            cmd(2,'reverse_owner_escape_report',offer_id=1,observation_seq=5,transition_id=1,owner_actor=10,native_escape=True,success=True,
                stats=sole,bag={'gold':100,'entries':[]},character=char)
            await b.move(53,18,46,2);await b.world_request('reverse_owner_status')
            self.assertEqual(s.players[2].pos['map_id'],51)
            await b.move(51,24,46,2);await until(lambda:s.reverse.owner_departure['outside_seen'])
            await b.move(51,23,46,2);await until(lambda:s.players[2].pos['x']==23)
            cmd(2,'reverse_owner_rejoin_prepare',offer_id=1,observation_seq=7,departure_id=1,owner_actor=10,safe_boundary=True,
                bag={'gold':100,'entries':[]},character=char)
            await b.move(51,22,46,2);await b.world_request('reverse_owner_status')
            self.assertEqual(s.players[2].pos['x'],23)
            cmd(2,'reverse_owner_rejoin_applied',offer_id=1,observation_seq=7,departure_id=1,transition_id=2,owner_actor=10,native_applied=True,stats=stats)
            self.assertEqual(s.reverse.phase,'joined')
        finally:
            await a.close();await b.close();listener.close();await listener.wait_closed();await s.close()
