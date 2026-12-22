import unittest
from auditar_entrada_pareada_falsa_ruptura_v1 import paired,price_label


def row(a,b,c,first_shift=0,ref_shift=0):
    return dict(open_label=a,first_observation_label=b,reference_100_label=c,
                first_observation_signed_improvement=first_shift,reference_100_signed_improvement=ref_shift)


class Tests(unittest.TestCase):
    def test_direction(self):
        self.assertEqual(price_label(1,2,"call"),"DIRECTIONAL_MATCH")
        self.assertEqual(price_label(1,2,"put"),"DIRECTIONAL_MISMATCH")
        self.assertEqual(price_label(2,2,"put"),"FLAT")
        self.assertEqual(price_label(None,2,"call"),"UNVERIFIED")

    def test_no_change(self):
        r=paired([row("DIRECTIONAL_MATCH","DIRECTIONAL_MATCH","DIRECTIONAL_MATCH")])["reference_100"]
        self.assertEqual((r["open_matches"],r["reference_matches"],r["improved"],r["deteriorated"]),(1,1,0,0))

    def test_paired_transitions_not_net_only(self):
        r=paired([row("DIRECTIONAL_MISMATCH","DIRECTIONAL_MATCH","DIRECTIONAL_MATCH",1,1),
                  row("DIRECTIONAL_MATCH","DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH",0,-1)])["reference_100"]
        self.assertEqual((r["open_matches"],r["reference_matches"],r["improved"],r["deteriorated"]),(1,1,1,1))
        self.assertEqual(r["median_signed_improvement"],0)

    def test_unverified_kept(self):
        r=paired([row("DIRECTIONAL_MATCH","UNVERIFIED","UNVERIFIED",None,None),
                  row("FLAT","DIRECTIONAL_MATCH","DIRECTIONAL_MATCH",1,1)])["reference_100"]
        self.assertEqual(r["candidates"],2)
        self.assertEqual(r["reference_fraction"],.5)
        self.assertEqual(r["measured_shift_count"],1)
        self.assertEqual(r["transitions"]["DIRECTIONAL_MATCH"]["UNVERIFIED"],1)

    def test_empty(self):
        r=paired([])["first_observation"]
        self.assertIsNone(r["open_fraction"])
        self.assertIsNone(r["median_signed_improvement"])

if __name__=="__main__":unittest.main()
