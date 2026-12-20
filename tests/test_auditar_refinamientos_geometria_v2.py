import unittest
from auditar_refinamientos_geometria_v2 import matched

def row(i,label):
    return dict(asset="A",minute=i*60,entry_sequence=i,direction="call",labels={"100":label})

class Tests(unittest.TestCase):
    def test_partition_keeps_matches_and_mismatches(self):
        a=[row(1,"DIRECTIONAL_MATCH"),row(2,"DIRECTIONAL_MISMATCH")]
        k,x=matched(a,[a[1]])
        self.assertEqual(k,[a[1]])
        self.assertEqual(x,[a[0]])
    def test_reject_new_direction_or_sequence(self):
        a=[row(1,"DIRECTIONAL_MATCH")]
        for b in ([dict(a[0],direction="put")],[row(2,"DIRECTIONAL_MATCH")]):
            with self.assertRaisesRegex(ValueError,"NOT_PARENT_SUBSET"): matched(a,b)
    def test_label_change_and_duplicate_rejected(self):
        a=[row(1,"DIRECTIONAL_MATCH")]
        with self.assertRaisesRegex(ValueError,"SUBSET_LABEL_MISMATCH"):
            matched(a,[row(1,"DIRECTIONAL_MISMATCH")])
        with self.assertRaisesRegex(ValueError,"DUPLICATE_ENTRY"):
            matched(a,a+a)
