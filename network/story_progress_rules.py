from expanded_progress_rules import EXPANDED_RULES
from pickup_rules import PICKUP_EVENTS
LEGACY_STORY_RULES=dict(EXPANDED_RULES)
LEGACY_STORY_RULES['s.107']='bool'
PICKUP_STORY_RULES={**LEGACY_STORY_RULES,**{f'ss.{m}.{e}.A':'bool' for m,e in PICKUP_EVENTS}}
QUEST_RULES={'s.27':'bool','s.51':'bool','s.174':'bool','ss.1.6.A':'bool','ss.1.6.B':'bool','ss.101.9.A':'bool','v.11':'int'}
STORY_RULES={**PICKUP_STORY_RULES,**QUEST_RULES}
