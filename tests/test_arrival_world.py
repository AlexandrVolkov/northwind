#!/usr/bin/env python3
"""Tests for tools/make_arrival_world_oracle.py and tests/fixtures/arrival-world.json."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import make_arrival_world_oracle as mod  # noqa: E402


class ArrivalWorldTests(unittest.TestCase):
    def test_agrees_with_the_trace_of_g86(self) -> None:
        ways = json.loads(mod.OUT.read_text(encoding="utf-8"))["ways"]
        trace = json.loads((ROOT / "tests" / "fixtures" / "arrival-random.json").read_text(encoding="utf-8"))["transitions"]
        after = {(row["from"], row["map"]): row["after_11087_5"] for row in trace}
        self.assertEqual([(w["player"], w["from"], w["map"], w["clock"]) for w in ways], mod.WAYS)
        for way in ways:
            self.assertEqual(way["loaded"]["indices"], [0, 0, 0] if way["clock"] else [1, 1, 0])  # 9F02: a byte only when [19E8] is 0
            self.assertEqual(way["loaded"]["open"], [0] * 8)
            self.assertTrue(all(step["open"] == way["steps"][0]["open"] for step in way["steps"]))  # the first walk opens everything
            if not way["clock"]:
                self.assertEqual(way["steps"][-1]["indices"][:2], after[(way["from"], way["map"])])
            drawn = [0, 0]
            for step in [way["loaded"], *way["steps"]]:
                for call, count in step["bytes"].items():
                    drawn[call.startswith("9E55")] += count
                self.assertEqual([n & 255 for n in drawn], step["indices"][:2])

    @unittest.skipUnless((mod.DEFAULT_GAME / "NORWIND.EXE").exists(), "the game is not here")
    def test_fixture_is_that_of_the_machine_code(self) -> None:
        text = mod.build(mod.DEFAULT_GAME)
        self.assertEqual(text, mod.OUT.read_text(encoding="utf-8"))
        self.assertNotEqual(text.replace('"9E41 9124":93', '"9E41 9124":92', 1), text)


if __name__ == "__main__":
    unittest.main()
