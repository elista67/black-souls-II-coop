from expanded_progress_rules import EXPANDED_RULES,LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE,validate_build_profile
from pickup_rules import PICKUP_EVENTS
LEGACY_STORY_RULES=dict(EXPANDED_RULES)
LEGACY_STORY_RULES['s.107']='bool'
PICKUP_STORY_RULES={**LEGACY_STORY_RULES,**{f'ss.{m}.{e}.A':'bool' for m,e in PICKUP_EVENTS}}
QUEST_RULES={'s.27':'bool','s.51':'bool','s.174':'bool','ss.1.6.A':'bool','ss.1.6.B':'bool','ss.101.9.A':'bool','v.11':'int'}
PRE_NPC_STORY_RULES={**PICKUP_STORY_RULES,**QUEST_RULES}
STAGED_QUEST_RULES={'s.108':'bool','s.109':'bool'}
PRE_MAP101_STORY_RULES={**PRE_NPC_STORY_RULES,**STAGED_QUEST_RULES}
# Host narrative transition: pending gate and committed route. Personal
# encounter counters and equipment-dependent branches remain unsynchronized.
MAP101_STORY_RULES={'s.501':'bool','s.502':'bool'}
PRE_STAGED_REWARD_STORY_RULES={**PRE_MAP101_STORY_RULES,**MAP101_STORY_RULES}
STAGED_REWARD_RULES={**{f'ss.101.16.{ch}':'bool' for ch in 'ABCD'},'s.506':'bool'}
PRE_CHOICE_REWARD_STORY_RULES={**PRE_STAGED_REWARD_STORY_RULES,**STAGED_REWARD_RULES}
CHOICE_REWARD_RULES={'ss.51.95.A':'bool'}
PRE_BONFIRE_STORY_RULES={**PRE_CHOICE_REWARD_STORY_RULES,**CHOICE_REWARD_RULES}
BONFIRE_RULES={'ss.29.15.A':'bool'}
PRE_BONFIRE37_STORY_RULES={**PRE_BONFIRE_STORY_RULES,**BONFIRE_RULES}
BONFIRE37_RULES={'ss.37.18.A':'bool','s.141':'bool'}
PRE_BONFIRE53_STORY_RULES={**PRE_BONFIRE37_STORY_RULES,**BONFIRE37_RULES}
BONFIRE53_RULES={'ss.53.13.A':'bool','s.129':'bool'}
STORY_RULES={**PRE_BONFIRE53_STORY_RULES,**BONFIRE53_RULES}

def story_rules(profile=LEGACY_BUILD_PROFILE):
    rows=dict(STORY_RULES)
    if validate_build_profile(profile)==FULL_BUILD_PROFILE:
        assert 'ss.37.37.D' not in rows
        rows['ss.37.37.D']=rows.pop('ss.37.8.D')
    return rows
