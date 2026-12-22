import unittest
from unittest.mock import patch
from contrastar_falsa_ruptura_m1_v1 import NAME, screen, metrics


def bars(n):
    return [dict(**{"from":60*(i+1)},end=60*(i+2),open=10,close=11,low=9,high=12)
            for i in range(n)]


class Tests(unittest.TestCase):
    @patch("contrastar_falsa_ruptura_m1_v1.diagnosticar_contexto",return_value={"estado":"MIXTO"})
    @patch("contrastar_falsa_ruptura_m1_v1.candidates",return_value={NAME:"call"})
    def test_history_excludes_target(self,candidate,regime):
        data=bars(25)
        rows,c=screen(data,"A","S")
        self.assertEqual(candidate.call_args.args[0],data[:24])
        self.assertEqual(c["MIXTO"],1)
        self.assertEqual(rows[0]["labels"]["100"],"DIRECTIONAL_MATCH")
        data[-1]["close"]=10
        rows,_=screen(data,"A","S")
        self.assertEqual(metrics(rows)["fraction"],0)

    @patch("contrastar_falsa_ruptura_m1_v1.candidates")
    def test_gap(self,candidate):
        data=bars(25);data[-1]["from"]+=60;data[-1]["end"]+=60
        self.assertEqual(screen(data,"A","S")[0],[])
        candidate.assert_not_called()

    def test_duplicate_rejected(self):
        data=bars(24);data.append(data[-1])
        with self.assertRaises(ValueError):screen(data,"A","S")

if __name__=="__main__":
    unittest.main()
