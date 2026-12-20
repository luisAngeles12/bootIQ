import unittest
from auditar_repetibilidad_contextual import diagnose

def rows(n,wins_per_block,session="a"):
    return [dict(session=session,asset="A",minute=i*60,labels={"100":"DIRECTIONAL_MATCH" if i%20<wins_per_block else "DIRECTIONAL_MISMATCH"}) for i in range(n)]

class Tests(unittest.TestCase):
    def test_three_repeated_blocks_descriptive(self):
        r=diagnose([("a",100,rows(40,12)),("b",100,rows(20,12,"b"))])
        self.assertEqual(r["status"],"DESCRIPTIVE_CRITERIA_MET")
        self.assertEqual(r["complete_blocks"],3)
    def test_small_high_percentage_not_enough(self):
        r=diagnose([("a",100,rows(6,20)),("b",100,rows(6,20,"b"))])
        self.assertEqual(r["status"],"NOT_MET")
        self.assertIn("INSUFFICIENT_BINARY:a",r["reasons"])
        self.assertIn("INSUFFICIENT_COMPLETE_BLOCKS",r["reasons"])
    def test_reset_per_session_no_fake_block(self):
        r=diagnose([("a",50,rows(30,20)),("b",50,rows(30,20,"b"))])
        self.assertEqual(r["complete_blocks"],2)
        self.assertEqual(r["status"],"NOT_MET")
    def test_flats_do_not_count_as_matches(self):
        a=rows(20,11)
        for s in a[11:]:s["labels"]["100"]="FLAT"
        r=diagnose([("a",50,a),("b",50,rows(40,12,"b"))])
        self.assertIn("BLOCK_BELOW_12_MATCHES:a:1",r["reasons"])
        self.assertIn("INSUFFICIENT_BINARY:a",r["reasons"])
    def test_failed_block_never_hidden(self):
        a=rows(40,13)
        a[20:]=rows(20,11)
        for i,s in enumerate(a):s["minute"]=i*60
        r=diagnose([("a",50,a),("b",50,rows(20,12,"b"))])
        self.assertIn("BLOCK_BELOW_12_MATCHES:a:2",r["reasons"])
        self.assertEqual(r["status"],"NOT_MET")
    def test_no_windows_cannot_generate_candidate(self):
        with self.assertRaisesRegex(ValueError,"SIGNALS_WITHOUT_ELIGIBLE_WINDOWS"):
            diagnose([("a",0,rows(1,1))])
