"""Reviewed story dialogue page signatures (command numbers only)."""
QUEST_PAGES={(1, 6): [(1, [250, 101, 401, 123, 0], [(123, ['A', 0])]), (1, [250, 101, 401, 123, 0], [(123, ['B', 0])])], (101, 9): [(0, [101, 401, 401, 101, 401, 401, 401, 401, 101, 401, 401, 401, 121, 0], [(121, [174, 174, 0])]), (0, [101, 401, 401, 401, 101, 401, 401, 401, 101, 401, 401, 101, 401, 401, 401, 123, 0], [(123, ['A', 0])])], (101, 15): [(0, [101, 401, 401, 401, 101, 401, 401, 102, 402, 101, 401, 401, 0, 402, 101, 401, 401, 0, 404, 101, 401, 401, 401, 401, 221, 121, 121, 121, 222, 0], [(121, [501, 501, 1]), (121, [502, 502, 0]), (121, [174, 174, 0])])], (101, 5): [(0, [101, 401, 401, 401, 101, 401, 401, 401, 101, 401, 401, 401, 101, 401, 401, 121, 0], [(121, [51, 51, 0])])]}
# Reviewed early stages only; later reward/conditional pages remain host-only.
STAGED_QUEST_PAGES={(51, 95): [(0, [121, 241, 250, 101, 401, 101, 401, 401, 401, 102, 402, 101, 401, 250, 101, 401, 401, 101, 401, 401, 401, 212, 205, 505, 505, 505, 505, 505, 505, 505, 505, 505, 505, 505, 230, 121, 0, 404, 121, 0], [(121, [7, 7, 0]), (121, [108, 108, 0]), (121, [7, 7, 1])])], (51, 96): [(1, [205, 505, 505, 212, 121, 0], [(121, [109, 109, 0])])], (51, 97): [(1, [205, 505, 505, 212, 121, 0], [(121, [109, 109, 0])])]}
QUEST_PAGES.update(STAGED_QUEST_PAGES)
# Exact reviewed stage2 native route to NPC8 plus post-s27 text.
# Personal item/debit/transfer pages remain excluded. Ruby checks the exact
# route, presentation parameters, active state and source identity.
QUEST_PAGES[(1,6)].append((1,[250,101,401,250,230,205,505,505,505,505,505,505,505,505,505,505,230,251,250,121,224,0],[(121,[27,27,0])]))
QUEST_PAGES[(1,6)].append((1,[250,101,401,0],[]))
STAGED_REWARD_EVENT=(101,16)
STAGED_REWARD_PAGES=[(0,[123,0],[(123,[ch,0])]) for ch in 'ABCD']+[(0,[128,128,121,0],[(121,[506,506,0])])]
STAGED_REWARD_ITEMS=((87,1),(88,1))
QUEST_PAGES[STAGED_REWARD_EVENT]=STAGED_REWARD_PAGES
# Map51/e95 p3 native ChoiceEX merged reward and p4 reminder have exact separate
# host guards. Native event text is never copied by this metadata catalog.
MAP51_CHOICE_REWARD_PAGE=(0,[121,241,250,101,401,401,101,401,102,402,128,0,402,126,0,402,126,0,402,126,0,404,102,402,126,0,402,126,0,404,123,121,0],[(121,[7,7,0]),(123,['A',0]),(121,[7,7,1])])
MAP51_CHOICE_REMINDER_PAGE=(0,[121,241,250,101,401,102,402,0,404,121,0],[(121,[7,7,0]),(121,[7,7,1])])
QUEST_PAGES[(51,95)]=QUEST_PAGES[(51,95)]+[MAP51_CHOICE_REWARD_PAGE,MAP51_CHOICE_REMINDER_PAGE]
QUEST_EVENTS=frozenset(QUEST_PAGES)

# Full 1.4 numeric review only; native runtime proof remains pending.
FULL_MAP101_TRANSITION_PAGE=(0,[101,401,401,401,101,401,401,102,402,101,401,401,0,402,101,401,401,401,0,404,101,401,401,401,401,221,121,121,121,222,0],[(121,[501,501,1]),(121,[502,502,0]),(121,[174,174,0])])
FULL_PURE_DIALOGUE_PAGES={(53,2):(5,29,19),(101,31):(17,24,None)}
