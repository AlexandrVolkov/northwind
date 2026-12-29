import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from hostile_world_matrix import build_report

ENGINE = "4.7.2.stable.mono.test"
BINARY = "a" * 64
DATA = "b" * 64
COHORT = hashlib.sha256((ENGINE + BINARY + DATA).encode()).hexdigest()[:24]


def leg(map_id, seed, profile, hostile, meet=120, seconds=20, war_at=None, outcome=""):
    rate = 18.2065
    total = math.ceil(rate * seconds)
    tag = dict(map=map_id, seed=seed, profile=profile, hostile=hostile, meet=meet, seconds=seconds)
    events = []

    def add(kind, tick, data):
        events.append(dict(kind=kind, **tag, tick=tick, time=tick / rate, data=data))

    add(
        "start",
        0,
        dict(
            rate=rate, map_level=map_id, top_ai=True, long_peace=True, peace=60 * (32 - 2 * map_id), slots=[3]
        ),
    )
    if war_at is not None:
        add("relation", war_at, dict(slot=3, relation=2, since=0, deadline=0))
    tick = total if not outcome else 2
    add("end", tick, dict(total=total, ticks=tick, actions=0, outcome=outcome))
    return (
        "C160-inputs "
        + COHORT
        + "\n"
        + "\n".join("C160 " + json.dumps(e) for e in events)
        + "\nC# remake-hostile-world: PASS (1 checks)\nexit=0\n"
    )


class HostileMatrixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / COHORT
        self.root.mkdir()
        (self.root / "batch-1.json").write_text(
            json.dumps(dict(engine=ENGINE, binary_sha256=BINARY, data_sha256=DATA))
        )

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, seed, hostile, profile=0, seconds=20, meet=120, log=None, alias=False):
        policy = int(hostile)
        name = f"1-{seed}-{profile}-{policy}-{seconds}-meet{meet}.log"
        if log is None:
            log = leg(1, seed, profile, hostile, meet, seconds)
        if alias:
            target = self.root / (name + ".gz")
            target.write_bytes(gzip.compress(log.encode(), mtime=0))
        else:
            (self.root / name).write_text(log)

    def report(self, count=3):
        return build_report(
            self.root, maps=(1,), profiles=(0,), seed=1, count=count, seconds=20, meets=(120,)
        )

    def test_unpaired_sets_and_smoke_running_invalid_are_distinguished(self):
        self.put(1, False, log=leg(1, 1, 0, False, 120, 20, war_at=0))
        self.put(1, True, alias=True)
        self.put(2, False, log=leg(1, 2, 0, False, 120, 20, outcome="country died"))
        self.put(2, True, seconds=60)  # unrelated short smoke run
        (self.root / "1-3-0-0-20-meet120.running").write_text("C160-inputs " + COHORT + "\n")
        self.put(3, True, log=leg(1, 3, 0, True, 120, 20).replace("exit=0", "exit=1"))
        (self.root / "1-4-0-1-20-meet120.failure-123.log").write_text("failed attempt")
        report = self.report()
        c = report["counts"]
        self.assertEqual(
            c,
            dict(
                expected_cases=6,
                valid_closed=3,
                complete_budget=2,
                early_outcome=1,
                findings=0,
                paired_units=1,
                active=1,
                pending=1,
                native_invalid=1,
                failed_attempts=1,
            ),
        )
        group = report["comparisons"][0]
        self.assertEqual(group["paired_seed_count"], 1)
        self.assertEqual(group["available_closed_count"], 3)
        self.assertEqual(group["unpaired_valid_count"], 1)
        hostile = next(x for x in group["first_war"] if x["hostile"])
        self.assertEqual(hostile["n_war_observed"], 0)
        self.assertEqual(hostile["n_no_war_by_end"], 1)
        self.assertIsNone(hostile["min_first_war"])
        self.assertEqual(report["cases"][0]["canonical_path"], "1-1-0-0-20-meet120.log")
        self.assertEqual(report["cases"][0]["countries"][0]["first_war"], 0 / 18.2065)

    def test_manifest_cohort_mismatch_and_header_mismatch_are_invalid(self):
        self.put(1, False, log=leg(1, 1, 0, False).replace(COHORT, "0" * 24))
        self.put(1, True)
        with self.assertRaisesRegex(ValueError, "folder does not match"):
            bad = self.root / "wrong"
            bad.mkdir()
            (bad / "batch-2.json").write_text(
                json.dumps(dict(engine=ENGINE, binary_sha256="c" * 64, data_sha256=DATA))
            )
            build_report(bad, maps=(1,), profiles=(0,), seed=1, count=1, seconds=20, meets=(120,))
        report = build_report(self.root, maps=(1,), profiles=(0,), seed=1, count=1, seconds=20, meets=(120,))
        self.assertEqual(report["counts"]["valid_closed"], 1)
        self.assertEqual(report["counts"]["native_invalid"], 1)

    def test_plain_and_gzip_publication_aliases_are_one_valid_case(self):
        self.put(1, False)
        self.put(1, False, alias=True)
        self.put(1, True)
        report = build_report(self.root, maps=(1,), profiles=(0,), seed=1, count=1, seconds=20, meets=(120,))
        self.assertEqual(report["counts"]["valid_closed"], 2)
        self.assertEqual(report["counts"]["native_invalid"], 0)
        self.assertEqual(report["cases"][0]["canonical_path"], "1-1-0-0-20-meet120.log")

    def test_leading_zero_filename_and_mixed_manifests_are_rejected(self):
        self.put(1, False)
        (self.root / "1-1-0-0-20-meet120.log").rename(self.root / "01-1-0-0-20-meet120.log")
        self.put(1, True)
        report = build_report(self.root, maps=(1,), profiles=(0,), seed=1, count=1, seconds=20, meets=(120,))
        self.assertEqual(report["counts"]["native_invalid"], 1)
        other = dict(engine=ENGINE + ".other", binary_sha256=BINARY, data_sha256=DATA)
        (self.root / "batch-2.json").write_text(json.dumps(other))
        with self.assertRaisesRegex(ValueError, "folder does not match"):
            build_report(self.root, maps=(1,), profiles=(0,), seed=1, count=1, seconds=20, meets=(120,))


if __name__ == "__main__":
    unittest.main()
