from expanded_progress_rules import EVENT_TROOPS,event_troops,LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE
from pickup_rules import PICKUP_EVENTS
from quest_rules import QUEST_EVENTS
DIALOGUE_EVENTS={(29, 23), (52, 49), (55, 5), (51, 4), (51, 74), (51, 71), (53, 44), (53, 41), (1, 9), (53, 47), (53, 53), (1, 12), (53, 50), (53, 56), (101, 20), (1, 15), (52, 33), (101, 17), (51, 95), (1, 30), (52, 36), (52, 48), (37, 75), (53, 34), (51, 70), (51, 79), (53, 46), (53, 43), (1, 11), (53, 49), (1, 14), (52, 32), (53, 52), (53, 55), (101, 19), (54, 5), (101, 31), (51, 57), (47, 20), (51, 5), (51, 72), (51, 75), (53, 42), (1, 13), (53, 48), (53, 54), (52, 31), (29, 11), (53, 2), (52, 34)}
STORY_TOUCH_EVENTS={(51, 93), (51, 94)}
BONFIRE_EVENTS={(29,15),(37,18),(53,13)}
ALL_EVENT_RULES=set(EVENT_TROOPS)|DIALOGUE_EVENTS|STORY_TOUCH_EVENTS|PICKUP_EVENTS|QUEST_EVENTS|BONFIRE_EVENTS

FULL_DEFERRED_STORY=frozenset({(51,95),(101,5),(101,9)})

def all_event_rules(profile=LEGACY_BUILD_PROFILE):
    # This is the structural migration only, not a full native validation.
    rules=set(event_troops(profile))|DIALOGUE_EVENTS|STORY_TOUCH_EVENTS|PICKUP_EVENTS|QUEST_EVENTS|BONFIRE_EVENTS
    return rules-FULL_DEFERRED_STORY if profile==FULL_BUILD_PROFILE else rules
