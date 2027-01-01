import tempfile,unittest
from pathlib import Path
from expanded_progress_rules import EVENT_TROOPS, LEGACY_BUILD_PROFILE as L,FULL_BUILD_PROFILE as F,FULL_ORIGINAL_SHA,FULL_PATCHED_CANDIDATE_SHA, event_troops
from story_event_rules import ALL_EVENT_RULES,all_event_rules,FULL_DEFERRED_STORY
from story_progress_rules import STORY_RULES,story_rules
from server import Session,Player
from portable_session import BUILD_TAG,REVERSE_BUILD_TAG
from archive_profile import classify_archive_hashes,profile_session_build_id
def session_build_id(reverse,digest):
    return profile_session_build_id(classify_archive_hashes(digest,FULL_ORIGINAL_SHA),BUILD_TAG,reverse,REVERSE_BUILD_TAG)
from gameplay import CommandError
from solo_battle import SoloBattle
from reverse_battle import ReverseBattle, REVERSE_MULTI_ENEMY_TROOPS
class FullM37ProfileTests(unittest.TestCase):
    def make(self,profile=F,reverse=False,**kw):
        cfg=dict(build_profile=profile,build_id=session_build_id(reverse,FULL_PATCHED_CANDIDATE_SHA) if profile==F else None, progress_rules=story_rules(profile),event_rules=all_event_rules(profile),reverse_enabled=reverse)
        cfg.update(kw)
        return Session(**cfg)
    def test_exact_route_and_schema_delta(self):
        old=event_troops(L);full=event_troops(F)
        self.assertEqual(len(old),32);self.assertEqual(len(full),32)
        self.assertEqual(set(old)-set(full),{(37,8)})
        self.assertEqual(set(full)-set(old),{(37,37)})
        self.assertEqual(old[(37,8)],full[(37,37)])
        self.assertEqual(old,EVENT_TROOPS)
        self.assertEqual(story_rules(L),STORY_RULES)
        self.assertEqual(len(story_rules(F)),95)
        self.assertEqual(set(story_rules(F))-set(STORY_RULES),{'ss.37.37.D'})
        self.assertEqual(set(STORY_RULES)-set(story_rules(F)),{'ss.37.8.D'})
        self.assertEqual(set(ALL_EVENT_RULES)-all_event_rules(F),{(37,8)}|FULL_DEFERRED_STORY)
        self.assertEqual(all_event_rules(F)-set(ALL_EVENT_RULES),{(37,37)})
    def test_solo_exact_tier_and_no_new_event_47(self):
        for profile,e,wrong in ((L,8,37),(F,37,8)):
            s=SoloBattle(build_profile=profile)
            self.assertFalse(s.allowed_troop(37,e,65))
            for tier,allowed in ((1,range(65,68)),(2,range(68,71))):
                s.context(1,{'tier':tier})
                for t in range(65,71):
                    self.assertEqual(s.allowed_troop(37,e,t),t in allowed)
                    self.assertFalse(s.allowed_troop(37,wrong,t))
                self.assertFalse(s.allowed_troop(37,47,369))
    def test_reverse_exact_reviewed_roster(self):
        old=ReverseBattle(build_profile=L);full=ReverseBattle(build_profile=F)
        expected={(m,37 if (m,e)==(37,8) else e,t):ids for (m,e,t),ids in REVERSE_MULTI_ENEMY_TROOPS.items()}
        self.assertEqual(full.reviewed_troops,expected)
        self.assertEqual(old.reviewed_troops,REVERSE_MULTI_ENEMY_TROOPS)
        self.assertTrue(any((m,e)==(37,37) for m,e,t in full.reviewed_events))
        self.assertFalse(any((m,e)==(37,8) for m,e,t in full.reviewed_events))
    def test_profile_and_fingerprint_bound(self):
        for reverse in (False,True):
            self.assertEqual(self.make(F,reverse).build_profile,F)
            for bad in (None,'not-a-build',session_build_id(not reverse,FULL_PATCHED_CANDIDATE_SHA)):
                with self.assertRaises(ValueError):self.make(F,reverse,build_id=bad)
            with self.assertRaises(ValueError):self.make(F,reverse,progress_rules=STORY_RULES)
            with self.assertRaises(ValueError):self.make(F,reverse,event_rules=ALL_EVENT_RULES)
            for fingerprint in (session_build_id(False,FULL_PATCHED_CANDIDATE_SHA),session_build_id(True,FULL_PATCHED_CANDIDATE_SHA)):
                with self.assertRaises(ValueError):self.make(L,reverse,build_id=fingerprint)
        with self.assertRaises(ValueError):event_troops('unknown')
    def test_old_flag_denied_and_exact_new_flag_committed(self):
        for profile,good,bad in ((L,'ss.37.8.D','ss.37.37.D'),(F,'ss.37.37.D','ss.37.8.D')):
            s=self.make(profile);p=Player(1,'host','token',object(),dict(map_id=37,x=1,y=9))
            s.players={1:p}
            with self.assertRaises(CommandError):s.command(p,dict(type='world_patch',expected_revision=0,entries=[[bad,True]]))
            self.assertEqual(s.progress.revision,0)
            s.command(p,dict(type='world_patch',expected_revision=0,entries=[[good,True]]))
            self.assertEqual(s.progress.values,{good:True})
    def test_native_guards_present_both_roles(self):
        root=Path(__file__).resolve().parents[2]
        for role in ('host','guest'):
            mods=root/role/'Mods'
            event=(mods/'bs2_coop_event_interaction/main.rb').read_text(encoding='utf-8')
            solo=(mods/'bs2_coop_solo/main.rb').read_text(encoding='utf-8')
            shared=(mods/'bs2_coop_shared_event/main.rb').read_text(encoding='utf-8')
            for sha in ('ed833c944fa3868c17182b6f88ac95b3fe2702ff6aaa4ad4918b6b2946122f61',FULL_PATCHED_CANDIDATE_SHA):
                self.assertIn(sha,event)
            self.assertIn('source.pages.length==4',solo)
            self.assertIn('route.wait',solo)
            self.assertIn('page.equal?(source.pages[tier-1])',solo)
            self.assertIn('reviewed_full_active_tier(e,id)',event)
            self.assertIn('source.x,source.y]==[1,9]',solo)
            self.assertIn("parts==[37,37,'D']",shared)
            self.assertIn('reviewed_full_origin?(source,37)',shared)
            self.assertEqual(shared.count('require_profile_rule!(parts)'),3)
if __name__=='__main__':unittest.main()