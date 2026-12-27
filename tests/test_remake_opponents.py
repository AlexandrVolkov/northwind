from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from remake_opponents import matrix


class OpponentReportTests(unittest.TestCase):
    def test_complete_matrix(self):
        log = (
            "".join(
                f"C148-wave map={world} owner={owner} careful={careful} level=1 time=940.0 slot=3 target={owner} size=8\n"
                f"C148 map={world} owner={owner} careful={careful} level=1 elapsed=2400.0 actions=10 "
                "first=940.0 wave=8 attacker=3 troops=12 lost=2 stores={} outcome=\n"
                for world, owner in [(1, 0), (7, 1), (9, 2)]
                for careful in (False, True)
            )
            + "C# remake-opponents: PASS (18 checks)\n"
        )
        self.assertEqual(len(matrix(log)), 6)
        other = log.replace("first=940.0 wave=8 attacker=3", "first=-1.0 wave=0 attacker=-1")
        for owner in range(3):
            other = other.replace(f"target={owner}", "target=4")
        self.assertEqual(len(matrix(other)), 6)
        for before, after in (
            ("owner=0", "owner=1"),
            ("level=1", "level=2"),
            ("actions=10", "actions=0"),
            ("2400.0", "500.0"),
            ("wave=8", "wave=0"),
            ("lost=2", "lost=13"),
            ("careful=True", "careful=False"),
            ("PASS", "FAIL"),
            ("target=0", "target=4"),
            ("slot=3", "slot=2"),
            ("target=1", "target=-1"),
            ("size=8", "size=9"),
        ):
            with self.assertRaises(ValueError):
                matrix(log.replace(before, after))
