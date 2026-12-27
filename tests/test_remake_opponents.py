from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from remake_opponents import matrix


class OpponentReportTests(unittest.TestCase):
    def test_complete_matrix(self):
        log = (
            "".join(
                f"C148 map={world} owner={owner} careful={careful} level=1 elapsed=2400.0 actions=10 "
                "first=940.0 wave=8 troops=12 lost=2 stores={} outcome=\n"
                for world, owner in [(1, 0), (7, 1), (9, 2)]
                for careful in (False, True)
            )
            + "C# remake-opponents: PASS (12 checks)\n"
        )
        self.assertEqual(len(matrix(log)), 6)
        self.assertEqual(len(matrix(log.replace("first=940.0 wave=8", "first=-1.0 wave=0"))), 6)
        for before, after in (
            ("owner=0", "owner=1"),
            ("level=1", "level=2"),
            ("actions=10", "actions=0"),
            ("2400.0", "500.0"),
            ("wave=8", "wave=0"),
            ("lost=2", "lost=13"),
            ("careful=True", "careful=False"),
            ("PASS", "FAIL"),
        ):
            with self.assertRaises(ValueError):
                matrix(log.replace(before, after))
