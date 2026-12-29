import json,unittest
from server import Session,Player
from gameplay import CommandError
from protocol import MAX_FRAME
from story_progress_rules import STORY_RULES
from story_event_rules import ALL_EVENT_RULES

class ReverseBattleTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(reverse_enabled=True,progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES)
        self.a=Player(1,'Host','a',object(),dict(map_id=51,x=18,y=40))
        self.b=Player(2,'Guest','b',object(),dict(map_id=51,x=18,y=46))
        self.s.players={1:self.a,2:self.b}
        self.gbag={'gold':100,'entries':[['item',17,1]]}
        self.gchar={'template':10,'class_id':9,'level':4,'exp':150,'hp':100,'mp':3,'tp':0,'equips':[[0,'weapon',2]]}
        self.hbag={'gold':75,'entries':[['item',1,3],['weapon',4,1]]}
        self.hchar=dict(self.gchar,template=11,level=5,hp=80)
        self.hfidelity={'params':[100,10,20,20,20,20,20,20],'skills':[1,2,33],'learned':[33],'attack':1,'guard':2,'clean':True}
        self.s.guest_bag.offer(2,{'bag':self.gbag},self.s.online())
        self.s.guest_character.offer(2,{'character':self.gchar},self.s.online())
        self.s.command(self.b,dict(type='solo_request',map_id=51,event_id=13,troop=1,bag_revision=1,character_revision=1))
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
    def cmd(self,player,type_,**fields):
        return self.s.command(player,dict(type=type_,lease_id=1)|fields)
    def status(self):return self.s.world_query({'type':'reverse_status'},slot=1)
    def obs(self,event,**fields):
        return self.cmd(self.b,'reverse_observe',seq=self.s.reverse.observed.seq+1,event=event,**fields)
    def start(self):
        self.assertEqual(self.status()['phase'],'available')
        self.obs('start',troop=1,location=[51,18,46],owner_actor=10)
        self.stats()
    def stats(self,host=None,guest=100):
        rows=[[10,0,guest,100,3,10,0,800]]
        if host is not None:rows.append([202,1,host,100,3,10,0,900])
        self.obs('stats',stats={'actors':rows,'enemies':[[1,0,40,100,0,0,0,800]]})
    def offer(self,**changes):
        return self.cmd(self.a,'reverse_offer',**(dict(observation_seq=self.s.reverse.observed.seq,world_revision=self.s.progress.revision,host_safe=True,checkpoint_idle=True,character=self.hchar,fidelity=self.hfidelity)|changes))
    def escrow(self):
        self.start();self.a.pos['y']=41;self.offer()
        self.cmd(self.a,'reverse_offer_bag',offer_id=1,bag=self.hbag)
    def ready(self,**changes):
        return self.cmd(self.b,'reverse_ready',**(dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,accepted=True,host_actor=202,safe_boundary=True,character=self.hchar,fidelity=self.hfidelity)|changes))
    def apply_join(self,**changes):
        return self.cmd(self.b,'reverse_join_applied',**(dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,host_actor=202,applied=True)|changes))
    def joined(self):
        self.escrow();self.ready();self.stats(host=80);self.apply_join()
        self.assertEqual(self.status()['phase'],'joined')
    def inp(self,player,action,**changes):
        return self.cmd(player,'reverse_input_'+action,offer_id=1,observation_seq=self.s.reverse.observed.seq,**changes)
    def test_fixed_origin_owner_role_and_separate_host_observation(self):
        initial=self.s.snapshot()
        self.b.pos['x']=19
        with self.assertRaises(CommandError):self.cmd(self.a,'reverse_observe',seq=1,event='start',troop=1,location=[51,18,46],owner_actor=10)
        with self.assertRaises(CommandError):self.obs('start',troop=1,location=[51,19,46],owner_actor=10)
        with self.assertRaises(CommandError):self.obs('start',troop=1,location=[51,18,46],owner_actor=11)
        self.start()
        self.assertEqual(self.status()['origin'],[51,18,46])
        self.assertNotIn('reverse_status',self.s.snapshot())
        self.assertEqual(self.s.snapshot()['battle_observation'],initial['battle_observation'])
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,40],guest_actor=0))
        self.obs('action',side='actor',subject=10,item=1)
        self.assertEqual(self.s.observed_battle.seq,1)
        self.assertEqual(self.s.reverse.observed.seq,3)
        self.a.pos['y']=41
        with self.assertRaises(CommandError):self.offer()
        self.s.command(self.a,dict(type='battle_observe',seq=2,event='end',result=1))
        self.offer();self.assertEqual(self.status()['phase'],'offered')
    def test_distance_six_vs_five_offmap_and_readiness(self):
        self.start()
        with self.assertRaises(CommandError):self.offer()
        self.a.pos.update(map_id=53,y=41)
        with self.assertRaises(CommandError):self.offer()
        self.a.pos['map_id']=51
        for changes in (dict(host_safe=False),dict(checkpoint_idle=False),dict(world_revision=99),dict(observation_seq=1),dict(character=dict(self.hchar,hp=0))):
            with self.assertRaises(CommandError):self.offer(**changes)
        self.offer();self.assertTrue(self.s.reverse.host_locked(self.s))
        with self.assertRaises(CommandError):self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,41],guest_actor=0))
        with self.assertRaises(CommandError):self.s.command(self.a,dict(type='world_patch',expected_revision=0,entries=[]))
    def test_two_part_escrow_and_permit_not_join(self):
        self.start();self.a.pos['y']=41;self.offer()
        with self.assertRaises(CommandError):self.ready()
        with self.assertRaises(CommandError):self.cmd(self.b,'reverse_offer_bag',offer_id=1,bag=self.hbag)
        self.cmd(self.a,'reverse_offer_bag',offer_id=1,bag=self.hbag)
        with self.assertRaises(CommandError):self.cmd(self.a,'reverse_offer_bag',offer_id=1,bag=self.hbag)
        out=self.s.world_query(dict(type='reverse_bag_status',lease_id=1,offer_id=1),slot=2)
        out['bag']['gold']=999
        self.assertEqual(self.s.reverse.offer['bag']['gold'],75)
        with self.assertRaises(CommandError):self.ready(host_actor=10)
        with self.assertRaises(CommandError):self.ready(safe_boundary=False)
        self.a.pos['y']=40
        with self.assertRaises(CommandError):self.ready()
        self.a.pos['y']=41;self.ready()
        self.assertEqual(self.status()['phase'],'permitted')
        self.assertEqual(self.s.reverse.observed.guest_actor,0)
        with self.assertRaises(CommandError):self.apply_join()
        with self.assertRaises(CommandError):self.inp(self.b,'open',input_id=1,actor=202,options=[['skill',1,[0]]])
        self.stats(host=80);self.apply_join()
        self.assertEqual(self.s.reverse.observed.guest_actor,202)
    def test_offer_rejects_pending_event_equip_dialogue_and_unsupported_lease(self):
        from time import monotonic
        self.start();self.a.pos['y']=41
        self.s.event_intents.pending={'id':1,'created':self.s.event_intents.clock()}
        with self.assertRaises(CommandError):self.offer()
        self.s.event_intents.pending=None
        self.s.guest_character.equip_request={'id':1,'created':monotonic()}
        with self.assertRaises(CommandError):self.offer()
        self.s.guest_character.equip_request=None;self.s.dialogue.value={'map_id':51}
        with self.assertRaises(CommandError):self.offer()
        self.s.dialogue.value=None;self.offer()
        self.s.command(self.b,dict(type='solo_cancel',lease_id=1))
        self.a.pos['y']=40
        self.s.command(self.b,dict(type='solo_request',map_id=51,event_id=15,troop=3,bag_revision=1,character_revision=1))
        self.s.command(self.a,dict(type='solo_approve',lease_id=2,accepted=True,bag_revision=1,character_revision=1))
        self.assertEqual(self.status()['phase'],'unavailable')
        self.assertEqual(self.s.solo.current()['phase'],'active')
    def test_malformed_observation_and_roster_never_mutate(self):
        self.escrow()
        seq=self.s.reverse.observed.seq
        for subject in ([],{},True,202):
            with self.assertRaises(CommandError):self.obs('action',side='actor',subject=subject,item=1)
        self.assertEqual(self.s.reverse.observed.seq,seq)
        self.ready()
        with self.assertRaises(CommandError):
            self.obs('stats',stats={'actors':[[10,0,100,100,0,0,0,0],[10,1,100,100,0,0,0,0]],'enemies':[]})
        with self.assertRaises(CommandError):self.apply_join(applied=False)
        self.assertEqual(self.status()['phase'],'permitted')
        self.stats(host=80);self.apply_join()
        with self.assertRaises(CommandError):self.stats()
        self.assertEqual(self.status()['phase'],'joined')
    def test_observer_end_drops_only_unpermitted_offer(self):
        self.escrow();self.obs('end',result=1)
        self.assertEqual(self.status()['phase'],'ended')
        self.assertEqual(self.status()['last_outcome'],'ended')
        self.assertFalse(self.s.reverse.host_locked(self.s))
        self.s.command(self.b,dict(type='solo_finish',lease_id=1,result=1,bag=self.gbag,character=self.gchar))
        self.assertEqual(self.s.solo.current()['phase'],'finished')
        self.assertEqual(self.s.progress.values,{})
    def test_reverse_input_roles_pages_exact_seq_and_death_epoch(self):
        self.joined()
        options=[['skill',i,[0]] for i in range(1,65)]
        with self.assertRaises(CommandError):self.inp(self.a,'open',input_id=1,actor=202,options=options)
        with self.assertRaises(CommandError):self.inp(self.b,'open',input_id=1,actor=202,options=[['escape',0,[-1]]])
        self.inp(self.b,'open',input_id=1,actor=202,options=options)
        seq=self.s.reverse.observed.seq
        page=self.s.world_query(dict(type='reverse_options',lease_id=1,offer_id=1,observation_seq=seq,input_id=1,cursor=60),slot=1)
        self.assertEqual(page['options'][-1],['skill',64,[0]])
        with self.assertRaises(CommandError):self.inp(self.b,'choose',input_id=1,kind='skill',item=64,target=0)
        with self.assertRaises(CommandError):self.cmd(self.a,'reverse_input_choose',offer_id=1,observation_seq=seq-1,input_id=1,kind='skill',item=64,target=0)
        self.stats(host=0);self.stats(host=80)
        with self.assertRaises(CommandError):self.inp(self.a,'choose',input_id=1,kind='skill',item=64,target=0)
        self.inp(self.b,'finish',input_id=1,accepted=False)
        self.inp(self.b,'open',input_id=2,actor=202,options=options)
        self.inp(self.a,'choose',input_id=2,kind='skill',item=64,target=0)
        self.inp(self.b,'finish',input_id=2,accepted=True)
        self.obs('action',side='actor',subject=202,item=64)
        self.assertEqual(self.s.reverse.observed.actions[-1]['subject'],202)
        self.assertEqual(self.s.observed_battle.seq,0)
    def test_guest_alone_finish_wins_prepermit_and_retires_optional_lane(self):
        self.escrow()
        # Even if the optional observer has not reported end yet.
        self.s.command(self.b,dict(type='solo_finish',lease_id=1,result=0,bag=self.gbag,character=self.gchar))
        self.assertEqual(self.s.solo.current()['phase'],'finished')
        self.assertTrue(self.s.progress.values['ss.51.13.D'])
        self.assertEqual(self.status()['phase'],'unavailable')
        with self.assertRaises(CommandError):self.obs('end',result=0)
    def test_permit_end_and_disconnect_hold_escrow_no_legacy_settlement(self):
        self.joined()
        self.obs('end',result=0)
        self.assertEqual(self.status()['phase'],'settlement_required')
        with self.assertRaises(CommandError):self.s.command(self.b,dict(type='solo_finish',lease_id=1,result=0,bag=self.gbag,character=self.gchar))
        with self.assertRaises(CommandError):self.s.command(self.b,dict(type='solo_cancel',lease_id=1))
        self.b.writer=None;self.s._disconnect_state(2)
        self.assertEqual(self.status()['phase'],'held')
        self.assertEqual(self.s.solo.current()['phase'],'active')
        self.assertEqual(self.s.reverse.offer['bag'],self.hbag)
        self.b.writer=object()
        self.assertEqual(self.status()['phase'],'held')
        self.assertEqual(self.s.progress.values,{})
    def test_prepermit_expiry_safe_permit_timeout_held(self):
        now=[1.0];self.s.reverse.clock=lambda:now[0]
        self.escrow();now[0]+=16
        self.assertEqual(self.status()['phase'],'watching')
        self.assertFalse(self.s.reverse.host_locked(self.s))
        self.offer();self.cmd(self.a,'reverse_offer_bag',offer_id=2,bag=self.hbag)
        self.cmd(self.b,'reverse_ready',offer_id=2,observation_seq=self.s.reverse.observed.seq,accepted=True,host_actor=202,safe_boundary=True,character=self.hchar,fidelity=self.hfidelity)
        now[0]+=16
        self.assertEqual(self.status()['phase'],'held')
        self.assertTrue(self.s.reverse.settlement_locked(self.s))
        with self.assertRaises(CommandError):self.cmd(self.a,'reverse_cancel_offer',offer_id=2)
    def test_unjoined_offer_denial_and_explicit_cancel(self):
        self.escrow()
        self.ready(accepted=False,host_actor=0,safe_boundary=False)
        self.assertEqual(self.status()['last_outcome'],'denied')
        self.offer();self.cmd(self.a,'reverse_cancel_offer',offer_id=2)
        self.assertEqual(self.status()['last_outcome'],'cancelled')
        self.assertEqual(self.status()['phase'],'watching')
    def test_escrow_query_authority_large_bag_and_snapshot_unchanged(self):
        self.start();self.a.pos['y']=41;self.offer()
        bag={'gold':999999999,'entries':[['item',i,999999] for i in range(1,2049)]}
        self.cmd(self.a,'reverse_offer_bag',offer_id=1,bag=bag)
        response=self.s.world_query(dict(type='reverse_bag_status',lease_id=1,offer_id=1),slot=1)
        self.assertEqual(len(response['bag']['entries']),2048)
        self.assertLessEqual(len(json.dumps(response,separators=(',',':')).encode())+40,MAX_FRAME)
        self.assertNotIn('reverse_bag_status',self.s.snapshot())
        with self.assertRaises(CommandError):self.s.world_query(dict(type='reverse_bag_status',lease_id=1,offer_id=1))
        with self.assertRaises(CommandError):self.s.world_query(dict(type='reverse_bag_status',lease_id=2,offer_id=1),slot=2)
    def test_exact_reverse_fidelity_shape_and_clone_proof(self):
        self.start();self.a.pos['y']=41
        for changes in (dict(clean=False),dict(skills=[1,1]),dict(skills=[2,1,33]),dict(params=[79,10]+[20]*6),dict(learned=[99]),dict(attack=True),dict(skills=list(range(1,130)))):
            with self.assertRaises(CommandError):self.offer(fidelity=dict(self.hfidelity,**changes))
        self.offer();self.cmd(self.a,'reverse_offer_bag',offer_id=1,bag=self.hbag)
        out=self.s.world_query(dict(type='reverse_character_status',lease_id=1,offer_id=1),slot=2)
        self.assertEqual(out['fidelity'],self.hfidelity)
        out['fidelity']['params'][0]=99
        for changes in (dict(character=dict(self.hchar,hp=79)),dict(fidelity=dict(self.hfidelity,params=[101,10]+[20]*6)),dict(fidelity=dict(self.hfidelity,skills=[1,2,33,99])),dict(fidelity=None)):
            with self.assertRaises(CommandError):self.ready(**changes)
        self.assertEqual(self.status()['phase'],'escrowed')
        self.ready();self.assertEqual(self.status()['phase'],'permitted')
    def victory(self):
        self.joined()
        self.obs('stats',stats={'actors':[[10,0,90,100,3,10,0,0],[202,1,79,100,2,10,0,0]],
                                'enemies':[[1,0,0,100,0,0,0,0]]})
        self.obs('end',result=0)
        self.assertEqual(self.status()['phase'],'settlement_required')
    def part(self,participant,player=None,**changes):
        kind='reverse_settle_host' if participant==1 else 'reverse_settle_guest'
        char=dict(self.hchar if participant==1 else self.gchar,exp=180)
        bag=dict(self.hbag if participant==1 else self.gbag,gold=125 if participant==1 else 150)
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,result=0,bag_revision=1,character_revision=1,character=char,bag=bag)
        return self.cmd(player or self.b,kind,**(fields|changes))
    def ack(self,player,**changes):
        fields=dict(offer_id=1,observation_seq=self.s.reverse.observed.seq,bag_revision=2,character_revision=2)
        return self.cmd(player,'reverse_settle_ack',**(fields|changes))
    def result(self,kind):
        return self.s.world_query(dict(type='reverse_result_'+kind,lease_id=1,offer_id=1),slot=1)
    def test_reverse_victory_stages_then_atomically_commits_both_parts(self):
        self.victory()
        self.assertTrue(self.part(1))
        self.assertFalse(self.part(1))
        with self.assertRaises(CommandError):self.part(1,bag=dict(self.hbag,gold=126))
        with self.assertRaises(CommandError):self.result('host')
        self.assertEqual(self.s.guest_bag.revision,1);self.assertEqual(self.s.guest_character.revision,1)
        self.assertEqual(self.s.progress.revision,0)
        self.assertTrue(self.part(2))
        self.assertEqual(self.status()['phase'],'committed')
        self.assertEqual(self.s.progress.revision,1)
        self.assertTrue(self.s.progress.values['ss.51.13.D'])
        self.assertEqual(self.result('host')['bag']['gold'],125)
        with self.assertRaises(CommandError):self.s.world_query(dict(type='reverse_result_host',lease_id=1,offer_id=1,observation_seq=1),slot=2)
        with self.assertRaises(CommandError):self.s.world_query(dict(type='reverse_settlement_status',lease_id=2),slot=1)
        self.assertEqual(self.result('guest')['bag']['gold'],150)
        self.assertEqual(self.s.guest_bag.bag['gold'],150)
        self.assertFalse(self.part(2))
        self.assertEqual(self.s.progress.revision,1)
        self.assertEqual(self.s.solo.current()['phase'],'finished')
    def test_reverse_victory_requires_proof_roles_identity_revisions(self):
        self.victory()
        for changes in (dict(player=self.a),dict(lease_id=2),dict(offer_id=2),dict(observation_seq=1),dict(result=1),dict(bag_revision=2),
                        dict(character_revision=2),dict(character=dict(self.hchar,hp=0)),dict(character=dict(self.hchar,template=10)),
                        dict(character=dict(self.hchar,equips=[])),dict(character=dict(self.hchar,exp=149))):
            with self.assertRaises(CommandError):self.part(1,**changes)
        self.assertEqual(self.s.progress.revision,0)
        self.assertEqual(self.s.reverse.settlement['parts'],{})
    def test_reverse_victory_patch_failure_can_retry_without_mutation(self):
        from unittest.mock import patch
        self.victory();self.part(2)
        with patch.object(self.s.progress,'_persist',side_effect=OSError('simulated disk failure')):
            with self.assertRaises(CommandError):self.part(1)
        self.assertEqual(self.s.reverse.settlement['parts'].keys(),{2})
        self.assertEqual(self.s.progress.revision,0);self.assertEqual(self.s.guest_bag.revision,1)
        self.assertEqual(self.s.solo.current()['phase'],'active')
        self.assertTrue(self.part(1));self.assertEqual(self.s.progress.revision,1)
    def test_reverse_victory_reconnect_and_both_ack_replay(self):
        self.victory();self.part(2);self.a.writer=None;self.s._disconnect_state(1)
        self.assertEqual(self.status()['phase'],'settlement_required')
        with self.assertRaises(CommandError):self.part(1)
        self.a.writer=object();self.part(1);self.assertTrue(self.ack(self.b))
        self.b.writer=None;self.s._disconnect_state(2)
        self.assertEqual(self.status()['phase'],'committed')
        self.assertEqual(self.result('guest')['bag']['gold'],150)
        with self.assertRaises(CommandError):self.s.command(self.a,dict(type='solo_ack',lease_id=1))
        with self.assertRaises(CommandError):self.ack(self.a,bag_revision=1)
        self.assertFalse(self.ack(self.b))
        self.b.writer=object();self.assertTrue(self.ack(self.a))
        self.assertEqual(self.status()['phase'],'retired')
        self.assertIsNone(self.s.solo.current())
        self.assertFalse(self.ack(self.a));self.assertFalse(self.ack(self.b))
        self.assertFalse(self.part(1));self.assertFalse(self.part(2))
        with self.assertRaises(CommandError):self.part(1,bag=dict(self.hbag,gold=999))
        self.assertFalse(self.s.reverse.host_locked(self.s))
        with self.assertRaises(CommandError):self.result('host')
        self.assertEqual(self.s.progress.revision,1)
    def test_reverse_victory_large_parts_stay_separate(self):
        self.victory()
        bag={'gold':999999999,'entries':[['weapon',i,999999] for i in range(1,2049)]}
        self.part(1,bag=bag);self.part(2,bag=bag)
        for kind in ('host','guest'):
            result=self.result(kind)
            self.assertEqual(len(result['bag']['entries']),2048)
            self.assertLessEqual(len(json.dumps(result,separators=(',',':')).encode())+40,MAX_FRAME)
        self.assertNotIn('reverse_result_host',self.s.snapshot())
    def test_reverse_stale_or_dead_victory_proof_is_never_settleable(self):
        self.joined()
        self.obs('stats',stats={'actors':[[10,0,90,100,3,10,0,0],[202,1,0,100,2,10,0,0]],
                                  'enemies':[[1,0,0,100,0,0,0,0]]})
        self.obs('end',result=0)
        with self.assertRaises(CommandError):self.part(1)
        self.assertIsNone(self.s.reverse.settlement)
