import unittest
from auditar_confluencia_trayectoria_v1 import aligned
class TestAlignment(unittest.TestCase):
    def test_call(self):self.assertEqual(aligned("call",1,-1),(True,False))
    def test_put(self):self.assertEqual(aligned("put",1,-1),(False,True))
    def test_zero(self):self.assertEqual(aligned("call",0,0),(False,False))
    def test_bad(self):
        with self.assertRaises(ValueError):aligned("invalid",1,1)
if __name__=="__main__":unittest.main()
