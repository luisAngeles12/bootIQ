import unittest
from auditar_estabilidad_contextual import contrasts,historical,valid_row,MIN_BINARY

MATCH="DIRECTIONAL_MATCH"
LOSS="DIRECTIONAL_MISMATCH"

def rows(asset,n,wins,session="a",regime="RANGO",direction="call"):
    return [dict(asset=asset,minute=600+i*60,regime=regime,direction=direction,
                 session=session,labels={"100":MATCH if i<wins else LOSS}) for i in range(n)]


def historical_report():
    s=dict(asset="EURUSD-OTC",minute=600,direction="call",regime="RANGO",label=MATCH)
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,csv_sha256="a"*64,
                asset="EURUSD-OTC",first_minute=600,last_minute=600,
                coverage={"evaluated":1},families={"BASE":{"signals":[s],"counts":{MATCH:1}}})


class Tests(unittest.TestCase):
    def test_standardize_identical_stratum_rates_despite_different_mix(self):
        h=rows("AUDUSD-OTC",80,64)+rows("EURUSD-OTC",20,4)
        c=rows("AUDUSD-OTC",20,16)+rows("EURUSD-OTC",80,16)
        r=contrasts(h,c,("asset",))
        self.assertEqual(r["weight"],40)
        self.assertAlmostEqual(r["historical_standardized"],.5)
        self.assertAlmostEqual(r["causal_standardized"],.5)
        self.assertEqual(r["supported_strata"],2)

    def test_small_or_missing_strata_kept_not_weighted(self):
        h=rows("AUDUSD-OTC",40,30)+rows("EURUSD-OTC",40,40)
        c=rows("AUDUSD-OTC",MIN_BINARY-1,MIN_BINARY-1)
        r=contrasts(h,c,("asset",))
        self.assertEqual(len(r["strata"]),2)
        self.assertIsNone(r["causal_standardized"])
        self.assertEqual(r["historical_binary_excluded"],80)
        self.assertEqual(r["causal_binary_excluded"],MIN_BINARY-1)

    def test_joint_stratum_does_not_split_support_across_directions(self):
        h=rows("AUDUSD-OTC",20,15)+rows("AUDUSD-OTC",20,10,direction="put")
        c=rows("AUDUSD-OTC",19,12)+rows("AUDUSD-OTC",19,15,direction="put")
        self.assertEqual(contrasts(h,c,("asset",))["supported_strata"],1)
        self.assertEqual(contrasts(h,c,("asset","regime","direction"))["supported_strata"],0)

    def test_empty_session_explicit_and_flat_not_binary(self):
        h=rows("AUDUSD-OTC",20,12)
        c=rows("AUDUSD-OTC",20,12)
        c[-1]["labels"]["100"]="FLAT"
        r=contrasts(h,c,("asset",),sessions=["a","b"])
        self.assertEqual(r["supported_strata"],0)
        self.assertEqual(r["strata"][0]["causal_by_session"]["b"]["candidates"],0)
        self.assertEqual(r["strata"][0]["causal"]["FLAT"],1)

    def test_historical_validation_fail_closed(self):
        r=historical_report()
        self.assertEqual(historical([r])[1],{"EURUSD-OTC"})
        with self.assertRaisesRegex(ValueError,"DUPLICATE_HISTORICAL_SOURCE"):
            historical([r,r])
        r["families"]["BASE"]["counts"][MATCH]=2
        with self.assertRaisesRegex(ValueError,"HISTORICAL_TOTAL_MISMATCH"):
            historical([r])
        r["authorizes_learning"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_REPORT"):
            historical([r])

    def test_invalid_context_or_timestamp(self):
        s=historical_report()["families"]["BASE"]["signals"][0]
        for changes in ({"regime":"CAOTICO"},{"direction":"hold"},{"minute":601},{"asset":"OTHER"}):
            with self.assertRaisesRegex(ValueError,"INVALID_SIGNAL"):
                valid_row(dict(s,**changes),"EURUSD-OTC",600,660)
