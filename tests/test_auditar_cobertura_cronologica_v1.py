import unittest
from auditar_cobertura_cronologica_v1 import dedup,arbitrate,compare_scope,BUDGETS


def row(asset,seq,minute=60,direction="call",label="DIRECTIONAL_MATCH",regime="MIXTO"):
    return dict(asset=asset,entry_sequence=seq,minute=minute,direction=direction,regime=regime,
                session="s",labels={b:label for b in BUDGETS})


class Tests(unittest.TestCase):
    def test_earliest_not_best(self):
        rows=[row("B",2),row("A",1,label="DIRECTIONAL_MISMATCH")]
        strict,first,recovered=arbitrate(rows)
        self.assertEqual(strict,[])
        self.assertEqual(first,[rows[1]])
        self.assertEqual(recovered,[rows[1]])

    def test_duplicate_family_votes_not_duplicate_candidates(self):
        r=row("A",1);selected,opposed=dedup([r,dict(r,detector="other")])
        self.assertEqual(len(selected),1)
        self.assertEqual(opposed,0)

    def test_opposed_same_window_veto(self):
        r=row("A",1)
        s=row("A",1,direction="put",label="DIRECTIONAL_MISMATCH")
        self.assertEqual(dedup([r,s]),([],1))

    def test_incompatible_shared_label_fails(self):
        with self.assertRaises(ValueError):dedup([row("A",1),row("A",1,label="FLAT")])

    def test_duplicate_sequence_across_assets_fails(self):
        with self.assertRaises(ValueError):arbitrate([row("A",1),row("B",1)])

    def test_regime_not_used_to_pick_later_candidate(self):
        x=compare_scope([row("A",1,regime="RANGO"),row("B",2)],100,mixed=True)
        self.assertEqual(x["earliest_sequence"]["unique"]["candidates"],0)

    def test_unique_minutes_and_chronology(self):
        r=compare_scope([row("A",1,minute=120),row("B",2,minute=60)],100)
        self.assertEqual(r["earliest_sequence"]["unique"]["candidates"],2)
        self.assertEqual(r["earliest_sequence"]["blocks"][0]["first_minute"],60)

if __name__=="__main__":unittest.main()
