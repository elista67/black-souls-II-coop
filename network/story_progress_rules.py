from expanded_progress_rules import EXPANDED_RULES
STORY_RULES=dict(EXPANDED_RULES)
STORY_RULES["s.107"]="bool"

from pickup_rules import PICKUP_EVENTS
STORY_RULES.update({f"ss.{m}.{e}.A":"bool" for m,e in PICKUP_EVENTS})
