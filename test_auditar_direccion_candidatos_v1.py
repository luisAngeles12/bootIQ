import unittest
from fractions import Fraction
from auditar_direccion_candidatos_v1 import distribution,matched_control

class DirectionControlTest(unittest.TestCase):
    def test_two_alternatives(self):
        self.assertEqual(distribution(1,1,0,1),{0:Fraction(1,2),2:Fraction(1,2)})
    def test_flat_neutral_preserved(self):
        self.assertEqual(distribution(1,0,1,1),{0:Fraction(1,2),1:Fraction(1,2)})
    def test_no_direction_variation(self):
        self.assertEqual(distribution(3,2,1,6),{3:Fraction(1)})
    def test_control_not_confirmatory(self):
        rows=[dict(session="a",asset="x",direction="call",call_label="DIRECTIONAL_MATCH"),
              dict(session="a",asset="x",direction="put",call_label="DIRECTIONAL_MISMATCH")]
        r=matched_control(rows)
        self.assertEqual(r["observed_matches"],2)
        self.assertEqual(r["expected_matches_under_conditional_shuffle"],1)
        self.assertFalse(r["inference_validated"])
        self.assertFalse(r["authorizes_trades"])
    def test_invalid_counts(self):
        with self.assertRaisesRegex(ValueError,"INVALID_GROUP_COUNTS"):distribution(1,2,0,4)
if __name__=="__main__":unittest.main()
