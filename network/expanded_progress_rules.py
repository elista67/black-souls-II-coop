"""Structurally reviewed candidates for this game build; engine smoke required."""
EVENT_TROOPS={(29, 24): (177,), (37, 8): (65, 66, 67, 68, 69, 70), (37, 31): (65, 66, 67, 68, 69, 70), (37, 32): (65, 66, 67, 68, 69, 70), (37, 33): (65, 66, 67, 68, 69, 70), (37, 34): (65, 66, 67, 68, 69, 70), (37, 35): (65, 66, 67, 68, 69, 70), (37, 36): (65, 66, 67, 68, 69, 70), (37, 38): (65, 66, 67, 68, 69, 70), (37, 39): (65, 66, 67, 68, 69, 70), (37, 40): (65, 66, 67, 68, 69, 70), (37, 42): (65, 66, 67, 68, 69, 70), (37, 43): (65, 66, 67, 68, 69, 70), (37, 44): (65, 66, 67, 68, 69, 70), (37, 45): (65, 66, 67, 68, 69, 70), (37, 46): (65, 66, 67, 68, 69, 70), (37, 48): (65, 66, 67, 68, 69, 70), (37, 49): (65, 66, 67, 68, 69, 70), (37, 50): (65, 66, 67, 68, 69, 70), (37, 51): (65, 66, 67, 68, 69, 70), (37, 52): (65, 66, 67, 68, 69, 70), (47, 7): (129,), (51, 13): (1,), (51, 14): (1,), (51, 15): (3,), (51, 16): (4,), (53, 15): (8,), (53, 16): (8,), (53, 17): (8,), (53, 19): (4,), (53, 20): (8,), (53, 21): (8,)}
EXPANDED_RULES={f"ss.{m}.{e}.D":"bool" for m,e in EVENT_TROOPS}

# Build profiles are explicit local-launcher selections, never wire inputs.
# The historical constants above intentionally preserve the exact v0.51 rules.
LEGACY_BUILD_PROFILE='legacy_17'
FULL_BUILD_PROFILE='full_1_4'
FULL_ORIGINAL_SHA='ed833c944fa3868c17182b6f88ac95b3fe2702ff6aaa4ad4918b6b2946122f61'
# Candidate only: not approved for the stock launcher or native runtime yet.
FULL_PATCHED_CANDIDATE_SHA='eab89a58fa33853c4f14c72d89bb4608ed2b34905fc7f687ba8562ef236b29a9'

def validate_build_profile(profile):
    if type(profile) is not str or profile not in (LEGACY_BUILD_PROFILE,FULL_BUILD_PROFILE):
        raise ValueError('unsupported local game build profile')
    return profile

def map37_tier_event_id(profile=LEGACY_BUILD_PROFILE):
    return 37 if validate_build_profile(profile)==FULL_BUILD_PROFILE else 8

def event_troops(profile=LEGACY_BUILD_PROFILE):
    rows=dict(EVENT_TROOPS)
    if validate_build_profile(profile)==FULL_BUILD_PROFILE:
        old=(37,8);new=(37,map37_tier_event_id(profile))
        assert old in rows and new not in rows
        rows[new]=rows.pop(old)
    return rows

def expanded_rules(profile=LEGACY_BUILD_PROFILE):
    return {f"ss.{m}.{e}.D":"bool" for m,e in event_troops(profile)}
