import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
FIX = ROOT / "tests/fixtures"
DATA = json.loads((FIX / "transfer-replay.json").read_text())


class TransferReplayTests(unittest.TestCase):
    def test_complete_chains(self):
        cases = json.loads((FIX / "squad-transfer.json").read_text())["transitions"]
        self.assertEqual(len(DATA), 14)
        self.assertEqual(sum(len(r["sent"]) for r in DATA), 161)
        self.assertEqual(sum(len(r["arrivals"]) for r in DATA), 146)
        for r, case in zip(DATA, cases, strict=True):
            self.assertEqual(r["id"], case["id"])
            self.assertEqual(len(r["sent"]), case["attempted_total"])
            self.assertEqual(len(r["arrivals"]), case["arrived_count"])
            for s in r["sent"]:
                self.assertEqual(s["place"], r["place"])
                raw = bytes.fromhex(s["raw"])
                self.assertEqual(len(raw), int.from_bytes(raw[16:20], "little"))
            # Who comes and in which order is that of G144; the cells are not: its maps have made no step before 10802.
            full, keys = r["arrivals"], ("tpl", "hp_19", "exp_16", "extra_31")
            full = full if len(full) <= 8 else full[:4] + full[-2:]
            self.assertEqual([[a.get(k) for k in keys] for a in full], [[a.get(k) for k in keys] for a in case["arrived_sample"]])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_unicorn(self):
        from transfer_replay import generate

        self.assertEqual(generate(Path(os.environ["NORTHWIND_GAME"])), DATA)
