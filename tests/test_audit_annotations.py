import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import audit_annotations as aa


def _region(
    rid: str,
    start: int,
    end: int,
    status: str = "ported",
    classification: str = "code",
    module: str = "LE:1",
    evidence: list[str] | None = None,
    implementation: list[str] | None = None,
    limitations: str = "",
) -> dict:
    return {
        "id": rid,
        "module": module,
        "start": start,
        "end": end,
        "name": rid,
        "classification": classification,
        "status": status,
        "evidence": evidence if evidence is not None else ["tests/fixtures/used.json"],
        "implementation": implementation if implementation is not None else ["scripts/Foo.cs"],
        "limitations": limitations,
    }


class AuditAnnotationsTests(unittest.TestCase):
    def test_report_is_up_to_date(self) -> None:
        res = aa.audit_file(aa.ANNOTATIONS_PATH, ROOT, aa.TESTS_DIR)
        rendered = aa.render_markdown(res)
        actual = aa.REPORT_PATH.read_text(encoding="utf-8")
        # Substantive check (exact byte-for-byte check lives in `tools/audit_annotations.py --check`):
        # tool runs cleanly, zero missing paths / broken ported evidence, and all 5 rule sections exist.
        self.assertEqual(res.missing_paths, (), f"Missing paths in annotations.json: {res.missing_paths}")
        self.assertEqual(res.ported_evidence_issues, (), f"Ported evidence issues: {res.ported_evidence_issues}")
        for heading in (
            "## Правило 1:",
            "## Правило 2:",
            "## Правило 3:",
            "## Правило 4:",
            "## Правило 5:",
        ):
            self.assertIn(heading, rendered)
            self.assertIn(heading, actual)

    def test_synthetic_all_five_rules_and_sabotage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / "scripts").mkdir()
            (tmp_root / "tests" / "fixtures").mkdir(parents=True)
            (tmp_root / "docs").mkdir()
            (tmp_root / "scripts" / "Foo.cs").write_text("// ok\n", encoding="utf-8")
            (tmp_root / "docs" / "note.md").write_text("# note\n", encoding="utf-8")
            (tmp_root / "tests" / "fixtures" / "used.json").write_text("{}\n", encoding="utf-8")
            (tmp_root / "tests" / "fixtures" / "orphan.json").write_text("{}\n", encoding="utf-8")
            (tmp_root / "tests" / "SampleChecks.cs").write_text(
                'var f = "res://tests/fixtures/used.json";\n', encoding="utf-8"
            )

            # Clean baseline passes rules 1-4 and has 0 candidates for rule 5
            clean = [_region("ok-1", 0x100, 0x200)]
            res_clean = aa.audit_regions(clean, root=tmp_root, tests_dir=tmp_root / "tests")
            self.assertEqual(res_clean.missing_paths, ())
            self.assertEqual(res_clean.ported_evidence_issues, ())
            self.assertEqual(res_clean.unused_fixtures, ())
            self.assertEqual(res_clean.status_overlaps, ())
            self.assertEqual(res_clean.not_wired_candidates, ())

            # Sabotage across all 5 rules simultaneously
            broken = [
                # Rule 1: missing evidence & implementation paths
                _region(
                    "r1-missing",
                    0x100,
                    0x120,
                    evidence=["tests/fixtures/no-such-file.json"],
                    implementation=["scripts/Missing.cs"],
                ),
                # Rule 2: ported code without implementation and without test/fixture in evidence
                _region(
                    "r2-no-impl",
                    0x200,
                    0x240,
                    evidence=["docs/note.md"],
                    implementation=[],
                ),
                # Rule 3: fixture exists on disk, listed in evidence, but referenced by no test
                _region(
                    "r3-orphan-fixture",
                    0x300,
                    0x350,
                    evidence=["tests/fixtures/orphan.json"],
                ),
                # Rule 4: partial overlaps ported (loses 0x40 = 64 bytes of ported)
                _region("r4-ported", 0x400, 0x500, status="ported"),
                _region("r4-partial", 0x420, 0x460, status="partial"),
                # Rule 5: not wired into the skirmish candidate (0x80 = 128 bytes)
                _region(
                    "r5-not-wired",
                    0x600,
                    0x680,
                    limitations="Verified in Unicorn; not wired into the skirmish yet.",
                ),
            ]
            res = aa.audit_regions(broken, root=tmp_root, tests_dir=tmp_root / "tests")

            # Check Rule 1
            missing_pairs = {(m.ann_id, m.field, m.path) for m in res.missing_paths}
            self.assertIn(("r1-missing", "evidence", "tests/fixtures/no-such-file.json"), missing_pairs)
            self.assertIn(("r1-missing", "implementation", "scripts/Missing.cs"), missing_pairs)

            # Check Rule 2
            self.assertEqual([i.ann_id for i in res.ported_evidence_issues], ["r2-no-impl"])
            self.assertFalse(res.ported_evidence_issues[0].has_implementation)
            self.assertFalse(res.ported_evidence_issues[0].has_test_or_fixture)

            # Check Rule 3
            unused_map = {u.fixture_path: u.annotation_ids for u in res.unused_fixtures}
            self.assertIn("tests/fixtures/orphan.json", unused_map)
            self.assertNotIn("tests/fixtures/used.json", unused_map)

            # Check Rule 4
            self.assertEqual(len(res.status_overlaps), 1)
            ov = res.status_overlaps[0]
            self.assertEqual((ov.module, ov.start, ov.end, ov.ported_lost_to_partial), ("LE:1", 0x420, 0x460, 64))
            self.assertEqual(res.ported_bytes_lost_to_partial_by_module, {"LE:1": 64})

            # Check Rule 5
            self.assertEqual([(c.ann_id, c.byte_count) for c in res.not_wired_candidates], [("r5-not-wired", 128)])

    def test_deduplicates_ported_loss_across_multiple_ported_regions(self) -> None:
        # Two ported regions both cover 0x100..0x120, overlapped by one partial 0x100..0x110 -> loss is 16 B, not 32 B
        regions = [
            _region("p1", 0x100, 0x120, status="ported", evidence=[], implementation=[]),
            _region("p2", 0x100, 0x120, status="ported", evidence=[], implementation=[]),
            _region("part", 0x100, 0x110, status="partial", evidence=[], implementation=[]),
        ]
        res = aa.audit_regions(regions, root=ROOT, tests_dir=ROOT / "tests")
        self.assertEqual(res.ported_bytes_lost_to_partial_by_module, {"LE:1": 16})


if __name__ == "__main__":
    unittest.main()
