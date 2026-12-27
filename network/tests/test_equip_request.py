import unittest
from guest_character import GuestCharacter
from gameplay import CommandError
class EquipRequestTest(unittest.TestCase):
    def test_guest_requires_own_items_and_host_confirmation(self):
        q=GuestCharacter()
        value=dict(template=2,class_id=1,level=1,exp=0,hp=100,mp=20,tp=0,equips=[[0,'weapon',101],[1,'none',0]])
        q.offer(2,{'character':value},{1,2})
        req=dict(expected_revision=1,slot=1,kind='armor',item=51)
        with self.assertRaises(CommandError):q.request_equip(2,req,{'entries':[]},False)
        bag={'entries':[['armor',51,1]]}
        with self.assertRaises(CommandError):q.request_equip(2,req,bag,True)
        q.request_equip(2,req,bag,False)
        with self.assertRaises(CommandError):q.resolve_equip(1,dict(intent_id=1,accepted=True))
        value=dict(value,equips=[[0,'weapon',101],[1,'armor',51]])
        q.update(1,dict(expected_revision=1,character=value))
        q.resolve_equip(1,dict(intent_id=1,accepted=True))
        self.assertTrue(q.equip_result['accepted'])
        with self.assertRaises(CommandError):q.request_equip(2,req,bag,False)
        q.request_equip(2,dict(expected_revision=2,slot=1,kind='none',item=0),bag,False)
        q.resolve_equip(1,dict(intent_id=2,accepted=False))
        self.assertFalse(q.equip_result['accepted'])
