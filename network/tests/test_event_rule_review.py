import unittest
from event_rule_review import review_map
class Obj:
    def __init__(self,fields):self.fields=fields
class Events:
    def __init__(self,pairs):self.pairs=pairs
def cmd(code,indent,params=()):
    return Obj({b'@code':code,b'@indent':indent,b'@parameters':list(params)})
def page(trigger,commands,cond=False):
    return Obj({b'@trigger':trigger,b'@list':commands,b'@condition':Obj({b'@self_switch_valid':cond,b'@self_switch_ch':b'D'})})
def root(pages):
    return Obj({b'@events':Events([(13,Obj({b'@pages':pages}))])})
class RuleReviewTests(unittest.TestCase):
    def test_explicit_victory_and_reset(self):
        p=page(2,[cmd(301,0,[0,1,True,True]),cmd(601,0),cmd(123,1,[b'D',0]),cmd(602,0),cmd(123,1,[b'B',0]),cmd(604,0)])
        r=page(4,[cmd(123,0,[b'D',1])],True)
        self.assertEqual(review_map(51,root([p,r])),{(51,13):(1,)})
    def test_never_allow_defeat_or_unconditional_switch(self):
        r=page(4,[cmd(123,0,[b'D',1])],True)
        cases=[
            page(2,[cmd(301,0,[0,1]),cmd(601,0),cmd(602,0),cmd(123,1,[b'D',0]),cmd(604,0)]),
            page(2,[cmd(301,0,[0,1]),cmd(123,0,[b'D',0])]),
            page(2,[cmd(301,0,[1,1]),cmd(601,0),cmd(123,1,[b'D',0]),cmd(604,0)]),
            page(0,[cmd(301,0,[0,1]),cmd(601,0),cmd(123,1,[b'D',0]),cmd(604,0)])
        ]
        for p in cases:self.assertEqual(review_map(51,root([p,r])),{})
        p=page(2,[cmd(301,0,[0,1]),cmd(601,0),cmd(123,1,[b'D',0]),cmd(604,0)])
        self.assertEqual(review_map(51,root([p,page(4,[],True)])),{})
