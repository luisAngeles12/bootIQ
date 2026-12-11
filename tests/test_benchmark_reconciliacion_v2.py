import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from benchmark_reconciliacion_v2 import snapshot, require_unchanged

class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"block_0000"
        self.folder.mkdir()
        self.file=self.folder/"segment.gz"
        self.file.write_bytes(b"original")
        self.before=snapshot(self.root)

    def changed(self):
        with self.assertRaisesRegex(ValueError,"SNAPSHOT_CHANGED"):
            require_unchanged(self.before,snapshot(self.root))

    def test_unchanged(self):
        require_unchanged(self.before,snapshot(self.root))

    def test_same_size_same_mtime_mutation(self):
        stat=self.file.stat()
        self.file.write_bytes(b"modified")
        os.utime(self.file,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        self.changed()

    def test_deleted_file(self):
        self.file.unlink()
        self.changed()

    def test_added_file(self):
        (self.folder/"extra").write_bytes(b"x")
        self.changed()

    def test_renamed_file(self):
        self.file.rename(self.folder/"renamed.gz")
        self.changed()

    def test_added_empty_directory(self):
        (self.root/"extra").mkdir()
        self.changed()

    def test_symlink_rejected(self):
        try:
            (self.root/"link").symlink_to(self.file)
        except (OSError,NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            snapshot(self.root)

if __name__=="__main__":
    unittest.main()
