import json
import hashlib
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from hostile_world_report import summarize, sampled_gates, observed_leader
from native_run import read_log


def leg(hostile, seconds=10, premature=False):
    rate = 18.2065
    total = math.ceil(rate * seconds)
    tag = dict(map=1, seed=1, profile=0, hostile=hostile, meet=-1, seconds=seconds)
    events = []

    def event(kind, tick, data):
        events.append(dict(kind=kind, **tag, tick=tick, time=tick / rate, data=data))

    event("start", 0, dict(rate=rate, map_level=1, top_ai=True, long_peace=True, peace=1800, slots=[3]))
    event("relation", 1, dict(slot=3, relation=1, since=1 / rate, deadline=1800 + 1 / rate))
    if premature:
        event("attempt", 2, dict(sender=3, other=0, held=False, at_war=False, since=1 / rate))
    event("sample", total, dict(slot=3, kind=1))
    event("end", total, dict(total=total, ticks=total, actions=0, outcome=""))
    return (
        "\n".join("C160 " + json.dumps(e) for e in events)
        + "\nC# remake-hostile-world: PASS (1 checks)\nexit=0\n"
    )


class HostileReportTests(unittest.TestCase):
    def test_map2_army_first_pair_is_early_outcomes_and_censors_missing_war(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((repo / "tests/fixtures/remake-hostile-map2-profile2-firstpair.result.json").read_text())
        self.assertEqual(proof["identity"]["cohort_id"], "03148d817afadcb091fe7639")
        self.assertEqual(proof["counts"], dict(expected_cases=2, valid_closed=2, complete_budget=0,
                         early_outcome=2, findings=0, paired_units=1, active=0, pending=0,
                         native_invalid=0, failed_attempts=0))
        self.assertEqual({(c["map"], c["profile"], c["seed"], c["meet"], c["hostile"]) for c in proof["cases"]},
                         {(2, 2, 1, 120, hostile) for hostile in (False, True)})
        control, hostile = sorted(proof["cases"], key=lambda c: c["hostile"])
        for case in (control, hostile):
            self.assertFalse(case["complete"])
            self.assertTrue(case["outcome"])
            self.assertLess(case["duration"], 5400)
            self.assertEqual(case["route"], [1, 2])
            self.assertRegex(case["raw_log_sha256"], r"^[0-9a-f]{64}$")
        self.assertIsNone(next(c for c in control["countries"] if c["slot"] == 3)["first_war"])
        self.assertEqual(next(c for c in hostile["countries"] if c["slot"] == 3)["first_war"], 3000.192239036599)
        self.assertEqual((control["ticks"], hostile["ticks"]), (78845, 81661))

    def test_map2_natural_contact_has_ten_complete_pairs_after_final_postcheck(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((repo / "tests/fixtures/remake-hostile-map2-profile1-natural-tenpairs.result.json").read_text())
        self.assertEqual(proof["identity"]["cohort_id"], "03148d817afadcb091fe7639")
        self.assertEqual(proof["counts"], dict(expected_cases=20, valid_closed=20, complete_budget=16,
                         early_outcome=4, findings=11, paired_units=10, active=0, pending=0,
                         native_invalid=0, failed_attempts=0))
        self.assertEqual({(c["map"], c["profile"], c["seed"], c["meet"], c["hostile"]) for c in proof["cases"]},
                         {(2, 1, seed, -1, hostile) for seed in range(1, 11) for hostile in (False, True)})
        self.assertEqual(len(proof["cases"]), 20)
        for case in proof["cases"]:
            self.assertEqual(case["seconds"], 5400)
            self.assertEqual(case["route"], [1, 2])
            self.assertTrue(case["complete"] or case["outcome"])
            self.assertRegex(case["raw_log_sha256"], r"^[0-9a-f]{64}$")
        comparison, = proof["comparisons"]
        self.assertEqual(comparison["paired_seed_count"], 10)
        self.assertEqual(comparison["unpaired_valid_count"], 0)
        for policy in comparison["paired_policy"].values():
            self.assertEqual((policy["full_budget_without_outcome"], policy["outcome_count"]), (8, 2))
        reconciliation = proof["completion_reconciliation"]
        self.assertEqual(reconciliation["original_status"]["status"], "needs_review")
        self.assertIn("disk headroom", reconciliation["original_status"]["error"])
        self.assertTrue(reconciliation["require_complete_passed"])
        self.assertEqual(reconciliation["world_reruns"], 0)

    def test_map2_development_controlled_contact_has_ten_complete_pairs(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((repo / "tests/fixtures/remake-hostile-map2-profile1-tenpairs.result.json").read_text())
        self.assertEqual(proof["identity"]["cohort_id"], "03148d817afadcb091fe7639")
        self.assertEqual(proof["counts"], dict(expected_cases=20, valid_closed=20, complete_budget=14,
                         early_outcome=6, findings=4, paired_units=10, active=0, pending=0,
                         native_invalid=0, failed_attempts=0))
        self.assertEqual(len(proof["cases"]), 20)
        self.assertEqual({(c["map"], c["profile"], c["seed"], c["meet"], c["hostile"]) for c in proof["cases"]},
                         {(2, 1, seed, 120, hostile) for seed in range(1, 11) for hostile in (False, True)})
        self.assertEqual(sum(c["complete"] for c in proof["cases"]), 14)
        self.assertEqual(sum(bool(c["outcome"]) for c in proof["cases"]), 6)
        for case in proof["cases"]:
            self.assertEqual(case["seconds"], 5400)
            self.assertEqual(case["route"], [1, 2])
            self.assertTrue(case["complete"] or case["outcome"])
            self.assertRegex(case["raw_log_sha256"], r"^[0-9a-f]{64}$")
        comparison, = proof["comparisons"]
        self.assertEqual(comparison["paired_seed_count"], 10)
        self.assertEqual(comparison["unpaired_valid_count"], 0)
        for policy in comparison["paired_policy"].values():
            self.assertEqual((policy["full_budget_without_outcome"], policy["outcome_count"]), (7, 3))

    def test_main1166_map2_smoke_is_a_separate_version_and_short_budget(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((repo / "tests/fixtures/remake-hostile-main1166-baseline.result.json").read_text())
        provenance, smoke = proof["provenance"], proof["smoke"]
        identity = hashlib.sha256((provenance["engine"] + provenance["binary_sha256"]
                                  + provenance["runtime_data_sha256"]).encode()).hexdigest()[:24]
        self.assertEqual(identity, provenance["cohort"])
        self.assertNotEqual(identity, "25043e923262271367a3f203")
        self.assertEqual(smoke["identity"]["cohort_id"], identity)
        self.assertEqual((smoke["counts"]["valid_closed"], smoke["counts"]["paired_units"]), (2, 1))
        self.assertEqual((smoke["counts"]["native_invalid"], smoke["counts"]["failed_attempts"]), (0, 0))
        self.assertEqual({c["hostile"] for c in smoke["cases"]}, {False, True})
        for case in smoke["cases"]:
            self.assertEqual((case["map"], case["seconds"], case["profile"]), (2, 60, 0))
            self.assertEqual(case["route"], [1, 2])
            self.assertEqual(case["arrival_steps"], 5)
            self.assertTrue(case["complete"])
            self.assertIsNotNone(case["arrival_clock"])

    def test_pinned_map1_matrix_has_all_sixty_policy_pairs(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((repo / "tests/fixtures/remake-hostile-map1-complete.result.json").read_text())
        self.assertEqual(proof["identity"]["cohort_id"], "25043e923262271367a3f203")
        self.assertEqual(proof["counts"], dict(expected_cases=120, valid_closed=120, complete_budget=106,
                         early_outcome=14, findings=37, paired_units=60, active=0, pending=0,
                         native_invalid=0, failed_attempts=0))
        cases = proof["cases"]
        keys = {(c["map"], c["profile"], c["seed"], c["meet"], c["hostile"]) for c in cases}
        self.assertEqual(len(cases), 120)
        self.assertEqual(keys, {(1, profile, seed, meet, hostile) for profile in (0, 1, 2)
                         for seed in range(1, 11) for meet in (-1, 120) for hostile in (False, True)})
        self.assertEqual(sum(c["complete"] for c in cases), 106)
        self.assertEqual(sum(bool(c["outcome"]) for c in cases), 14)
        self.assertEqual(sum(bool(c["findings"]) for c in cases), 37)
        for case in cases:
            self.assertTrue(case["complete"] or case["outcome"])
            self.assertRegex(case["raw_log_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(len(proof["comparisons"]), 6)
        for comparison in proof["comparisons"]:
            self.assertEqual(comparison["paired_seed_count"], 10)
            for policy in comparison["paired_policy"].values():
                self.assertEqual(policy["paired_seed_count"], 10)
                self.assertEqual(policy["full_budget_without_outcome"] + policy["outcome_count"], 10)

    def test_budget_completion_does_not_prove_original_leader_survived(self):
        self.assertIsNone(observed_leader([]))
        text = leg(True)
        prefix, end = text.rsplit('C160 {"kind": "end"', 1)
        base = dict(map=1, seed=1, profile=0, hostile=True, meet=-1, seconds=10)
        observations = []
        for tick, actor, hp in ((2, 99, 50), (3, 99, 0), (4, 100, 40), (5, 100, 39), (6, 99, 1)):
            observations.append('C160 ' + json.dumps(dict(kind="player", **base, tick=tick,
                time=tick / 18.2065, data=dict(id=actor, health=hp))))
        # Insert samples before the final native sample, preserving chronological order.
        marker = 'C160 {"kind": "sample"'
        head, tail = prefix.split(marker)
        trace = head + '\n'.join(observations) + '\n' + marker + tail + 'C160 {"kind": "end"' + end
        row = summarize(trace, require_pairs=False)[0]
        self.assertTrue(row["complete"])
        self.assertEqual(row["outcome"], "")
        observed = row["observed_leader"]
        self.assertEqual(len(observed["identity_changes"]), 2)
        self.assertEqual(len(observed["zero_health_samples"]), 1)
        self.assertEqual(observed["identity_changes"][0]["after"]["data"]["id"], 100)
        self.assertEqual(observed["last"]["data"]["id"], 99)

    def test_sampled_gates_do_not_invent_transitions_or_legacy_observations(self):
        self.assertIsNone(sampled_gates([], 3, 0))
        events = []
        def add(time, home, demand, slot=3):
            events.append(dict(kind="decision-state", time=time, data=dict(
                slot=slot, knows_home=home, demand=demand)))
        add(0, False, None)
        add(10, True, dict(gold=4850, left=117), slot=4)
        add(20, True, dict(gold=4850, left=117))
        add(80, True, dict(gold=4850, left=57))
        add(140, True, dict(gold=4850, left=0))
        add(200, False, None)
        result = sampled_gates(events, 3, 20)
        self.assertEqual(result["count"], 5)
        self.assertEqual(result["after_first_deadline_count"], 4)
        self.assertEqual(result["after_first_deadline_unknown_home"], 1)
        self.assertEqual(result["first_known_home"]["time"], 20)
        self.assertEqual(result["first_demand"]["time"], 20)
        self.assertEqual(result["first_expired_demand"]["time"], 140)
        self.assertEqual(result["last"]["time"], 200)
        self.assertIsNone(sampled_gates(events, 4, None)["first_expired_demand"])
        self.assertEqual(sampled_gates(events, 3, None)["after_first_deadline_count"], 0)
        self.assertIsNone(summarize(leg(True), require_pairs=False)[0]["countries"][0]["sampled_gates"])

    def test_real_ordinary_exploration_establishes_castles_in_both_policies(self):
        folder = Path(__file__).resolve().parent / "fixtures/hostile-world/founding-v2"
        proof = json.loads((folder / "inputs.json").read_text())
        logs = []
        for name, digest in proof["logs"].items():
            log = read_log(folder / name)
            self.assertEqual(hashlib.sha256(log.encode()).hexdigest(), digest)
            logs.append(log)
        rows = summarize("\n".join(logs))
        self.assertEqual(len(rows), 8)
        for row in rows:
            self.assertEqual(row["castle_status"], "ready-observed")
            self.assertIsNotNone(row["first_ready_castle"])
            self.assertEqual(row["findings"], [])
            if row["map"] == 5:
                self.assertAlmostEqual(row["first_ready_castle"], 41.85318430230992)
                self.assertFalse(row["complete"])
                self.assertIn("предводитель погиб", row["outcome"])
            else:
                self.assertAlmostEqual(row["first_ready_castle"], 66.56963172493379)
                self.assertTrue(row["complete"])

    def test_real_arrivals_cover_ten_maps_without_resetting_their_clocks(self):
        folder = Path(__file__).resolve().parent / "fixtures/hostile-world/arrivals1141"
        proof = json.loads((folder / "inputs.json").read_text())
        rows = []
        for name, digest in proof["logs"].items():
            log = read_log(folder / name)
            self.assertEqual(hashlib.sha256(log.encode()).hexdigest(), digest)
            rows.extend(summarize(log, require_pairs=False))
        self.assertEqual(
            {(r["map"], r["profile"]) for r in rows}, {(m, p) for m in range(1, 11) for p in range(3)}
        )
        self.assertEqual(len(rows), 30)
        for row in rows:
            self.assertEqual(row["route"][-1], row["map"])
            if row["map"] not in (1, 7, 9):
                self.assertEqual(row["start_tick"], 3)
                self.assertEqual(row["arrival_steps"], 5)
                self.assertAlmostEqual(row["start_time"], 3 / row["rate"])
            if row["map"] == 10:
                self.assertFalse(row["complete"])
                self.assertIn("предводитель погиб", row["outcome"])
            else:
                self.assertTrue(row["complete"])
        self.assertEqual(
            {(r["map"], r["profile"]) for r in rows if r["findings"]},
            {(m, p) for m in (5, 8) for p in (1, 2)},
        )

    def test_real_natural_contact_leg_did_not_start_the_peace_clock(self):
        folder = Path(__file__).resolve().parent / "fixtures/hostile-world"
        proof = json.loads((folder / "first-natural.inputs.json").read_text())
        name, digest = next(iter(proof["logs"].items()))
        log = read_log(folder / name)
        self.assertEqual(hashlib.sha256(log.encode()).hexdigest(), digest)
        row = summarize(log, require_pairs=False)[0]
        self.assertTrue(row["complete"])
        self.assertEqual(row["ticks"], 98316)
        self.assertEqual(row["outcome"], "")
        self.assertEqual(
            row["findings"],
            [{"kind": "peace-clock-not-started", "slot": slot} for slot in (3, 4)],
        )
        for country in row["countries"]:
            self.assertIsNone(country["first_contact"])
            self.assertIsNone(country["first_war"])

    def test_real_first_pair_keeps_native_war_and_wave_evidence(self):
        folder = Path(__file__).resolve().parent / "fixtures/hostile-world"
        proof = json.loads((folder / "first-controlled.inputs.json").read_text())
        logs = []
        for name, digest in proof["logs"].items():
            log = read_log(folder / name)
            self.assertEqual(hashlib.sha256(log.encode()).hexdigest(), digest)
            logs.append(log)
        rows = summarize("\n".join(logs))
        for row, expected_war in zip(rows, (2877.1592563105996, 1920.9622936869737)):
            ilya = next(c for c in row["countries"] if c["slot"] == 3)
            self.assertEqual(ilya["first_war"], expected_war)
            self.assertGreaterEqual(ilya["first_war"], ilya["first_deadline"])
            self.assertEqual(ilya["first_player_wave_size"], 56)
            self.assertEqual(row["findings"], [])
            self.assertIn("предводитель погиб", row["outcome"])

    def test_complete_pair_and_gameplay_finding_are_separate(self):
        rows = summarize(leg(False, 2000) + leg(True, 2000))
        self.assertTrue(all(r["complete"] for r in rows))
        self.assertEqual(rows[0]["findings"], [])
        self.assertEqual(rows[1]["findings"], [{"kind": "war-not-observed-by-end", "slot": 3}])
        self.assertIsNone(rows[1]["countries"][0]["first_war"])

    def test_arrival_clock_uses_a_full_budget_after_the_recorded_start(self):
        lines = leg(True).splitlines()
        for i, line in enumerate(lines):
            if not line.startswith("C160 "):
                continue
            event = json.loads(line[5:])
            event["tick"] += 5
            event["time"] += 5 / 18.2065
            if event["kind"] == "relation":
                event["data"]["since"] += 5 / 18.2065
                event["data"]["deadline"] += 5 / 18.2065
            lines[i] = "C160 " + json.dumps(event)
        row = summarize("\n".join(lines) + "\n", require_pairs=False)[0]
        self.assertEqual(row["start_tick"], 5)
        self.assertAlmostEqual(row["duration"], math.ceil(10 * 18.2065) / 18.2065)
        self.assertEqual(row["ticks"], math.ceil(10 * 18.2065))

    def test_intermediate_map_requires_a_real_arrival_route(self):
        lines = leg(True).splitlines()
        for i, line in enumerate(lines):
            if not line.startswith("C160 "):
                continue
            event = json.loads(line[5:])
            event["map"] = 2
            if event["kind"] == "start":
                event["data"].update(
                    map_level=2,
                    peace=1680,
                    route=[1, 2],
                    arrival_steps=5,
                    arrival_clock=dict(Time=0, Wind=0, Running=0, Objects=0),
                )
            if event["kind"] == "relation":
                event["data"]["deadline"] -= 120
            lines[i] = "C160 " + json.dumps(event)
        log = "\n".join(lines) + "\n"
        row = summarize(log, require_pairs=False)[0]
        self.assertEqual(row["route"], [1, 2])
        self.assertEqual(row["castle_status"], "none-idle-arrival")
        for bad in (
            log.replace('"route": [1, 2]', '"route": [1, 3]'),
            log.replace('"route": [1, 2]', '"route": null'),
            log.replace('"arrival_steps": 5', '"arrival_steps": 0'),
            log.replace(
                '"arrival_clock": {"Time": 0, "Wind": 0, "Running": 0, "Objects": 0}', '"arrival_clock": null'
            ),
        ):
            with self.subTest(bad=bad[:90]), self.assertRaises(ValueError):
                summarize(bad, require_pairs=False)

    def test_early_allowed_war_is_retained_as_a_finding(self):
        row = summarize(leg(True, premature=True), require_pairs=False)[0]
        self.assertEqual(row["findings"][0]["kind"], "premature-allowed-attempt")

    def test_hunting_party_is_not_reported_as_an_attack_wave(self):
        lines = leg(True).splitlines()
        event = json.loads(lines[1][5:])
        event.update(kind="hunt", tick=2, time=2 / 18.2065)
        event["data"] = dict(
            slot=3,
            goal=1,
            goal_owner=0,
            fresh=2,
            members=[dict(id=5), dict(id=6)],
            targeting_castle=2,
            castle_distance_squared=4,
        )
        lines.insert(2, "C160 " + json.dumps(event))
        country = summarize("\n".join(lines) + "\n", require_pairs=False)[0]["countries"][0]
        self.assertEqual(country["hunt_observations"], 1)
        self.assertEqual(country["wave_observations"], 0)
        self.assertEqual(country["player_wave_observations"], [])
        self.assertIsNone(country["first_player_wave"])
        self.assertEqual(country["first_castle_target"], 2 / 18.2065)

    def test_unknown_neighbour_keeps_the_missing_clock_visible(self):
        for seconds in (10, 5400):
            lines = leg(True, seconds).splitlines()
            event = json.loads(lines[1][5:])
            event["data"].update(relation=0, since=0, deadline=0)
            lines[1] = "C160 " + json.dumps(event)
            row = summarize("\n".join(lines) + "\n", require_pairs=False)[0]
            expected = [{"kind": "peace-clock-not-started", "slot": 3}] if seconds == 5400 else []
            self.assertEqual(row["findings"], expected)
            self.assertIsNone(row["countries"][0]["first_deadline"])

    def test_actual_early_war_is_detected_without_a_filter_callback(self):
        lines = leg(True).splitlines()
        relation = json.loads(lines[1][5:])
        relation.update(tick=2, time=2 / 18.2065)
        relation["data"] = dict(slot=3, relation=2, since=0, deadline=0)
        lines.insert(2, "C160 " + json.dumps(relation))
        row = summarize("\n".join(lines) + "\n", require_pairs=False)[0]
        self.assertEqual(row["findings"][0]["kind"], "war-before-observed-deadline")

    def test_unpaired_duplicate_and_failed_process_are_rejected(self):
        for log in (
            leg(True),
            leg(True) + leg(True),
            leg(False) + leg(True).replace("exit=0", "exit=1"),
            leg(False).replace("exit=0", "exit=1") + leg(True),
        ):
            with self.subTest(log=log[-50:]), self.assertRaises(ValueError):
                summarize(log)

    def test_clock_and_policy_corruption_are_rejected(self):
        bad_logs = [
            leg(True).replace('"top_ai": true', '"top_ai": false'),
            leg(True).replace('"peace": 1800', '"peace": 1'),
            leg(True).replace('"rate": 18.2065', '"rate": 10'),
            leg(True).replace('"ticks": 183', '"ticks": 182'),
        ]
        for log in bad_logs:
            with self.subTest(log=log[-80:]), self.assertRaises(ValueError):
                summarize(log, require_pairs=False)


if __name__ == "__main__":
    unittest.main()
