"""Private native intro class seed contracts. Ruby runtime proof is separate."""
from pathlib import Path
from copy import deepcopy
import re
import unittest
from gameplay import CommandError
from guest_bag import GuestBag
from guest_character import GuestCharacter
from story_progress_rules import STORY_RULES
ROOT=Path(__file__).resolve().parents[2]
def src(role,name):return (ROOT/role/'Mods'/name/'main.rb').read_text(encoding='utf-8')
def method(text,name):
    m=re.search(r'^  def '+re.escape(name)+r'(?:\([^\n]*\))?\s*\n(.*?)^  end\s*$',text,re.M|re.S)
    if not m:raise AssertionError(name)
    return m.group(1)
class StartingClassNativeContract(unittest.TestCase):
    def test_exact_native_completion_and_private_fields(self):
        expected=None
        for role in ('host','guest'):
            text=src(role,'bs2_coop_shared_event');body=method(text,'self.class_ready?')
            if expected is not None:self.assertEqual(body,expected)
            expected=body
            self.assertIn('INTRO_MAPS=[185,7,110,97,98,99].freeze',text)
            self.assertIn('INTRO_MAPS.include?($game_map.map_id) || !$game_switches[102]',body)
            self.assertIn('selection=$game_variables[6];actor=$game_party.leader',body)
            self.assertIn('!(1..9).include?(selection) || !actor || actor.id!=selection+1',body)
            self.assertIn('@intro_ready_party=nil;@intro_ready_selection=nil',body)
            # Map99's original interpreter continues on Map1 after transfer;
            # the first outside-intro frame is not sufficient while busy.
            self.assertIn('@intro_ready_party.equal?($game_party) && @intro_ready_selection==selection',body)
            self.assertLess(body.index('return false unless safe_map?'),body.index('@intro_ready_party=$game_party'))
            safe=method(text,'self.safe_map?')
            self.assertIn('!$game_map.interpreter.running?',safe)
            self.assertIn('!$game_message.busy?',safe)
            self.assertIn('!$game_player.transfer?',safe)
            self.assertIn('INTRO_MAPS.include?($game_map.map_id)',method(text,'self.personal_intro_map?'))
            self.assertNotIn('set_local',body)
            self.assertIn('safe_map? && class_ready?',method(text,'self.enable'))
            self.assertIn('safe_map? && $game_map.map_id!=1 && class_ready?',method(text,'self.auto_enable'))
            self.assertIn('!safe_map? || !class_ready?',method(text,'self.update'))
            self.assertIn('BS2Progress.class_ready?',method(src(role,'bs2_coop_avatar'),'self.emit'))
        for key in ('v.6','v.14','v.54','s.102','s.103','ss.110.8.A','ss.7.1.A'):
            self.assertNotIn(key,STORY_RULES)
    def test_guest_seed_character_before_bag_and_identity_before_import(self):
        char=src('guest','bs2_coop_guest_character');bag=src('guest','bs2_coop_guest_inventory');progress=src('guest','bs2_coop_shared_event')
        ready=method(char,'self.native_identity_ready?');self.assertIn('BS2Progress.class_ready?',ready)
        self.assertIn('return !require_seeded unless value',ready)
        self.assertIn('actor.id==value[:template] && actor.class_id==value[:class_id]',ready)
        self.assertIn('BS2CoopGuestCharacter.native_identity_ready?',method(progress,'self.enable'))
        tick=method(bag,'self.map_tick')
        self.assertLess(tick.index('native_identity_ready?(true)'),tick.index('apply_party(state[:bag])'))
        self.assertLess(tick.index('native_identity_ready?(true)'),tick.index('submit(canonical(party_bag))'))
        c=method(char,'self.guest_tick')
        self.assertLess(c.index('BS2Progress.class_ready?'),c.index('submit(capture(actor,actor.id))'))
        self.assertLess(c.index('actor.id!=value[:template] || actor.class_id!=value[:class_id]'),c.index('apply(actor,value)'))
        self.assertIn('native_identity_ready?(true)',method(progress,'self.update'))
        self.assertIn('BS2Progress.class_ready?',method(src('host','bs2_coop_guest_slot'),'self.spawn_guest'))
    def test_dialogue_follow_and_manual_activation_cannot_bypass(self):
        for role in ('guest','host'):
            d=src(role,'bs2_coop_dialogue')
            self.assertIn('!BS2Progress.personal_intro_map?',method(d,'self.host_report'))
            self.assertIn('BS2Progress.personal_intro_map?',method(d,'self.guest_poll'))
        follow=src('guest','bs2_coop_follow_host')
        self.assertIn('@enabled=false',follow)
        for name in ('self.toggle','self.request_transfer','self.tick'):
            m=method(follow,name);self.assertIn('BS2Progress.class_ready?',m);self.assertIn('native_identity_ready?(true)',m)
        self.assertIn('BS2Progress::INTRO_MAPS.include?(pos[0])',method(follow,'self.request_transfer'))
        self.assertIn('BS2Progress::INTRO_MAPS.include?(pos[0])',method(follow,'self.toggle'))
        self.assertIn('native_identity_ready?(true)',method(src('guest','bs2_coop_dialogue'),'self.guest_poll'))
    def test_failed_first_offer_can_retry_without_mutating_existing_seed(self):
        for mod in ('bs2_coop_guest_character','bs2_coop_guest_inventory'):
            receipt=method(src('guest',mod),'self.receipt')
            self.assertIn("@offered=false if a[1]=='rejected'",receipt)
            self.assertIn('@pending=nil;@offered=false',receipt)
class ExistingCharacterContract(unittest.TestCase):
    def test_reconnect_cannot_reseed_authoritative_class_and_personal_bag(self):
        c=GuestCharacter();b=GuestBag();char=dict(template=3,class_id=2,level=1,exp=0,hp=100,mp=20,tp=0,equips=[])
        bag=dict(gold=1000,entries=[]);c.seed(char);b.seed(bag)
        for candidate in (dict(char,template=9,class_id=8),dict(char,class_id=8)):
            with self.assertRaises(CommandError):c.offer(2,{'character':candidate},{1,2})
        with self.assertRaises(CommandError):b.offer(2,{'bag':dict(gold=0,entries=[['item',30,5]])},{1,2})
        self.assertEqual(c.snapshot()['character'],char);self.assertEqual(b.snapshot()['bag'],bag)
        self.assertEqual((c.revision,b.revision),(1,1))
    def test_disconnected_first_offer_leaves_state_empty(self):
        c=GuestCharacter();b=GuestBag()
        for target,kind in ((c,'character'),(b,'bag')):
            with self.assertRaises(CommandError):target.offer(2,{kind:None},{2})
            self.assertEqual(target.revision,0)
        char=dict(template=9,class_id=8,level=1,exp=0,hp=100,mp=20,tp=0,equips=[])
        self.assertTrue(c.offer(2,{'character':char},{1,2}))
        self.assertTrue(b.offer(2,{'bag':dict(gold=0,entries=[['item',30,5]])},{1,2}))
        self.assertEqual(c.snapshot()['character'],char)
