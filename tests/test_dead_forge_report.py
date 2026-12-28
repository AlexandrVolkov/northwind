import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from dead_forge_report import summarize


class DeadForgeReportTests(unittest.TestCase):
    def log(self, broken):
        rows = [
            dict(
                save=save,
                setup_ticks=626,
                id=1048592,
                Removed=True,
                queue="01ffffffff" if broken else "ffffffffff",
                after_death=500,
                retained=broken,
                canceled=broken,
                delta=[80, 0, 150, 0] if broken else [0] * 4,
            )
            for save in (False, True)
        ]
        return (
            "\n".join("C150 dead-forge " + json.dumps(row) for row in rows)
            + "\nC# remake-dead-forge-report: PASS (9 checks)\nexit=0\n"
        )

    def test_violation_is_not_hidden_by_successful_collection(self):
        self.assertTrue(all(row["violation"] for row in summarize(self.log(True))))
        self.assertFalse(any(row["violation"] for row in summarize(self.log(False))))
        for log in (
            self.log(True).replace("exit=0", "exit=1"),
            self.log(True) + "ERROR: bad\n",
            self.log(True).replace('"save": true', '"save": false'),
            self.log(False).replace('"Removed": true', '"Removed": false'),
            self.log(False).replace("ffffffffff", "01ffffffff"),
            self.log(True).replace("9 checks", "0 checks"),
        ):
            with self.assertRaises(ValueError):
                summarize(log)
