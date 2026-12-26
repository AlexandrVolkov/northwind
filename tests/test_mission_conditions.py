import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import mission_conditions_audit as mca  # noqa: E402


class MissionConditionsTests(unittest.TestCase):
    def test_all_port_lines_present_and_doc_in_sync(self) -> None:
        self.assertEqual(mca.verify_conditions(ROOT), [])
        self.assertEqual(mca.render_doc(ROOT), mca.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_missing_port_line_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "scripts").mkdir()
            errs = mca.verify_conditions(r)
            self.assertGreater(len(errs), 0)


if __name__ == "__main__":
    unittest.main()
