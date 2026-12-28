import unittest
from server import Session,Player
from gameplay import CommandError
from story_event_rules import ALL_EVENT_RULES
from story_progress_rules import STORY_RULES
from solo_battle import SOLO_EVENTS

class SoloBattleTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(progress_rules=STORY_RULES,event_rules=ALL_EVENT_RULES)
        self.a=Player(1,'Host','a',object(),dict(map_id=47,x=3,y=4));self.b=Player(2,'Guest','b',object(),dict(map_id=51,x=18,y=46));self.s.players={1:self.a,2:self.b}
        self.bag={'gold':100,'entries':[['item',1,3]]};self.char={'template':10,'class_id':9,'level':1,'exp':0,'hp':100,'mp':20,'tp':0,'equips':[[0,'none',0]]}
        self.s.guest_bag.offer(2,{'bag':self.bag},self.s.online());self.s.guest_character.offer(2,{'character':self.char},self.s.online())
        self.req=dict(type='solo_request',map_id=51,event_id=13,troop=1,bag_revision=1,character_revision=1)
    def active(self):
        self.s.command(self.b,self.req);self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertEqual(self.s.solo.current()['phase'],'active')
    def finish(self,result=0,**changes):
        bag={'gold':110 if result==0 else 100,'entries':[['item',1,2]]};char=dict(self.char,hp=55,exp=20 if result==0 else 0)
        msg=dict(type='solo_finish',lease_id=1,result=result,bag=bag,character=char);msg.update(changes);return self.s.command(self.b,msg)
    def test_guest_native_result_commits_both_states_and_flag_once(self):
        self.active();self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=129,location=[47,3,4],guest_actor=0))
        self.finish();self.assertEqual(self.s.solo.current()['phase'],'finished');self.assertEqual(self.s.guest_bag.bag['gold'],110);self.assertEqual(self.s.guest_character.value['hp'],55);self.assertTrue(self.s.progress.values['ss.51.13.D']);self.assertEqual(self.s.observed_battle.state,'active')
        with self.assertRaises(CommandError):self.finish()
        with self.assertRaises(CommandError):self.s.command(self.b,dict(type='solo_ack',lease_id=1))
        self.s.command(self.a,dict(type='solo_ack',lease_id=1));self.assertFalse(self.s.solo.locked())
        with self.assertRaises(CommandError):self.s.command(self.b,self.req)
    def test_escape_commits_spending_without_clear_flag_or_rewards(self):
        self.active();self.finish(1);self.assertFalse(self.s.progress.values.get('ss.51.13.D'));self.assertEqual(self.s.guest_bag.bag['gold'],100);self.assertEqual(self.s.guest_bag.bag['entries'],[['item',1,2]])
    def test_nonowners_unreviewed_stale_and_shared_battle_rejected(self):
        for p,msg in [(self.a,self.req),(self.b,dict(self.req,troop=3)),(self.b,dict(self.req,event_id=999)),(self.b,dict(self.req,bag_revision=2))]:
            with self.assertRaises(CommandError):self.s.command(p,msg)
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=129,location=[47,3,4],guest_actor=201))
        with self.assertRaises(CommandError):self.s.command(self.b,self.req)
    def test_reserved_guest_cannot_join_host_battle_or_be_overwritten(self):
        self.active()
        for msg in [dict(type='guest_bag_update',expected_revision=1,bag=self.bag),dict(type='guest_character_update',expected_revision=1,character=self.char),dict(type='battle_observe',seq=1,event='start',troop=129,location=[47,3,4],guest_actor=201),dict(type='world_patch',expected_revision=0,entries=[['ss.51.13.D',True]])]:
            with self.assertRaises(CommandError):self.s.command(self.a,msg)
        with self.assertRaises(CommandError):self.finish(character=dict(self.char,template=11))
        self.assertEqual(self.s.guest_bag.revision,1)
    def test_cancel_on_revision_race_and_disconnect(self):
        self.s.command(self.b,self.req);self.s.command(self.a,dict(type='guest_character_update',expected_revision=1,character=dict(self.char,tp=1)))
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1));self.assertFalse(self.s.solo.locked());self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')
        self.s.command(self.b,dict(self.req,character_revision=2));self.s.command(self.a,dict(type='solo_approve',lease_id=2,accepted=True,bag_revision=1,character_revision=2));self.s.solo.disconnect(2);self.assertFalse(self.s.solo.locked())

    def test_same_map_at_five_tiles_must_join_at_six_can_fight_separately(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=18,y=41)
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,46],guest_actor=0))
        with self.assertRaises(CommandError):self.s.command(self.b,dict(self.req,event_id=14))
        self.b.pos['y']=40
        self.s.command(self.b,dict(self.req,event_id=14))
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertEqual(self.s.solo.current()['phase'],'active')
        self.finish();self.assertTrue(self.s.progress.values['ss.51.14.D']);self.assertFalse(self.s.progress.values.get('ss.51.13.D'))
    def test_host_battle_ending_before_same_map_approval_cancels(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=17,y=32)
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,46],guest_actor=0))
        self.s.command(self.b,dict(self.req,event_id=14))
        self.s.command(self.a,dict(type='battle_observe',seq=2,event='end',result=1))
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertFalse(self.s.solo.locked());self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')

    def test_request_can_lag_but_approval_uses_exact_current_revision(self):
        self.s.command(self.a,dict(type='guest_character_update',expected_revision=1,character=dict(self.char,tp=7)))
        self.s.command(self.b,self.req)
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=2))
        self.assertEqual(self.s.solo.current()['character_revision'],2)
        self.finish(character=dict(self.char,hp=55,tp=7,exp=20));self.assertEqual(self.s.guest_character.value['tp'],7)

    def test_scoped_host_context_limits_conditional_enemy_groups(self):
        self.b.pos=dict(map_id=37,x=1,y=9);req=dict(self.req,map_id=37,event_id=8,troop=65)
        self.assertEqual(len(SOLO_EVENTS),32)
        with self.assertRaises(CommandError):self.s.command(self.b,req)
        with self.assertRaises(CommandError):self.s.command(self.b,dict(type='solo_context',tier=1))
        self.s.command(self.a,dict(type='solo_context',tier=1))
        self.assertEqual(self.s.solo.snapshot()['tier'],1)
        with self.assertRaises(CommandError):self.s.command(self.b,dict(req,troop=68))
        self.s.command(self.b,req)
        self.s.command(self.a,dict(type='solo_context',tier=2))
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertFalse(self.s.solo.locked())
        self.s.command(self.b,dict(req,troop=70))
        self.s.command(self.a,dict(type='solo_approve',lease_id=2,accepted=True,bag_revision=1,character_revision=1))
        self.assertEqual(self.s.solo.current()['troop'],70)
    def test_encounter_context_does_not_change_story_flags(self):
        self.s.command(self.a,dict(type='solo_context',tier=2))
        self.assertEqual(self.s.progress.values,{})
        self.s.command(self.a,dict(type='solo_context',tier=0))
        self.assertEqual(self.s.progress.values,{})
        with self.assertRaises(CommandError):self.s.command(self.a,dict(type='solo_context',tier=3))

    def test_native_defeat_can_restore_health_and_consume_souls_without_clearing_event(self):
        self.active()
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=129,location=[47,3,4],guest_actor=0))
        self.finish(2,bag={'gold':0,'entries':[['item',1,5]]},character=dict(self.char,hp=100))
        self.assertEqual(self.s.guest_bag.bag['gold'],0);self.assertEqual(self.s.guest_character.value['hp'],100)
        self.assertFalse(self.s.progress.values.get('ss.51.13.D'));self.assertEqual(self.s.observed_battle.state,'active')
    def test_defeat_cannot_award_souls_or_experience(self):
        self.active()
        with self.assertRaises(CommandError):self.finish(2,bag={'gold':101,'entries':[]})
        with self.assertRaises(CommandError):self.finish(2,character=dict(self.char,exp=20))
        self.assertEqual(self.s.guest_bag.revision,1);self.assertEqual(self.s.guest_character.revision,1)

    def test_guest_first_same_map_idle_host_threshold_and_later_distinct_fight(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=18,y=41)
        req=dict(self.req,event_id=14)
        with self.assertRaises(CommandError):self.s.command(self.b,req)
        self.b.pos['y']=40
        self.s.command(self.b,req)
        self.assertEqual(self.s.solo.current()['basis'],'host_idle')
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertEqual(self.s.solo.current()['phase'],'active')
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,46],guest_actor=0))
        self.finish()
        self.assertEqual(self.s.observed_battle.state,'active')
        self.assertEqual(self.s.observed_battle.guest_actor,0)
        self.assertTrue(self.s.progress.values['ss.51.14.D'])
        self.assertFalse(self.s.progress.values.get('ss.51.13.D'))

    def test_guest_first_after_ended_host_fight(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=18,y=40)
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,46],guest_actor=0))
        self.s.command(self.a,dict(type='battle_observe',seq=2,event='end',result=1))
        self.s.command(self.b,dict(self.req,event_id=14))
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertEqual(self.s.solo.current()['phase'],'active')

    def test_host_moving_inside_radius_before_guest_first_approval_cancels(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=18,y=40)
        self.s.command(self.b,dict(self.req,event_id=14))
        self.a.pos['y']=45
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertFalse(self.s.solo.locked())
        self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')

    def test_host_native_start_before_guest_first_approval_changes_basis(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=18,y=40)
        self.s.command(self.b,dict(self.req,event_id=14))
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,46],guest_actor=0))
        self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))
        self.assertFalse(self.s.solo.locked())
        self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')
        self.assertEqual(self.s.observed_battle.state,'active')
        # A fresh request in the now-active context can then succeed.
        self.s.command(self.b,dict(self.req,event_id=14))
        self.s.command(self.a,dict(type='solo_approve',lease_id=2,accepted=True,bag_revision=1,character_revision=1))
        self.assertEqual(self.s.solo.current()['phase'],'active')

    def test_shared_host_start_wins_against_requested_not_active_guest_lease(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=18,y=40)
        self.s.command(self.b,dict(self.req,event_id=14))
        self.b.pos['y']=41
        with self.assertRaises(CommandError):
            self.s.command(self.a,dict(type='battle_observe',seq=2,event='start',troop=1,location=[51,18,46],guest_actor=201))
        self.assertEqual(self.s.solo.current()['phase'],'requested')
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,46],guest_actor=201))
        self.assertFalse(self.s.solo.locked())
        self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')
        self.assertEqual(self.s.observed_battle.guest_actor,201)
        with self.assertRaises(CommandError):
            self.s.command(self.a,dict(type='solo_approve',lease_id=1,accepted=True,bag_revision=1,character_revision=1))

    def test_valid_join_cancels_request_but_not_active_lease(self):
        self.a.pos=dict(map_id=51,x=18,y=46);self.b.pos=dict(map_id=51,x=18,y=40)
        self.s.command(self.a,dict(type='battle_observe',seq=1,event='start',troop=1,location=[51,18,46],guest_actor=0))
        self.s.command(self.b,dict(self.req,event_id=14))
        self.b.pos['y']=41
        self.s.command(self.a,dict(type='battle_observe',seq=2,event='join',guest_actor=201))
        self.assertFalse(self.s.solo.locked())
        self.assertEqual(self.s.observed_battle.guest_actor,201)
        self.assertEqual(self.s.solo.last_result['outcome'],'cancelled')
