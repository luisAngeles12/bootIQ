import unittest
from demo_integral_desarrollo_v2 import demonstrate

class Tests(unittest.TestCase):
    def test_demonstration(self):
        result = demonstrate()
        self.assertEqual(result["status"],"SYNTHETIC_ONLY")
        self.assertEqual(result["records"],2)
        self.assertEqual(result["verified_blocks"],1)
        self.assertEqual(result["next_index"],1)
        self.assertFalse(result["coverage_certified"])
        self.assertFalse(result["authorizes_collection"])
        self.assertFalse(result["authorizes_trades"])
        self.assertFalse(result["authorizes_learning"])
        self.assertTrue(result["evaluation_sealed"])

    def test_repeat_isolated(self):
        self.assertEqual(demonstrate(),demonstrate())

if __name__ == "__main__":
    unittest.main()
