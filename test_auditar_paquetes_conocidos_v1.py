import json
import unittest
from auditar_paquetes_conocidos_v1 import receipt_metadata,SAFE_FLAGS
from revisar_bloqueos_captura_v1 import digest
from test_revisar_inventario_pendiente_v1 import SESSION,HASH
T=1796800000

class ReceiptTest(unittest.TestCase):
    def setUp(self):
        self.plan=dict(SAFE_FLAGS,prior_manifest_sha256=[],prior_max_timestamp_ns=(T-10)*10**9,
                       slot=dict(start=T-5,end=T+20))
        self.raw=json.dumps(self.plan).encode()
        self.known={HASH:dict(kind="SEALED_INTRAVELA_DEVELOPMENT",source=SESSION,
                             records=10,max_timestamp_ns=T*10**9)}
        self.r=dict(SAFE_FLAGS,plan_sha256=digest(self.raw),manifest_sha256=HASH,
                    session=SESSION,status="QUARANTINED_DATA_ONLY",
                    temporal_status="KNOWN_BOUNDARY_AND_SLOT_CHECK_PASSED",ended_at=T+5)

    def check(self):return receipt_metadata(self.raw,json.dumps(self.r).encode(),self.known,{digest(self.raw)})

    def test_complete_metadata_not_certified(self):
        r=self.check()
        self.assertEqual(r["status"],"RECEIPT_METADATA_MATCH")
        self.assertFalse(r["global_boundary_certified"])

    def test_wrong_plan_reference(self):
        self.r["plan_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"PLAN_REFERENCE_MISMATCH"):self.check()

    def test_unsafe_flag(self):
        self.r["authorizes_trades"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_QUARANTINE_FLAGS"):self.check()

    def test_clock_outside_slot(self):
        self.r["ended_at"]=T+30
        with self.assertRaisesRegex(ValueError,"RECEIPT_CLOCK_MISMATCH"):self.check()

    def test_recovered_remains_incomplete(self):
        self.known[HASH]["kind"]="LOCAL_SEALED_PREFIX"
        self.r.update(status="RECOVERED_DIAGNOSTIC_ONLY",capture_state="INCOMPLETE",
                      temporal_status="NOT_REVALIDATED",original_code_equivalence_verified=False,
                      unsealed_suffix_excluded=True,records=10,recovered_at=T+100)
        r=self.check();self.assertEqual(r["receipt_status"],"RECOVERED_DIAGNOSTIC_ONLY")
        self.assertFalse(r["confirmatory_evidence"])

if __name__=="__main__":unittest.main()
