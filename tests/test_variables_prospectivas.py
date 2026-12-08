import unittest
from motor_causal_prospectivo import Candle, Opportunity
from variables_prospectivas import geometry, FEATURE_NAMES, volatility, VOLATILITY_NAMES


class GeometryTests(unittest.TestCase):
    t = 1800000000

    def candle(self, o=12, c=16, h=20, l=10, asset="A", offset=60):
        return Candle(asset,self.t-offset,o,c,h,l,1)

    def features(self, candle):
        return geometry(Opportunity("A",self.t,(candle,)))

    def test_bullish(self):
        f=self.features(self.candle())
        for k,v in dict(body_fraction=.4,upper_wick_fraction=.4,
                        lower_wick_fraction=.2,close_position=.6,
                        body_direction=1,relative_range=10/12,zero_range=0).items():
            self.assertAlmostEqual(f[k],v)

    def test_bearish(self):
        f=self.features(self.candle(o=16,c=12))
        self.assertEqual(f["body_direction"],-1)
        self.assertAlmostEqual(f["close_position"],.2)
        self.assertAlmostEqual(f["body_fraction"],.4)

    def test_doji(self):
        f=self.features(self.candle(o=15,c=15))
        self.assertEqual(f["body_direction"],0)
        self.assertEqual(f["body_fraction"],0)
        self.assertEqual(f["zero_range"],0)

    def test_zero_range(self):
        f=self.features(self.candle(o=10,c=10,h=10,l=10))
        self.assertEqual(tuple(f.values()),(0,0,0,.5,0,0,1))

    def test_scale_invariance(self):
        a=self.features(self.candle())
        b=self.features(self.candle(o=120,c=160,h=200,l=100))
        for k in FEATURE_NAMES:
            self.assertAlmostEqual(a[k],b[k])

    def test_partition_of_range(self):
        for c in (12,16,20,10):
            f=self.features(self.candle(c=c))
            self.assertAlmostEqual(sum(f[k] for k in FEATURE_NAMES[:3]),1)

    def test_schema(self):
        self.assertEqual(tuple(self.features(self.candle())),FEATURE_NAMES)

    def test_prior_history_does_not_change_geometry(self):
        last=self.candle()
        a=geometry(Opportunity("A",self.t,(self.candle(offset=120),last)))
        b=geometry(Opportunity("A",self.t,(self.candle(o=11,c=19,offset=120),last)))
        self.assertEqual(a,b)

    def test_future_rejected(self):
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            self.features(self.candle(offset=0))

    def test_gap_rejected(self):
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            geometry(Opportunity("A",self.t,(self.candle(offset=180),self.candle())))

    def test_wrong_asset(self):
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            self.features(self.candle(asset="B"))

    def test_duplicate_rejected(self):
        c=self.candle()
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            geometry(Opportunity("A",self.t,(c,c)))

    def test_empty_history(self):
        with self.assertRaisesRegex(ValueError,"INVALID_HISTORY"):
            geometry(Opportunity("A",self.t,()))

    def test_mutable_history_rejected(self):
        with self.assertRaisesRegex(ValueError,"INVALID_HISTORY"):
            geometry(Opportunity("A",self.t,[self.candle()]))

    def test_unaligned_time(self):
        with self.assertRaisesRegex(ValueError,"INVALID_HISTORY"):
            geometry(Opportunity("A",self.t+1,(self.candle(),)))

    def test_wrong_opportunity_type(self):
        with self.assertRaisesRegex(ValueError,"INVALID_OPPORTUNITY"):
            geometry({})


class VolatilityTests(unittest.TestCase):
    t=1800000000

    def opportunity(self, scale=1, expanded=False, flat=False, n=15):
        candles=[]
        for i in range(n):
            span=0 if flat else (4 if expanded and i==n-1 else 2)
            candles.append(Candle("A",self.t-60*(n-i),10*scale,10*scale,
                                  (10+span/2)*scale,(10-span/2)*scale,1))
        return Opportunity("A",self.t,tuple(candles))

    def test_constant_range(self):
        f=volatility(self.opportunity())
        self.assertAlmostEqual(f["atr14_relative"],.2)
        self.assertAlmostEqual(f["range_to_prior14"],1)
        self.assertAlmostEqual(f["atr5_to_atr14"],1)
        self.assertEqual(f["close_return_std14"],0)

    def test_expansion_excludes_current_from_prior(self):
        f=volatility(self.opportunity(expanded=True))
        self.assertAlmostEqual(f["range_to_prior14"],2)
        self.assertAlmostEqual(f["atr5_to_atr14"],2.4/(30/14))

    def test_scale_invariance(self):
        a=volatility(self.opportunity(expanded=True))
        b=volatility(self.opportunity(scale=100,expanded=True))
        for k in VOLATILITY_NAMES:
            self.assertAlmostEqual(a[k],b[k])

    def test_zero_range(self):
        f=volatility(self.opportunity(flat=True))
        self.assertEqual(tuple(f.values()),(0,0,0,0,1,1))

    def test_insufficient_history(self):
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_VOLATILITY_HISTORY"):
            volatility(self.opportunity(n=14))

    def test_true_range_includes_price_jump(self):
        o=self.opportunity(flat=True)
        h=o.history[:-1]+(Candle("A",self.t-60,12,12,12,12,1),)
        f=volatility(Opportunity("A",self.t,h))
        self.assertAlmostEqual(f["atr14_relative"],2/14/12)
        self.assertEqual(f["prior_range_zero"],1)
        self.assertEqual(f["atr14_zero"],0)
        self.assertGreater(f["close_return_std14"],0)

    def test_future_rejected(self):
        o=self.opportunity()
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            volatility(Opportunity("A",self.t-60,o.history))

    def test_schema(self):
        self.assertEqual(tuple(volatility(self.opportunity())),VOLATILITY_NAMES)


class MomentumTests(unittest.TestCase):
    t=1800000000

    def opportunity(self, closes, scale=1):
        return Opportunity("A",self.t,tuple(
            Candle("A",self.t-60*(len(closes)-i),v*scale,v*scale,
                   (v+1)*scale,(v-1)*scale,1)
            for i,v in enumerate(closes)))

    def test_rising(self):
        from variables_prospectivas import momentum
        f=momentum(self.opportunity(list(range(10,21))))
        self.assertAlmostEqual(f["return1"],1/19)
        self.assertAlmostEqual(f["return5"],5/15)
        self.assertAlmostEqual(f["return10"],1)
        self.assertEqual(f["direction_balance5"],1)
        self.assertEqual(f["efficiency10"],1)

    def test_falling(self):
        from variables_prospectivas import momentum
        f=momentum(self.opportunity(list(range(20,9,-1))))
        self.assertEqual(f["direction_balance5"],-1)
        self.assertEqual(f["efficiency10"],-1)
        self.assertAlmostEqual(f["return10"],-.5)

    def test_flat(self):
        from variables_prospectivas import momentum
        self.assertTrue(all(v==0 for v in momentum(self.opportunity([10]*11)).values()))

    def test_oscillating(self):
        from variables_prospectivas import momentum
        f=momentum(self.opportunity([10,12]*5+[10]))
        self.assertEqual(f["efficiency10"],0)
        self.assertEqual(f["return10"],0)

    def test_acceleration(self):
        from variables_prospectivas import momentum
        f=momentum(self.opportunity([10]*6+[11,12,13,14,15]))
        self.assertGreater(f["signed_acceleration5"],0)

    def test_body_change(self):
        from variables_prospectivas import momentum
        o=self.opportunity([10]*11)
        h=o.history[:-5]+tuple(Candle("A",c.opened,9,10,11,9,1) for c in o.history[-5:])
        self.assertAlmostEqual(momentum(Opportunity("A",self.t,h))["body_fraction_change5"],.5)

    def test_scale(self):
        from variables_prospectivas import momentum
        a=momentum(self.opportunity(list(range(10,21))))
        b=momentum(self.opportunity(list(range(10,21)),100))
        for k in a:
            self.assertAlmostEqual(a[k],b[k])

    def test_short_history(self):
        from variables_prospectivas import momentum
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_MOMENTUM_HISTORY"):
            momentum(self.opportunity([10]*10))

    def test_future(self):
        from variables_prospectivas import momentum
        o=self.opportunity([10]*11)
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            momentum(Opportunity("A",self.t-60,o.history))

    def test_schema(self):
        from variables_prospectivas import momentum, MOMENTUM_NAMES
        self.assertEqual(tuple(momentum(self.opportunity([10]*11))),MOMENTUM_NAMES)


class StructureTests(unittest.TestCase):
    t=1800000000

    def opportunity(self, closes, scale=1, flat=False):
        return Opportunity("A",self.t,tuple(
            Candle("A",self.t-60*(len(closes)-i),v*scale,v*scale,
                   (v+(0 if flat else 1))*scale,(v-(0 if flat else 1))*scale,1)
            for i,v in enumerate(closes)))

    def test_rising(self):
        from variables_prospectivas import structure
        f=structure(self.opportunity(list(range(10,31))))
        self.assertEqual(f["higher_high_fraction10"],1)
        self.assertEqual(f["higher_low_fraction10"],1)
        self.assertEqual(f["lower_low_fraction10"],0)
        self.assertEqual(f["lower_high_fraction10"],0)
        self.assertAlmostEqual(f["structure_position20"],1)
        self.assertAlmostEqual(f["structure_width20"],21/30)

    def test_falling(self):
        from variables_prospectivas import structure
        f=structure(self.opportunity(list(range(30,9,-1))))
        self.assertEqual(f["lower_high_fraction10"],1)
        self.assertEqual(f["lower_low_fraction10"],1)
        self.assertEqual(f["higher_high_fraction10"],0)
        self.assertEqual(f["higher_low_fraction10"],0)
        self.assertEqual(f["structure_position20"],0)

    def test_constant_envelope(self):
        from variables_prospectivas import structure
        f=structure(self.opportunity([10]*21))
        self.assertEqual(f["structure_position20"],.5)
        self.assertEqual(f["structure_zero_range20"],0)
        self.assertEqual(f["higher_high_fraction10"],0)
        self.assertEqual(f["lower_low_fraction10"],0)

    def test_zero_range(self):
        from variables_prospectivas import structure
        f=structure(self.opportunity([10]*21,flat=True))
        self.assertEqual(f["structure_zero_range20"],1)
        self.assertEqual(f["structure_width20"],0)
        self.assertEqual(f["structure_position20"],.5)

    def test_prior_envelope_excludes_current(self):
        from variables_prospectivas import structure
        f=structure(self.opportunity([10]*20+[15]))
        self.assertEqual(f["structure_position20"],3)
        self.assertAlmostEqual(f["structure_width20"],2/15)
        self.assertEqual(f["higher_high_fraction10"],.1)

    def test_break_below_prior_envelope(self):
        from variables_prospectivas import structure
        f=structure(self.opportunity([10]*20+[5]))
        self.assertEqual(f["structure_position20"],-2)

    def test_scale_invariance(self):
        from variables_prospectivas import structure
        a=structure(self.opportunity(list(range(10,31))))
        b=structure(self.opportunity(list(range(10,31)),scale=100))
        for k in a:
            self.assertAlmostEqual(a[k],b[k])

    def test_short_history(self):
        from variables_prospectivas import structure
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_STRUCTURE_HISTORY"):
            structure(self.opportunity([10]*20))

    def test_future_rejected(self):
        from variables_prospectivas import structure
        o=self.opportunity([10]*21)
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            structure(Opportunity("A",self.t-60,o.history))

    def test_schema(self):
        from variables_prospectivas import structure, STRUCTURE_NAMES
        self.assertEqual(tuple(structure(self.opportunity([10]*21))),STRUCTURE_NAMES)


class LevelTests(unittest.TestCase):
    t=1800000000

    def opportunity(self, scale=1, n=30, pivots=True, flat=False, close=10):
        h=[]
        for i in range(n):
            v=close if i==n-1 else 10
            hi=v+(0 if flat else 1)
            lo=v-(0 if flat else 1)
            if pivots and i==10:
                lo=8
            if pivots and i==20:
                hi=12
            h.append(Candle("A",self.t-60*(n-i),v*scale,v*scale,hi*scale,lo*scale,1))
        return Opportunity("A",self.t,tuple(h))

    def test_confirmed_pivots(self):
        from variables_prospectivas import levels
        f=levels(self.opportunity())
        self.assertEqual(f["support_available"],1)
        self.assertEqual(f["resistance_available"],1)
        self.assertAlmostEqual(f["support_distance_atr14"],2/(29/14))
        self.assertAlmostEqual(f["resistance_distance_atr14"],2/(29/14))
        self.assertEqual(f["support_age_minutes"],19)
        self.assertEqual(f["resistance_age_minutes"],9)

    def test_missing_pivots(self):
        from variables_prospectivas import levels
        f=levels(self.opportunity(pivots=False))
        self.assertTrue(all(v==0 for v in f.values()))

    def test_flat(self):
        from variables_prospectivas import levels
        f=levels(self.opportunity(pivots=False,flat=True))
        self.assertEqual(f["level_atr_zero"],1)
        self.assertEqual(f["support_available"],0)

    def test_scale_invariance(self):
        from variables_prospectivas import levels
        a=levels(self.opportunity())
        b=levels(self.opportunity(scale=100))
        for k in a:
            self.assertAlmostEqual(a[k],b[k])

    def test_levels_on_correct_side(self):
        from variables_prospectivas import levels
        f=levels(self.opportunity(close=13))
        self.assertEqual(f["resistance_available"],0)
        self.assertEqual(f["support_available"],1)

    def test_unconfirmed_recent_pivot_rejected(self):
        from variables_prospectivas import levels
        o=self.opportunity(pivots=False)
        h=list(o.history)
        c=h[-2]
        h[-2]=Candle("A",c.opened,10,10,11,7,1)
        self.assertEqual(levels(Opportunity("A",self.t,tuple(h)))["support_available"],0)

    def test_current_candle_excluded_from_atr_and_pivots(self):
        from variables_prospectivas import levels
        o=self.opportunity()
        h=o.history[:-1]+(Candle("A",self.t-60,10,10,20,1,1),)
        self.assertEqual(levels(o),levels(Opportunity("A",self.t,h)))

    def test_short_history(self):
        from variables_prospectivas import levels
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_LEVEL_HISTORY"):
            levels(self.opportunity(n=29))

    def test_future_rejected(self):
        from variables_prospectivas import levels
        o=self.opportunity()
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            levels(Opportunity("A",self.t-60,o.history))

    def test_schema(self):
        from variables_prospectivas import levels, LEVEL_NAMES
        self.assertEqual(tuple(levels(self.opportunity())),LEVEL_NAMES)


class ExtractTests(unittest.TestCase):
    def test_schema(self):
        from variables_prospectivas import extract, ALL_FEATURE_NAMES
        f=extract(LevelTests().opportunity())
        self.assertEqual(tuple(f),ALL_FEATURE_NAMES)
        self.assertEqual(len(f),40)

    def test_interactions(self):
        from variables_prospectivas import extract
        o=LevelTests().opportunity()
        h=o.history[:-1]+(Candle("A",o.signal_ts-60,9,10,12,8,1),)
        f=extract(Opportunity("A",o.signal_ts,h))
        # Prior 14 ranges: thirteen of 2 and one of 3; current excluded.
        self.assertAlmostEqual(f["signed_body_expansion"],.25*4/(29/14))
        self.assertAlmostEqual(f["support_proximity_lower_wick"],.25/(1+f["support_distance_atr14"]))
        self.assertAlmostEqual(f["resistance_proximity_upper_wick"],.5/(1+f["resistance_distance_atr14"]))

    def test_missing_levels(self):
        from variables_prospectivas import extract
        f=extract(LevelTests().opportunity(pivots=False))
        self.assertEqual(f["support_proximity_lower_wick"],0)
        self.assertEqual(f["resistance_proximity_upper_wick"],0)

    def test_zero_range(self):
        from variables_prospectivas import extract, INTERACTION_NAMES
        f=extract(LevelTests().opportunity(pivots=False,flat=True))
        self.assertTrue(all(f[k]==0 for k in INTERACTION_NAMES))

    def test_scale_invariance(self):
        from variables_prospectivas import extract
        a=extract(LevelTests().opportunity())
        b=extract(LevelTests().opportunity(scale=100))
        for k in a:
            self.assertAlmostEqual(a[k],b[k])

    def test_future_rejected(self):
        from variables_prospectivas import extract
        o=LevelTests().opportunity()
        with self.assertRaisesRegex(ValueError,"NONCAUSAL"):
            extract(Opportunity(o.asset,o.signal_ts-60,o.history))

    def test_short_history(self):
        from variables_prospectivas import extract
        with self.assertRaisesRegex(ValueError,"INSUFFICIENT_LEVEL_HISTORY"):
            extract(LevelTests().opportunity(n=29))

    def test_repeatability(self):
        from variables_prospectivas import extract
        o=LevelTests().opportunity()
        self.assertEqual(extract(o),extract(o))


if __name__=="__main__":
    unittest.main()
