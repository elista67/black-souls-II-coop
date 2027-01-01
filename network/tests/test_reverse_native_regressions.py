"""Native Ruby source contracts for previously reproduced RGSS regressions.

These tests pin the narrow reviewed paths; they do not execute the game.
The protocol tests and real-engine proof remain independent.
"""
from pathlib import Path
import re
import unittest

from reverse_battle import REVERSE_EVENTS, ReverseBattle
from expanded_progress_rules import LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE

ROOT = Path(__file__).resolve().parents[2]


def source(role, module):
    return (ROOT / role / 'Mods' / module / 'main.rb').read_text(encoding='utf-8')


def method(text, name):
    """Extract one top-level module/class method, not unrelated occurrences."""
    match = re.search(r'^  def ' + re.escape(name) + r'(?:\([^\n]*\))?\s*\n(.*?)^  end\s*$', text, re.M | re.S)
    if not match:
        raise AssertionError(f'Native method missing: {name}')
    return match.group(1)


class ReverseNativeRegressionContracts(unittest.TestCase):
    def setUp(self):
        self.owner = source('guest', 'bs2_coop_reverse_owner')
        self.join = source('host', 'bs2_coop_reverse_host_join')
        self.preview = source('host', 'bs2_coop_reverse_preview')

    def test_native_victory_guard_precedes_single_flag_mutation_and_ack(self):
        body = method(self.owner, 'self.settlement_tick')
        committed = body.split("when 'committed'", 1)[1].split("when 'retired'", 1)[0]
        self.assertRegex(committed, r"raise '[^']+' unless \$game_map\.map_id==@map && reviewed_encounter\?\(@map,@event,@troop\)")
        guard = committed.index('reviewed_encounter?(@map,@event,@troop)')
        key = committed.index("key=[@map,@event,'D']")
        write = committed.index('$game_self_switches[key]=true')
        ack = committed.index('send_control(:settle_ack,')
        self.assertLess(guard, key)
        self.assertLess(key, write)
        self.assertLess(write, ack)
        self.assertEqual(committed.count('$game_self_switches[key]=true'), 1)
        self.assertIn('unless @victory[:flag_applied]', committed[key:write])
        self.assertIn("raise 'local victory flag reverted before ack' unless $game_self_switches[key]", committed[write:ack])

    def test_reviewed_ruby_encounter_tuples_match_exact_server_allowlist(self):
        # The source shapes intentionally pin the native allowlist, including
        # exact map/event conjunction and the exact reviewed enemy rosters.
        # Any expansion must be reviewed on both native peers and server.
        shared={(51,13,1),(51,14,1),(53,15,8)}
        legacy=shared|{(37,8,troop) for troop in range(65,71)}
        full=shared|{(37,37,troop) for troop in range(65,71)}
        self.assertEqual(REVERSE_EVENTS,legacy)
        old_lane=ReverseBattle(build_profile=LEGACY_BUILD_PROFILE)
        full_lane=ReverseBattle(build_profile=FULL_BUILD_PROFILE)
        self.assertEqual(old_lane.reviewed_events,legacy)
        self.assertEqual(full_lane.reviewed_events,full)
        for troop in range(65,71):
            self.assertNotIn((37,37,troop),old_lane.reviewed_events)
            self.assertNotIn((37,8,troop),full_lane.reviewed_events)
        for role in ('host','guest'):
            profile=source(role,'bs2_coop_event_interaction').split('module BS2BuildProfile',1)[1].split('module BS2CoopEventInteraction',1)[0]
            self.assertIn("PROFILE=ENV['BS2_COOP_BUILD_PROFILE'] || 'legacy_17'",profile)
            self.assertIn("unless ['legacy_17','full_1_4'].include?(PROFILE)",profile)
            self.assertIn("def self.full?;PROFILE=='full_1_4';end",profile)
            self.assertIn("def self.tier_event_id;full? ? 37 : 8;end",profile)
            self.assertEqual(profile.count('def self.tier_event_id;'),1)
        for text in (self.owner,self.join):
            with self.subTest(role='guest' if text is self.owner else 'host'):
                roster = method(text, 'self.multi_enemy_roster')
                self.assertEqual(roster.split(), [
                    'return', '[8]', 'if', 'map==53', '&&', 'event==15', '&&', 'troop==8',
                    'return', 'nil', 'unless', 'map==37', '&&', 'event==BS2BuildProfile.tier_event_id',
                    '{65=>[40],66=>[40,40],67=>[40,40,40],68=>[41],69=>[41,41],70=>[41,41,41]}[troop]',
                ])
                reviewed = method(text, 'self.reviewed_encounter?').strip()
                self.assertEqual(reviewed, '(map==51 && [13,14].include?(event) && troop==1) || !!multi_enemy_roster(map,event,troop)')

    def test_native_enemy_choice_uses_troop_index_not_filtered_window_row(self):
        body = method(self.preview, 'on_native_enemy_ok')
        self.assertIn('enemy=@native_enemy_window.enemy', body)
        self.assertIn("choice=[@native_selected_kind||'skill',skill,enemy.index]", body)
        self.assertNotIn('@native_enemy_window.index', body)
        self.assertRegex(body, r'if @native_input_state\[:choices\]\.include\?\(choice\) && BS2CoopReverseInput\.send_choice\(@native_input_state,choice\)')
        self.assertIn('log(marker,@native_input_actor.id,skill,enemy.index)', body)

    def test_native_owner_revalidates_index_before_committing_action(self):
        validate = method(self.owner, 'self.validate_remote')
        self.assertIn('$game_troop.alive_members.any?{|e|e.index==target}', validate)
        self.assertIn('remote_single_skill_targets(a,skill).include?(target)', validate)
        tick = method(self.owner, 'self.remote_tick')
        accepting = tick.split('when :accepted', 1)[1]
        self.assertLess(accepting.index('validate_remote(r)'), accepting.index('skill,target=r[:choice]'))
        self.assertIn('a.set_attack;a.target_index=target', accepting)
        self.assertRegex(accepting, r'elsif private_single_skill_enabled\?\(skill\) && skill!=r\[:guard\]\s+a\.set_skill\(skill\);a\.target_index=target')

    def test_quick_skill_normal_exact_identity_only_and_unknown_fail_closed(self):
        # A normal attack/skill can leave an ordinary native marker behind.
        # Nil and exact untagged native Skill/Item are the only idle cases.
        body = method(self.owner, 'self.remote_quick_idle?')
        ordered = (
            'return false unless scene.is_a?(Scene_Battle)',
            'return false if scene.instance_variable_get(:@hzm_vxa_quickSkill_active)',
            'marker=scene.instance_variable_get(:@hzm_vxa_quickSkill_skill)',
            'return true if marker.nil?',
            'native=if marker.is_a?(RPG::Skill)',
            '$data_skills[marker.id]',
            'elsif marker.is_a?(RPG::Item)',
            '$data_items[marker.id]',
            'return false unless native.equal?(marker) && marker.respond_to?(:hzm_vxa_note_match) &&',
            'defined?(HZM_VXA::QuickSkill::QUICK_KEYS)',
            '!marker.hzm_vxa_note_match(HZM_VXA::QuickSkill::QUICK_KEYS)',
            'rescue StandardError',
            'false',
        )
        offset = 0
        for line in ordered:
            offset = body.index(line, offset) + len(line)
        self.assertEqual(body.count('return true'), 1)
        self.assertRegex(body, r'rescue StandardError\s+false\s*$')
        self.assertNotIn('native.id==marker.id', body)

    def test_quick_idle_gate_applies_to_reviewed_skill28_input(self):
        body = method(self.owner, 'self.remote_single_skill_targets')
        skill28 = body.split('if id==28', 1)[1].split('    end', 1)[0]
        self.assertIn('return [] if owner_departed? || @owner_transition || a.confusion?', skill28)
        self.assertIn('scene=SceneManager.scene', skill28)
        self.assertRegex(skill28, r'return \[\] unless actors\.length==2 && actors\[0\]\.id==@owner && actors\[1\]\.equal\?\(a\) &&\s+remote_quick_idle\?\(scene\)')
        self.assertIn('remote_single_skill_targets(a,skill).include?(target)', method(self.owner, 'self.validate_remote'))


if __name__ == '__main__':
    unittest.main()
