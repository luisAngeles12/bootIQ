import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from contrastar_archivos_m1 import load_archive,exclude_overlaps,study,metrics,mechanism_study
from auditar_confluencia_contextual import GROUP_BY_NAME,EXCLUDED
from cribar_compresion_m1 import screen
from tests.test_cribar_compresion_m1 import data

def source(name,asset,bars):
    return dict(archive=name,member="a.csv",asset=asset,sha256=name,bars=bars)

class Tests(unittest.TestCase):
    def test_scope_default_unchanged(self):
        with self.assertRaisesRegex(ValueError,"INVALID_ASSET"):
            screen(data(),"OTHER")
        self.assertEqual(screen(data(),"OTHER",research_scope=("OTHER",))["coverage"],
                         screen(data(),"EURUSD-OTC")["coverage"])

    def test_overlap_excluded_from_both_no_cross_asset_exclusion(self):
        a=data();b=a[10:]
        res=exclude_overlaps([source("one","A",a),source("two","A",b),source("three","B",b)])
        self.assertEqual([x["excluded_overlap"] for x in res],[15,15,0])
        self.assertEqual([len(x["bars"]) for x in res],[10,0,15])

    def test_archives_never_stitch_warmup(self):
        a=data()
        res=study([source("one","OTHER",a[:12]),source("two","OTHER",a[12:])])
        self.assertEqual(res["coverage"].get("evaluated",0),0)
        self.assertFalse(res["authorizes_trades"])
        self.assertFalse(res["authorizes_learning"])
        self.assertTrue(res["evaluation_sealed"])
        self.assertEqual(len(res["detectors"]),21)

    def test_same_minute_collision_excludes_all_not_winner(self):
        a=data()
        res=study([source("one","A",a),source("two","B",a)])
        d=res["detectors"]["MOV_COMPRESION_ALINEADA"]
        self.assertEqual(d["outcomes"]["candidates"],2)
        self.assertEqual(d["collision_candidates"],2)
        self.assertEqual(d["unique_minute"]["candidates"],0)

    def test_zip_hash_and_mixed_asset(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.zip"
            def write(rows):
                with zipfile.ZipFile(p,"w") as z:
                    z.writestr("a.csv","activo,from,open,max,min,close\n"+rows)
                return hashlib.sha256(p.read_bytes()).hexdigest()
            sha=write("A,600,100,102,99,101\n")
            with self.assertRaisesRegex(ValueError,"HASH_MISMATCH"):
                load_archive(p,"0"*64)
            self.assertEqual(load_archive(p,sha)[0]["asset"],"A")
            sha=write("A,600,100,102,99,101\nB,660,100,102,99,101\n")
            with self.assertRaisesRegex(ValueError,"MIXED_ASSET"):
                load_archive(p,sha)


    def test_distinct_mechanisms_and_coverage(self):
        f={n:[] for n in (*GROUP_BY_NAME,*EXCLUDED)}
        r=dict(session="s",asset="A",minute=600,regime="MIXTO",direction="call",
               labels={"100":"DIRECTIONAL_MATCH"})
        f["BASE"]=[r]
        f["GEO_RECHAZO_NIVEL"]=[r]
        f["MOV_COMPRESION_RUPTURA"]=[r]
        result=mechanism_study(f,100,{"s":"a"})["cohorts"]
        self.assertEqual(result["UNANIMOUS_UNION"]["unique_minute"]["candidates"],1)
        self.assertEqual(result["MULTIPLE_GROUPS"]["coverage"],.01)
        self.assertEqual(result["RAW_MULTIPLE_ONE_GROUP"]["outcomes"]["candidates"],0)

    def test_streak_breaks_on_failure_and_keeps_flat(self):
        rows=[]
        for i in range(80):
            win=(i%20)<(11 if i//20==1 else 12)
            rows.append(dict(session="s",minute=60*(i+1),
                             labels={"100":"DIRECTIONAL_MATCH" if win else "FLAT"}))
        r=metrics(rows,100)
        self.assertEqual(r["complete_blocks"],4)
        self.assertEqual(r["blocks_at_least_12"],3)
        self.assertEqual(r["longest_passing_streak"],2)
        self.assertEqual(r["unique_minute"]["FLAT"],33)
