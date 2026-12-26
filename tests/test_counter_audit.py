import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import counter_audit as ca  # noqa: E402


class CounterAuditTests(unittest.TestCase):
    def test_doc_in_sync_and_effects_read_the_object_counter(self) -> None:
        doc = ca.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("**другой**", doc)   # the three places of G115 read ScriptTick since PR 1019
        for name in ("SkirmishRockfall.cs", "SkirmishDeathEffects.cs", "SkirmishGroundItems.cs"):
            self.assertIn("battle.ScriptTick(", (ROOT / "scripts" / name).read_text(encoding="utf-8"))
        if ca.DISASM.is_dir():
            rows, counts = ca.collect()
            self.assertGreater(len(rows), 100)
            self.assertEqual(doc, ca.render_doc(rows, counts))

    def test_sabotage_synthetic_scan_detects_fs10(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "FAKE.WRK.asm"
            p.write_text("  123  6467f60610001f  test byte ptr fs:[0x10], 0x1f\n", encoding="utf-8")
            rows = ca.scan_file(p)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["counter"], "fs:[0x10]")
            self.assertEqual(rows[0]["mask"], "0x1f")


if __name__ == "__main__":
    unittest.main()
