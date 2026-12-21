import unittest
from auditar_presion_intravela import features, observed_second, report_features, report_by_group, NS

def frame(t,v,seq,*,boundary=True,received=None,normalized=None,asset="EURUSD-OTC"):
    stamp=seq*10 if received is None else received
    return dict(asset=asset,sequence=seq,monotonic_ns=stamp,
                processing_perf={"received_ns":stamp,"normalized_ns":stamp if normalized is None else normalized},
                quality={"event_ns_candidate":(t+int(boundary))*NS,"out_of_order":False,"duplicate_in_cache":False},
                payload={"value":v,"candles":{"1":{"from":t,"to":t+1,"open":v,"max":v,"min":v}}})

def sample():
    t=600
    index={i:[frame(i,100+(i-569)*.01,i)] for i in range(569,600)}
    entry=frame(t,100.32,600,boundary=False)
    return index,entry,t

class Tests(unittest.TestCase):
    def test_signed_movement_and_pressure_symmetric(self):
        index,entry,t=sample()
        a=features(index,entry,t,"call");b=features(index,entry,t,"put")
        for n in ("5","15","30"):
            self.assertEqual(a["windows"][n]["movement"],"ALIGNED")
            self.assertEqual(a["windows"][n]["pressure"],"ALIGNED")
            self.assertEqual(a["windows"][n]["signed_efficiency"],1)
            self.assertEqual(b["windows"][n]["movement"],"OPPOSED")
            self.assertEqual(b["windows"][n]["signed_efficiency"],-1)
        self.assertEqual(a["opening_quote_gap"],"ALIGNED")
        self.assertEqual(b["opening_quote_gap"],"OPPOSED")

    def test_future_or_late_normalization_do_not_enter_prefix(self):
        index,entry,t=sample()
        before=features(index,entry,t,"call")
        index[599].append(frame(599,200,601))
        index[599].append(frame(599,200,598,normalized=6000))
        self.assertEqual(before,features(index,entry,t,"call"))

    def test_missing_second_is_unavailable_not_flat(self):
        index,entry,t=sample();del index[590]
        a=features(index,entry,t,"call")
        self.assertEqual(a["windows"]["5"]["movement"],"ALIGNED")
        self.assertEqual(a["windows"]["15"]["movement"],"UNAVAILABLE")
        self.assertIsNone(a["windows"]["30"]["signed_efficiency"])
        del index[599]
        self.assertEqual(features(index,entry,t,"call")["opening_quote_gap"],"UNAVAILABLE")

    def test_conflicting_boundary_and_flagged_frames(self):
        index,entry,t=sample()
        frames=index[599]+[frame(599,200,598)]
        self.assertIsNone(observed_second(frames,599,entry))
        frames[-1]["quality"]["out_of_order"]=True
        self.assertEqual(observed_second(frames,599,entry),index[599][0]["payload"]["value"])

    def test_other_asset_does_not_enter(self):
        index,entry,t=sample()
        self.assertIsNone(observed_second([frame(599,100,599,asset="AUDUSD-OTC")],599,entry))

    def test_flat_quote_path(self):
        index,entry,t=sample()
        index={i:[frame(i,100,i)] for i in index}
        entry=frame(t,100,600,boundary=False)
        f=features(index,entry,t,"call")
        self.assertEqual(f["opening_quote_gap"],"FLAT")
        self.assertEqual(f["windows"]["30"],dict(movement="FLAT",pressure="FLAT",signed_efficiency=0.))
        report=report_features([dict(labels={"100":"DIRECTIONAL_MISMATCH"},features=f)])
        self.assertEqual(report["30_pressure"]["FLAT"]["DIRECTIONAL_MISMATCH"],1)
        self.assertEqual(report["30_pressure"]["UNAVAILABLE"]["candidates"],0)

    def test_intra_observation_cannot_exceed_final_extremes(self):
        _,entry,_=sample()
        self.assertIsNone(observed_second([frame(599,101,598,boundary=False),frame(599,100,599)],599,entry))

    def test_group_reporting_preserves_overlap_without_extra_union_samples(self):
        index,entry,t=sample()
        rows=[dict(labels={"100":"DIRECTIONAL_MATCH"},groups=["REVERSAL","COMPRESSION"],
                   features=features(index,entry,t,"call"))]
        r=report_by_group(rows)
        self.assertEqual(r["REVERSAL"]["outcomes"]["candidates"],1)
        self.assertEqual(r["COMPRESSION"]["outcomes"]["candidates"],1)
        self.assertEqual(r["PULLBACK"]["outcomes"]["candidates"],0)
