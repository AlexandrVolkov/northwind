from pathlib import Path
import sys
import unittest
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from hostile_world import audit
from test_hostile_world_report import leg
from native_run import compress_log, read_log


class HostileRunnerTests(unittest.TestCase):
    def test_compressed_native_evidence_is_byte_identical_and_resumable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.log"
            original = leg(True).encode()
            path.write_bytes(original)
            packed = compress_log(path)
            self.assertFalse(path.exists())
            self.assertEqual(read_log(packed).encode(), original)
            self.assertEqual(read_log(path).encode(), original)
            expected = dict(map=1, seed=1, profile=0, hostile=True, meet=-1, seconds=10)
            self.assertEqual(audit(read_log(path), expected)[0], "COMPLETE")

    def test_findings_are_valid_collections_but_not_clean_gameplay(self):
        expected = dict(map=1, seed=1, profile=0, hostile=True, meet=-1, seconds=2000)
        status, row = audit(leg(True, 2000), expected)
        self.assertEqual(status, "FINDING")
        self.assertEqual(row["findings"][0]["kind"], "war-not-observed-by-end")
        self.assertEqual(audit(leg(True, 2000), expected | {"hostile": False}), ("INVALID", None))

    def test_failed_attempts_cannot_resume_as_completed_worlds(self):
        expected = dict(map=1, seed=1, profile=0, hostile=True, meet=-1, seconds=10)
        self.assertEqual(audit(leg(True), expected)[0], "COMPLETE")
        self.assertEqual(audit(leg(True).replace("exit=0", "exit=124"), expected), ("TIMEOUT", None))
        self.assertEqual(audit("ERROR: engine failure\n" + leg(True), expected), ("INVALID", None))


if __name__ == "__main__":
    unittest.main()
