import unittest
from auditar_confluencia_contextual import analyze, GROUP_BY_NAME, EXCLUDED

MATCH="DIRECTIONAL_MATCH"
LOSS="DIRECTIONAL_MISMATCH"

def data():
    return {n:[] for n in (*GROUP_BY_NAME,*EXCLUDED)}

def row(minute=600,direction="call",label=MATCH,session="a"):
    return dict(asset="EURUSD-OTC",minute=minute,direction=direction,
                regime="MIXTO",labels={"100":label},session=session,entry_sequence=minute)


class Tests(unittest.TestCase):
    def test_child_refinements_count_one_mechanism(self):
        f=data()
        for n in ("MOV_COMPRESION_RUPTURA","MOV_COMPRESION_ALINEADA","VOL_COMPRESION_EXTREMO"):
            f[n].append(row())
        r=analyze(f)
        self.assertEqual(r["unique_candidate_windows"],1)
        self.assertEqual(r["cohorts"]["MULTIPLE_GROUPS"]["outcomes"]["candidates"],0)
        self.assertEqual(r["cohorts"]["RAW_MULTIPLE_ONE_GROUP"]["outcomes"]["candidates"],1)
        self.assertEqual(len(r["pair_overlap"]),3)

    def test_distinct_groups_count_once(self):
        f=data()
        f["GEO_RECHAZO_NIVEL"]=[row()]
        f["MOV_COMPRESION_RUPTURA"]=[row()]
        r=analyze(f,sessions=["a","b"])
        self.assertEqual(r["cohorts"]["MULTIPLE_GROUPS"]["outcomes"]["DIRECTIONAL_MATCH"],1)
        self.assertEqual(r["cohorts"]["MULTIPLE_GROUPS"]["by_session"]["b"]["candidates"],0)

    def test_opposed_signals_abstain_not_choose_winner(self):
        f=data()
        f["BASE"]=[row()]
        f["MOV_COMPRESION_RUPTURA"]=[row(direction="put",label=LOSS)]
        r=analyze(f)
        self.assertEqual(r["conflict_windows"],1)
        self.assertEqual(r["unique_candidate_windows"],1)
        self.assertEqual(r["cohorts"]["UNANIMOUS_UNION"]["outcomes"]["candidates"],0)
        self.assertEqual(r["pair_overlap"][0]["opposed_direction"],1)

    def test_inconsistent_labels_or_sequence_fail_closed(self):
        f=data();f["BASE"]=[row()];f["GEO_RECHAZO_NIVEL"]=[row(label=LOSS)]
        with self.assertRaisesRegex(ValueError,"INCONSISTENT_SHARED_WINDOW"):analyze(f)
        f["GEO_RECHAZO_NIVEL"]=[dict(row(),entry_sequence=999)]
        with self.assertRaisesRegex(ValueError,"INCONSISTENT_SHARED_WINDOW"):analyze(f)

    def test_comparator_excluded_and_unknown_detector_rejected(self):
        f=data();f["IMP_REFERENCIA"]=[row()]
        self.assertEqual(analyze(f)["unique_candidate_windows"],0)
        f["UNKNOWN"]=[]
        with self.assertRaisesRegex(ValueError,"UNEXPECTED_FAMILY_UNIVERSE"):analyze(f)

    def test_flat_and_session_separation(self):
        f=data();f["BASE"]=[row(label="FLAT"),row(label="FLAT",session="b")]
        f["GEO_RECHAZO_NIVEL"]=[row(direction="put",label="FLAT")]
        r=analyze(f,sessions=["a","b"])
        self.assertEqual(r["unique_candidate_windows"],2)
        self.assertEqual(r["conflict_windows"],1)
        self.assertEqual(r["cohorts"]["UNANIMOUS_UNION"]["outcomes"]["FLAT"],1)

    def test_duplicate_vote_rejected(self):
        f=data();f["BASE"]=[row(),row()]
        with self.assertRaisesRegex(ValueError,"DUPLICATE_WINDOW_VOTE"):analyze(f)
