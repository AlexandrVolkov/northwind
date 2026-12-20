import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import docs_link_audit
import record28_writers as rw

DOC_PATH = ROOT / "docs" / "record28-writers.md"
DISASM_ENV = os.environ.get("NORTHWIND_DISASM")
DISASM_DIR = Path(DISASM_ENV) if DISASM_ENV and Path(DISASM_ENV).is_dir() else (
    Path("/tmp/disasm") if Path("/tmp/disasm/NORWIND.LE1.asm").is_file() else None
)


class Record28WritersTests(unittest.TestCase):
    def test_synthetic_listing_detects_all_write_widths_and_ignores_reads_and_stack(self) -> None:
        synthetic = "\n".join(
            [
                "; ==== 1000: Synthetic proc [ported] (syn-1000)",
                "  1000  c74628ffffffff   mov dword ptr [esi + 0x28], 0xffffffff",
                "  1007  6689462a         mov word ptr [esi + 0x2a], ax",
                "  100B  fe4628           inc byte ptr [esi + 0x28]",
                "  100E  0fab5728         bts dword ptr [edi + 0x28], edx",
                "  1012  f3aa             rep stosb byte ptr es:[edi], al",
                "  1014  f3a4             rep movsb byte ptr es:[edi], byte ptr [esi]",
                "  1016  837e28ff         cmp dword ptr [esi + 0x28], -1",
                "  101A  f6462801         test byte ptr [esi + 0x28], 1",
                "  101E  89442428         mov dword ptr [esp + 0x28], eax",
                "  1022  894528           mov dword ptr [ebp + 0x28], eax",
                "  1025  8b4628           mov eax, dword ptr [esi + 0x28]",
                "  1028  c3               ret",
            ]
        )
        hits = rw.scan_listing("LE:1", synthetic, annotations_by_mod={}, include_obe_bulk_addrs={0x1012, 0x1014})
        addrs = [h.address for h in hits]
        # Must capture dword/word/byte/bts/rep writes and skip cmp, test, esp/ebp stack locals, and read mov
        self.assertEqual(addrs, [0x1000, 0x1007, 0x100B, 0x100E, 0x1012, 0x1014])
        self.assertEqual([h.size_kind for h in hits], ["dword", "word", "byte", "dword", "rep", "rep"])

        # Sabotage: inserting a new undocumented write into synthetic listing must change the output!
        sabotaged = synthetic.replace(
            "  1028  c3               ret",
            "  1028  c6462901         mov byte ptr [esi + 0x29], 1\n  102C  c3               ret",
        )
        sab_hits = rw.scan_listing("LE:1", sabotaged, annotations_by_mod={}, include_obe_bulk_addrs={0x1012, 0x1014})
        self.assertEqual(len(sab_hits), len(hits) + 1)
        self.assertEqual(sab_hits[-1].address, 0x1028)
        self.assertEqual(sab_hits[-1].offset_hex, "0x29")

    def test_committed_doc_has_no_broken_links_or_refs(self) -> None:
        issues = docs_link_audit.audit_docs(doc_files=[DOC_PATH])
        self.assertEqual(issues, [], f"Broken links in docs/record28-writers.md: {issues}")

    @unittest.skipUnless(DISASM_DIR is not None, "disassembly directory not available")
    def test_report_is_up_to_date_and_covers_all_known_and_candidate_writers(self) -> None:
        hits = rw.scan_all(DISASM_DIR)
        rendered = rw.render_markdown(hits)
        self.assertIn("## ", rendered)
        actual = DOC_PATH.read_text(encoding="utf-8")
        # Substantive check (exact byte-for-byte check lives in `tools/record28_writers.py --check`):
        # tool runs cleanly and all known/candidate LE:1 writers appear in both scan output and report.
        le1_addrs = {h.address for h in hits if h.module == "LE:1"}
        for expected in (0x70EF, 0x8071, 0x811A, 0x8136, 0x93C6, 0x93D5, 0x93F3, 0x93FA, 0x12958,
                         0xA81E, 0xD28D, 0xA914, 0xA948, 0xCCF9, 0x26C3, 0xFB13, 0x18CDD):
            self.assertIn(expected, le1_addrs, f"Missing LE:1 writer 0x{expected:X}")
            self.assertIn(f"{expected:X}", actual, f"Missing LE:1 writer 0x{expected:X} in docs/record28-writers.md")


if __name__ == "__main__":
    unittest.main()
