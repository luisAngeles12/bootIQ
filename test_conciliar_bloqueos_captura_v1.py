import copy
import hashlib
import json
import unittest
from conciliar_bloqueos_captura_v1 import reconcile
from revisar_bloqueos_captura_v1 import audit
from test_revisar_inventario_pendiente_v1 import fixture,HASH


class ReconciliationTest(unittest.TestCase):
    def setUp(self):
        inv=fixture();inv["sources"][0]["records"]=10
        self.raw=json.dumps(inv).encode()
        self.report=audit(inv)
        self.report["inventory_sha256"]=hashlib.sha256(self.raw).hexdigest()
        self.report["review"][0].update(inspection="SEALED_PREFIX_REVERIFIED",
                manifest_sha256=HASH,verified_records=10,sealed_segment_count=1,
                unsealed_segment_file_count=1,unsealed_segment_bytes=12,unknown_file_count=0)
        self.report["counts"]={"SEALED_PREFIX_REVERIFIED":1}

    def test_match(self):
        r=reconcile(self.raw,self.report)
        self.assertEqual(r["verified_prefix_records_reported"],10)
        self.assertEqual(r["extra_segment_files_reported"],1)
        self.assertFalse(r["global_boundary_certified"])
        self.assertEqual(r["resolved_count"],0)

    def test_wrong_hash(self):
        self.report["inventory_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"INVENTORY_DIGEST_MISMATCH"):
            reconcile(self.raw,self.report)

    def test_changed_manifest(self):
        self.report["review"][0]["manifest_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"PREFIX_MISMATCH"):
            reconcile(self.raw,self.report)

    def test_changed_count(self):
        self.report["review"][0]["verified_records"]=11
        with self.assertRaisesRegex(ValueError,"PREFIX_MISMATCH"):
            reconcile(self.raw,self.report)

    def test_duplicate_row(self):
        self.report["review"].append(copy.deepcopy(self.report["review"][0]))
        with self.assertRaisesRegex(ValueError,"UNKNOWN_OR_DUPLICATE_ROW"):
            reconcile(self.raw,self.report)

    def test_missing_row(self):
        self.report["review"]=[]
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_OR_INCONSISTENT_REPORT"):
            reconcile(self.raw,self.report)

    def test_no_tail_not_complete(self):
        self.report["review"][0].update(unsealed_segment_file_count=0,unsealed_segment_bytes=0)
        r=reconcile(self.raw,self.report)
        self.assertEqual(r["groups"],{"KNOWN_PREFIX_NO_EXTRA_FILES":1})
        self.assertEqual(r["resolved_count"],0)

    def test_authorization_rejected(self):
        self.report["authorizes_trades"]=True
        with self.assertRaisesRegex(ValueError,"BASELINE_MISMATCH"):
            reconcile(self.raw,self.report)

    def test_false_count(self):
        self.report["review"][0]["verified_records"]=True
        with self.assertRaisesRegex(ValueError,"INVALID_COUNT"):
            reconcile(self.raw,self.report)

if __name__=="__main__":unittest.main()
