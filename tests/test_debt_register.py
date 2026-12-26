import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import debt_register_audit as dra  # noqa: E402


class DebtRegisterTests(unittest.TestCase):
    def test_doc_in_sync(self) -> None:
        self.assertEqual(dra.render_doc(ROOT), dra.DOC_PATH.read_text(encoding="utf-8"))

    def test_synthetic_classification(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "docs").mkdir()
            (r / "scripts").mkdir()
            (r / "docs" / "continuation.md").write_text(
                "ADAPTER: старая пометка снята\n"
                "ADAPTER: окно сообщения сдвинуто\n"
                "DEBT: внутренний кэш\n",
                encoding="utf-8",
            )
            ov, oh, cl = dra.collect_items(r)
            self.assertEqual(len(ov), 1)
            self.assertEqual(len(oh), 1)
            self.assertEqual(len(cl), 1)


if __name__ == "__main__":
    unittest.main()
