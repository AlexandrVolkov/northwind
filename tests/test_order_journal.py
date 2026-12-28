"""G170 living tests for the Skirmish order journal (tools/order_journal_audit.py).

Tests all four order journal invariants directly against ``scripts/`` and ``remake/``
with ZERO hardcoded op counts, ZERO line numbers, and ZERO file hashes:
  1. Every ``LogOrder`` has a ``case`` in ``Skirmish.Replay``.
  2. Recorded ``Ids`` usage, ``Ints`` count, and ``Ints`` order match replay.
  3. Order methods do not read mutable screen-assigned properties missing from the journal.
  4. Replay branches do not use throwing lookups (``.First``, ``.Single``, ``.Last``, ``Find(...)!``).

Adding a new order with a matching replay executor passes without editing this test.
"""
from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import order_journal_audit as audit  # noqa: E402


def _copy_sources(dst: pathlib.Path) -> pathlib.Path:
    shutil.copytree(REPO / "scripts", dst / "scripts")
    shutil.copytree(REPO / "remake", dst / "remake")
    return dst


def _raw_log_order_ops(scripts_dir: pathlib.Path) -> set[str]:
    ops: set[str] = set()
    for p in sorted(scripts_dir.glob("*.cs")):
        for line in p.read_text(encoding="utf-8").splitlines():
            code = re.sub(r"//.*", "", line)
            if "LogOrder(" not in code or "private void LogOrder(" in code:
                continue
            for m in re.finditer(r"\bLogOrder\(", code):
                first = code[m.end() :].split(",", 1)[0]
                ops.update(re.findall(r'"([^"]+)"', first))
    return ops


class OrderJournalLivingTests(unittest.TestCase):
    def test_all_four_invariants_pass_on_current_repo(self) -> None:
        res = audit.run_audit(REPO)
        self.assertGreater(len(res.writers), 0)
        self.assertEqual(
            set(res.writers),
            _raw_log_order_ops(REPO / "scripts"),
            "Every LogOrder call in scripts/ must be parsed by the method extractor",
        )
        self.assertEqual(res.missing_executors, (), f"Rule 1 failed: {res.missing_executors}")
        self.assertEqual(res.signature_mismatches, (), f"Rule 2 failed: {res.signature_mismatches}")
        self.assertEqual(res.unlogged_screen_props, (), f"Rule 3 failed: {res.unlogged_screen_props}")
        self.assertEqual(res.unsafe_replay_cases, (), f"Rule 4 failed: {res.unsafe_replay_cases}")
        self.assertEqual(audit.main(["--check", "--repo", str(REPO)]), 0)

    def test_new_order_with_matching_executor_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            tribute = root / "scripts" / "SkirmishTribute.cs"
            orig_t = tribute.read_text(encoding="utf-8")
            mutated_t = orig_t.replace(
                "public void TakeTributeWait(int left)",
                'public bool TradeShip(int port, int gold) { LogOrder("TradeShip", null, port, gold); return port > 0 && gold > 0; }\n    public void TakeTributeWait(int left)',
                1,
            )
            self.assertNotEqual(orig_t, mutated_t)
            tribute.write_text(mutated_t, encoding="utf-8")

            replay = root / "scripts" / "SkirmishReplay.cs"
            orig_r = replay.read_text(encoding="utf-8")
            mutated_r = orig_r.replace(
                'case "Tribute": CollectTribute(); break;',
                'case "Tribute": CollectTribute(); break;\n                    case "TradeShip": TradeShip(e.Ints[0], e.Ints[1]); break;',
                1,
            )
            self.assertNotEqual(orig_r, mutated_r)
            replay.write_text(mutated_r, encoding="utf-8")

            res = audit.run_audit(root)
            self.assertIn("TradeShip", res.writers)
            self.assertIn("TradeShip", res.replay_cases)
            self.assertEqual(res.all_errors, ())

    def test_sabotage_rule1_missing_executor_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            tribute = root / "scripts" / "SkirmishTribute.cs"
            tribute.write_text(
                tribute.read_text(encoding="utf-8").replace(
                    "public void TakeTributeWait(int left)",
                    'public void OrphanOrder(int x) { LogOrder("OrphanOrder", null, x); }\n    public void TakeTributeWait(int left)',
                    1,
                ),
                encoding="utf-8",
            )
            res = audit.run_audit(root)
            self.assertIn("OrphanOrder", res.missing_executors)

        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            replay = root / "scripts" / "SkirmishReplay.cs"
            orig = replay.read_text(encoding="utf-8")
            mutated = orig.replace('case "Bribe": Bribe(e.Ints[0], e.Ints[1]); break;', "", 1)
            self.assertNotEqual(orig, mutated)
            replay.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertIn("Bribe", res.missing_executors)

    def test_sabotage_rule2_extra_missing_and_swapped_values_fail(self) -> None:
        # (a) Extra value in LogOrder not read by Replay
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            bribe = root / "scripts" / "SkirmishBribe.cs"
            orig = bribe.read_text(encoding="utf-8")
            mutated = orig.replace('LogOrder("Bribe", null, slot, percent);', 'LogOrder("Bribe", null, slot, percent, 99);', 1)
            self.assertNotEqual(orig, mutated)
            bribe.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertTrue(any("Bribe" in e and "count mismatch" in e for e in res.signature_mismatches), res.signature_mismatches)

        # (b) Swapped parameter order between LogOrder and Replay
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            trade = root / "scripts" / "SkirmishTrade.cs"
            orig = trade.read_text(encoding="utf-8")
            mutated = orig.replace(
                'LogOrder("Trade", null, wood ? 1 : 0, buy ? 1 : 0, loads);',
                'LogOrder("Trade", null, buy ? 1 : 0, wood ? 1 : 0, loads);',
                1,
            )
            self.assertNotEqual(orig, mutated)
            trade.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertTrue(any("Trade" in e and "order mismatch" in e for e in res.signature_mismatches), res.signature_mismatches)

    def test_sabotage_rule3_unlogged_screen_property_fails(self) -> None:
        # (a) J02 regression: BuildBridge drops LineIndex from LogOrder
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            bridge = root / "scripts" / "SkirmishBridge.cs"
            orig = bridge.read_text(encoding="utf-8")
            mutated = orig.replace(
                'LogOrder("BuildBridge", null, from.X, from.Y, to.X, to.Y, LineIndex);',
                'LogOrder("BuildBridge", null, from.X, from.Y, to.X, to.Y);',
                1,
            )
            self.assertNotEqual(orig, mutated)
            bridge.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertTrue(
                any("BuildBridge" in e and "LineIndex" in e for e in res.unlogged_screen_props),
                res.unlogged_screen_props,
            )

        # (b) Brand-new screen-set property read inside an order method without logging
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            tribute = root / "scripts" / "SkirmishTribute.cs"
            tribute.write_text(
                tribute.read_text(encoding="utf-8").replace(
                    "public const int TributeEvery = 10;",
                    "public const int TributeEvery = 10;\n    public int ScreenTaxMode { get; set; }",
                    1,
                ).replace(
                    "if (!CanCollectTribute) return false;",
                    "if (!CanCollectTribute || ScreenTaxMode < 0) return false;",
                    1,
                ),
                encoding="utf-8",
            )
            main_cs = root / "scripts" / "SkirmishMain.cs"
            main_cs.write_text(
                main_cs.read_text(encoding="utf-8").replace(
                    "Battle.LineIndex = index;",
                    "Battle.LineIndex = index; Battle.ScreenTaxMode = 1;",
                    1,
                ),
                encoding="utf-8",
            )
            res = audit.run_audit(root)
            self.assertTrue(
                any("Tribute" in e and "ScreenTaxMode" in e for e in res.unlogged_screen_props),
                res.unlogged_screen_props,
            )

    def test_sabotage_rule4_unsafe_replay_lookup_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            replay = root / "scripts" / "SkirmishReplay.cs"
            orig = replay.read_text(encoding="utf-8")
            mutated = orig.replace(
                'case "Research": For(b => { if (ResearchRows().FirstOrDefault(r => r.Id == e.Ints[0]) is { } row) StartResearch(b, row); }); break;',
                'case "Research": For(b => StartResearch(b, ResearchRows().First(r => r.Id == e.Ints[0]))); break;',
                1,
            )
            self.assertNotEqual(orig, mutated)
            replay.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertTrue(any("Research" in e and ".First(" in e for e in res.unsafe_replay_cases), res.unsafe_replay_cases)

    def test_commit_14e94eb6_detects_j02_and_j03(self) -> None:
        probe = subprocess.run(
            ["git", "cat-file", "-e", "14e94eb6^{commit}"],
            cwd=REPO,
            capture_output=True,
        )
        if probe.returncode != 0:
            self.skipTest("Commit 14e94eb6 not available in local git history")

        with tempfile.TemporaryDirectory() as td:
            arc = subprocess.run(
                ["git", "archive", "14e94eb6", "scripts", "remake"],
                cwd=REPO,
                capture_output=True,
                check=True,
            )
            subprocess.run(["tar", "-x", "-C", td], input=arc.stdout, check=True)
            res = audit.run_audit(pathlib.Path(td))
            self.assertTrue(
                any("BuildBridge" in e and "LineIndex" in e for e in res.unlogged_screen_props),
                f"Expected J02 on 14e94eb6, got: {res.all_errors}",
            )
            self.assertTrue(
                any("Research" in e and ".First(" in e for e in res.unsafe_replay_cases),
                f"Expected J03 on 14e94eb6, got: {res.all_errors}",
            )


if __name__ == "__main__":
    unittest.main()
