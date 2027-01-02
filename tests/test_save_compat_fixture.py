"""Integrity of the first real historical C157 save and its native evidence."""

import hashlib
import base64
import json
import struct
import zlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent / "fixtures/save-compatibility"


def save_rules(raw):
    payload = zlib.decompress(raw, -15)
    at, length = 4, 0
    for shift in range(0, 35, 7):
        byte = payload[at]
        at += 1
        length |= (byte & 127) << shift
        if byte < 128:
            return struct.unpack_from("<i", payload)[0], json.loads(payload[at:at + length])
    raise ValueError("Invalid BinaryWriter string length")


class HistoricalSaveFixtureTests(unittest.TestCase):
    def test_historical_map36_six_phase_cohorts(self):
        repo = ROOT.parents[2]
        aggregate = json.loads((ROOT / "c157-four-writers-map36-active24.result.json").read_text())
        self.assertEqual(aggregate["counts"], dict(writers=4, cases=24, strict6000_pass=24, format37_cases=6, format38_cases=18))
        self.assertEqual({(r["writer"], r["map"], r["phase"]) for r in aggregate["rows"]},
                         {(w, m, p) for w in ("1101", "1112", "1119", "1123") for m in (3, 6) for p in ("construction", "forge", "lesson")})
        for cohort in aggregate["cohorts"]:
            self.assertEqual(hashlib.sha256((repo / cohort["path"]).read_bytes()).hexdigest(), cohort["sha256"])
        for version_label in ("1123", "1119", "1112", "1101"):
            repo = ROOT.parents[2]
            proof = json.loads((ROOT / f"c157-{version_label}-map36-six.result.json").read_text())
            self.assertEqual(proof["status"], "complete")
            self.assertEqual(proof["counts"], dict(requested_cases=6, strict_pass=6))
            self.assertEqual({(r["map"], r["phase"]) for r in proof["rows"]},
                             {(m, p) for m in (3, 6) for p in ("construction", "forge", "lesson")})
            self.assertEqual(len(proof["rows"]), 6)
            for row in proof["rows"]:
                raw = (repo / row["input"]).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), row["input_sha256"])
                version, rules = save_rules(raw)
                self.assertEqual(version, 37 if version_label == "1101" else 38)
                self.assertFalse(rules["TestMode"])
                metadata_path = Path(str(repo / row["input"]) + ".json")
                self.assertEqual(hashlib.sha256(metadata_path.read_bytes()).hexdigest(), row["metadata_sha256"])
                metadata = json.loads(metadata_path.read_text())
                self.assertEqual(metadata["source_revision"], proof["writer_lock"]["game_revision"])
                self.assertEqual(row["source_revision"], proof["writer_lock"]["game_revision"])
                self.assertEqual(metadata["route"], [1, 2, 3] if row["map"] == 3 else [1, 2, 3, 6])
                self.assertEqual(metadata["phase"], row["phase"])
                witness = metadata["phase_evidence"]
                self.assertEqual(witness["owner"], 0)
                actor, = [a for a in metadata["state"]["actors"] if a["id"] == witness["actor_id"]]
                if row["phase"] == "construction":
                    self.assertGreater(witness["construction"], 0)
                    self.assertLess(witness["construction"], witness["construction_before"])
                    self.assertEqual(actor["construction"], witness["construction"])
                else:
                    self.assertTrue(metadata["phase_reached"] and metadata["loaded_from_image"])
                    self.assertEqual(metadata["initial_difference"], "")
                    self.assertEqual(hashlib.sha256((repo / row["parent_input"]).read_bytes()).hexdigest(), row["parent_input_sha256"])
                    if row["phase"] == "forge":
                        self.assertTrue(witness["smithy"])
                        self.assertEqual(base64.b64decode(witness["forge_queue"])[0], 1)
                        self.assertGreater(witness["forge_work"], 0)
                        self.assertEqual(actor["forge_work"], witness["forge_work"])
                    else:
                        self.assertGreater(witness["lesson"], 0)
                        self.assertGreater(witness["lesson_work"], 0)
                        self.assertEqual((actor["lesson"], actor["lesson_work"]), (witness["lesson"], witness["lesson_work"]))
                path = repo / row["result"]
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), row["result_sha256"])
                native = json.loads(path.read_text())
                self.assertTrue(all(native[k] for k in ("passed", "loaded_from_image", "no_peeking_after_policy", "roundtrip_loaded_from_image", "campaign_files_equal")))
                self.assertEqual((native["continued_updates"], native["second_policy_extra_orders"]), (6000, 0))
                for field in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                    self.assertEqual(native[field], "")

    def test_map3_forge_is_funded_by_actual_trade_and_preserves_active_queue(self):
        repo = ROOT.parents[2]
        proof = json.loads((ROOT / "c157-1123-map36-first2.result.json").read_text())
        self.assertEqual(proof["counts"], dict(requested_cases=6, strict_pass=2))
        self.assertEqual(proof["status"], "partial")
        for item in proof["sources"]:
            self.assertEqual(hashlib.sha256((repo / item["path"]).read_bytes()).hexdigest(), item["sha256"])
        for path in proof["diagnostics"]:
            self.assertIn(json.loads((repo / path).read_text())["status"], ("scenario_not_reached", "diagnostic_only"))
        diagnostic = json.loads((ROOT / "c157-1123-map3-priority-diagnostic.result.json").read_text())
        parent = repo / diagnostic["diagnostic_save"]
        self.assertEqual(hashlib.sha256(parent.read_bytes()).hexdigest(), diagnostic["diagnostic_save_sha256"])
        parent_meta_path = Path(str(parent) + ".json")
        self.assertEqual(hashlib.sha256(parent_meta_path.read_bytes()).hexdigest(), diagnostic["metadata_sha256"])
        parent_meta = json.loads(parent_meta_path.read_text())
        self.assertFalse(parent_meta["phase_reached"])
        self.assertEqual((parent_meta["saved_tick"], parent_meta["state"]["resources"]), (6053, [394, 279, 91, 6]))
        row, = [r for r in proof["rows"] if r["phase"] == "forge"]
        self.assertEqual((row["map"], row["saved_tick"], row["writer_variant"]), (3, 6101, "trading-v4"))
        self.assertEqual(row["parent_input_sha256"], diagnostic["diagnostic_save_sha256"])
        for field in ("input", "result"):
            self.assertEqual(hashlib.sha256((repo / row[field]).read_bytes()).hexdigest(), row[field + "_sha256"])
        meta_path = Path(str(repo / row["input"]) + ".json")
        self.assertEqual(hashlib.sha256(meta_path.read_bytes()).hexdigest(), row["metadata_sha256"])
        metadata = json.loads(meta_path.read_text())
        self.assertTrue(metadata["phase_reached"] and metadata["loaded_from_image"] and metadata["rules"]["Trades"])
        self.assertFalse(metadata["rules"]["TestMode"])
        self.assertEqual(metadata["initial_difference"], "")
        self.assertEqual(metadata["parent_input_sha256"], diagnostic["diagnostic_save_sha256"])
        self.assertEqual(metadata["state"]["resources"], [394 - 200 - 80, 279, 91 + 100 - 150, 6])
        self.assertIn("TradeForForge:ore:2", metadata["orders"])
        self.assertFalse(any(o.startswith(("Train:", "Learn:")) for o in metadata["orders"]))
        witness = metadata["phase_evidence"]
        self.assertTrue(witness["smithy"])
        self.assertEqual((witness["owner"], witness["construction"]), (0, 0))
        self.assertGreater(witness["forge_work"], 0)
        self.assertEqual(base64.b64decode(witness["forge_queue"])[0], 1)  # FootAttack
        actor, = [a for a in metadata["state"]["actors"] if a["id"] == witness["actor_id"]]
        self.assertEqual((actor["forge_queue"], actor["forge_work"]), (witness["forge_queue"], witness["forge_work"]))
        native = json.loads((repo / row["result"]).read_text())
        self.assertTrue(all(native[k] for k in ("passed", "loaded_from_image", "no_peeking_after_policy", "roundtrip_loaded_from_image", "campaign_files_equal")))
        self.assertEqual((native["continued_updates"], native["second_policy_extra_orders"]), (6000, 0))
        for field in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
            self.assertEqual(native[field], "")

    def test_historical1123_map3_castle_construction_survives_current1168(self):
        repo = ROOT.parents[2]
        proof = json.loads((ROOT / "c157-1123-map36-first1.result.json").read_text())
        self.assertEqual(proof["counts"], dict(requested_cases=6, strict_pass=1))
        self.assertEqual(proof["status"], "partial")
        self.assertEqual(proof["writer_lock"]["game_revision"], "9c3a1b7367195a89a6204f533396ce5e713c6a55")
        self.assertEqual(proof["loader_lock"]["game_revision"], "35f0510a952e32585a6c795d3cbf8c39784b5efa")
        for item in proof["sources"]:
            self.assertEqual(hashlib.sha256((repo / item["path"]).read_bytes()).hexdigest(), item["sha256"])
        row, = proof["rows"]
        self.assertEqual((row["map"], row["phase"], row["saved_tick"]), (3, "construction", 53))
        for field in ("input", "result"):
            self.assertEqual(hashlib.sha256((repo / row[field]).read_bytes()).hexdigest(), row[field + "_sha256"])
        sidecar = Path(str(repo / row["input"]) + ".json")
        self.assertEqual(hashlib.sha256(sidecar.read_bytes()).hexdigest(), row["metadata_sha256"])
        metadata = json.loads(sidecar.read_text())
        self.assertEqual(metadata["route"], [1, 2, 3])
        self.assertEqual(metadata["orders"], ["DepartArrival:1->2", "DepartArrival:2->3", "FoundCastle:50:2,27:True"])
        witness = metadata["phase_evidence"]
        self.assertEqual((witness["file"], witness["template"], witness["owner"]), ("ARMY__02.DAT", 2, 0))
        self.assertGreater(witness["construction"], 0)
        self.assertLess(witness["construction"], witness["construction_before"])
        actor, = [a for a in metadata["state"]["actors"] if a["id"] == witness["actor_id"]]
        self.assertEqual(actor["construction"], witness["construction"])
        native = json.loads((repo / row["result"]).read_text())
        self.assertTrue(all(native[k] for k in ("passed", "loaded_from_image", "no_peeking_after_policy", "roundtrip_loaded_from_image", "campaign_files_equal")))
        self.assertEqual((native["map"], native["saved_tick"], native["continued_updates"], native["second_policy_extra_orders"]), (3, 53, 6000, 0))
        for field in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
            self.assertEqual(native[field], "")

    def test_main1168_migrations_retain_two_pass_spawn_finding_and_conditional_calm(self):
        repo = ROOT.parents[2]
        proof = json.loads((ROOT / "c157-main1168-first-migrations.result.json").read_text())
        self.assertEqual(proof["status"], "partial_with_policy_finding")
        self.assertEqual(proof["counts"], dict(strict_pass=2, policy_findings=1, negative_controls=1))
        self.assertEqual(proof["input_lock"]["game_revision"], "35f0510a952e32585a6c795d3cbf8c39784b5efa")
        self.assertNotEqual(proof["input_lock"]["game_binary_sha256"], "891343a0c02ecd4d115c962a7458e501f1bf10af10d827563165cf143e500605")
        for item in proof["sources"]:
            self.assertEqual(hashlib.sha256((repo / item["path"]).read_bytes()).hexdigest(), item["sha256"])
        rules = {item["path"]: item["rules"] for item in proof["input_rules"]}
        for row in proof["rows"]:
            raw = (repo / row["input"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row["input_sha256"])
            self.assertEqual(hashlib.sha256(Path(str(repo / row["input"]) + ".json").read_bytes()).hexdigest(), row["metadata_sha256"])
            version, actual_rules = save_rules(raw)
            self.assertEqual(version, 38)
            self.assertEqual(actual_rules, rules[row["input"]])
            native_path = repo / row["result"]
            self.assertEqual(hashlib.sha256(native_path.read_bytes()).hexdigest(), row["result_sha256"])
            native = json.loads(native_path.read_text())
            self.assertTrue(native["loaded_from_image"] and native["no_peeking_after_policy"])
            self.assertEqual(native["initial_difference"], "")
            self.assertEqual(native["calm_grades_after_policy"], rules[row["input"]]["Grades"])
            self.assertTrue(native["worker_crafts_after_policy"] and native["steady_march_after_policy"])
            if row["status"] == "strict_pass":
                self.assertTrue(native["passed"] and native["roundtrip_loaded_from_image"] and native["campaign_files_equal"])
                self.assertEqual(native["continued_updates"], 6000)
                self.assertEqual(native["second_policy_extra_orders"], 0)
                for field in ("second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                    self.assertEqual(native[field], "")
                if row["case"] == "f722-legacy-legends":
                    self.assertFalse(native["legend_life_before_policy"])
                    self.assertTrue(native["legend_life_after_policy"])
                    self.assertEqual((native["legend_life_orders_before_policy"], native["legend_life_orders_after_policy"]), (0, 1))
                    self.assertEqual([a["health"] for a in native["legend_life_sites_after_policy"]], [275, 0, 0])
            else:
                self.assertFalse(native["passed"] or native["legend_life_after_policy"])
                self.assertEqual(native["second_policy_extra_orders"], 1)
                self.assertIn("battle._legendLife", native["second_policy_difference"])
                self.assertNotIn("continued_updates", native)
        negative = proof["negative_control"]
        path = repo / negative["result"]
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), negative["result_sha256"])
        result = json.loads(path.read_text())
        self.assertFalse(result["passed"])
        self.assertTrue(result["loaded_from_image"])
        self.assertEqual(result["initial_difference"], "")
        self.assertIn("Unknown TakeLegendLife guard", result["error"])
        self.assertEqual(proof["collector_reconciliation"]["native_world_reruns"], 0)

    def test_c165_real_national_wars_use_required2000_and_retain_6000_defeat(self):
        proof = json.loads((ROOT / "c165-war-two-writers.result.json").read_text())
        repo = ROOT.parents[2]
        self.assertTrue(proof["passed"] and proof["budget_derivation_verified"])
        self.assertEqual(proof["counts"], {"cases": 2, "strict2000_pass": 2, "strict6000_pass": 0, "strict6000_early_outcome": 1, "negative_controls": 1})
        self.assertEqual({r["source_revision"] for r in proof["rows"]}, {"e3cb30aebb0dc61d096dfc6c87bad9afe07153b8", "9575cf8191733ab8b47c6a1af3d1ba48f65c9478"})
        for row in proof["rows"]:
            source = repo / row["input"]
            for path, digest in ((source, row["input_sha256"]), (Path(str(source) + ".json"), row["metadata_sha256"]), (repo / row["result"], row["result_sha256"]), (repo / row["national_inspect"], row["national_inspect_sha256"]), (repo / row["writer_source"], row["writer_source_sha256"])):
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
            metadata = json.loads(Path(str(source) + ".json").read_text())
            self.assertEqual(metadata["phase"], "war")
            self.assertTrue(metadata["phase_evidence"]["at_war"] and metadata["phase_evidence"]["foe_visible"])
            self.assertFalse(metadata["phase_evidence"]["test_mode"])
            self.assertTrue(any(o.startswith("ConfirmedVisibleAttack:") for o in metadata["orders"]))
            self.assertTrue(any(o.startswith("MoveHome:") for o in metadata["orders"]))
            inspect = json.loads((repo / row["national_inspect"]).read_text())
            self.assertTrue(inspect["passed"] and inspect["loaded_from_image"] and inspect["national_at_war_before_policy"] and inspect["initial_state_equal"])
            self.assertEqual(inspect["foe_owner"], 3)
            self.assertNotEqual(inspect["player_war_mask"] & (1 << 3), 0)
            self.assertNotEqual(inspect["foe_war_mask"] & 1, 0)
            result = json.loads((repo / row["result"]).read_text())
            self.assertTrue(result["passed"] and result["loaded_from_image"] and result["no_peeking_after_policy"] and result["roundtrip_loaded_from_image"] and result["campaign_files_equal"])
            self.assertEqual((result["mode"], result["continuation_budget"], result["continued_updates"]), ("C165-strict-2000", 2000, 2000))
            for key in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                self.assertEqual(result[key], "")
        for entry in proof["sources"].values():
            self.assertEqual(hashlib.sha256((repo / entry["path"]).read_bytes()).hexdigest(), entry["sha256"])
        retained = proof["retained_strict6000"]
        self.assertEqual(hashlib.sha256((repo / retained["result"]).read_bytes()).hexdigest(), retained["result_sha256"])
        result = json.loads((repo / retained["result"]).read_text())
        self.assertFalse(result["passed"])
        self.assertIn("5712/6000", result["error"])
        self.assertEqual((retained["updates_before_outcome"], retained["budget"]), (5712, 6000))
        negative = proof["negative_control"]
        self.assertEqual(hashlib.sha256((repo / negative["input"]).read_bytes()).hexdigest(), negative["input_sha256"])
        self.assertEqual(hashlib.sha256(Path(str(repo / negative["input"]) + ".json").read_bytes()).hexdigest(), negative["metadata_sha256"])
        self.assertEqual(hashlib.sha256((repo / negative["result"]).read_bytes()).hexdigest(), negative["result_sha256"])
        self.assertEqual(negative["input_sha256"], proof["rows"][0]["input_sha256"])
        result = json.loads((repo / negative["result"]).read_text())
        self.assertFalse(result["passed"] or result["national_at_war_before_policy"])
        self.assertTrue(result["loaded_from_image"] and result["initial_state_equal"])
        self.assertEqual(result["foe_owner"], 0)

    def test_c165_both_active_construction_images_preserve_work(self):
        proof = json.loads((ROOT / "c165-construction-two.result.json").read_text())
        repo = ROOT.parents[2]
        self.assertTrue(proof["passed"])
        self.assertEqual(proof["counts"], {"cases": 2, "strict_pass": 2})
        self.assertEqual({r["case"] for r in proof["rows"]}, {"1137-construction", "1167-construction"})
        for row in proof["rows"]:
            source, result = repo / row["input"], repo / row["result"]
            for path, expected in ((source, row["input_sha256"]), (Path(str(source) + ".json"), row["metadata_sha256"]), (result, row["result_sha256"])):
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
            metadata, data = json.loads(Path(str(source) + ".json").read_text()), json.loads(result.read_text())
            witness = metadata["phase_evidence"]
            self.assertEqual(metadata["phase"], "construction")
            self.assertGreater(witness["construction_before"], witness["construction"])
            self.assertGreater(witness["construction"], 0)
            actor = next(a for a in metadata["state"]["actors"] if a["id"] == witness["actor_id"])
            self.assertEqual(actor["construction"], witness["construction"])
            self.assertTrue(data["passed"] and data["loaded_from_image"] and data["no_peeking_after_policy"] and data["roundtrip_loaded_from_image"] and data["campaign_files_equal"])
            self.assertEqual((data["continued_updates"], data["initial_difference"], data["second_policy_difference"], data["roundtrip_difference"], data["roundtrip_after_100_difference"]), (6000, "", "", "", ""))

    def test_c165_two_real_mill_queues_and_sidecar_negative_controls(self):
        proof = json.loads((ROOT / "c165-mill-two-writers.result.json").read_text())
        repo = ROOT.parents[2]
        self.assertTrue(proof["passed"])
        self.assertEqual(proof["counts"], {"saves": 2, "strict_pass": 2, "rejected_negative_controls": 2})
        self.assertEqual({r["case"] for r in proof["rows"]}, {"1137-mill-v3", "1167-mill-v3"})
        for row in proof["rows"]:
            source = repo / row["input"]
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), row["input_sha256"])
            self.assertEqual(hashlib.sha256(Path(str(source) + ".json").read_bytes()).hexdigest(), row["metadata_sha256"])
            result = repo / row["result"]
            self.assertEqual(hashlib.sha256(result.read_bytes()).hexdigest(), row["result_sha256"])
            self.assertEqual(hashlib.sha256((repo / row["source"]).read_bytes()).hexdigest(), row["source_sha256"])
            metadata, data = json.loads(Path(str(source) + ".json").read_text()), json.loads(result.read_text())
            self.assertEqual(metadata["phase"], "mill")
            self.assertFalse(metadata["phase_evidence"]["test_mode"])
            self.assertGreaterEqual(len(metadata["phase_evidence"]["workers"]), 2)
            self.assertTrue(any(o.startswith("BuildMill:") for o in metadata["orders"]))
            self.assertTrue(any(o.startswith("GatherTimber:") for o in metadata["orders"]))
            for worker in metadata["phase_evidence"]["workers"]:
                record = bytes.fromhex(worker["record"])
                self.assertEqual((record[3], record[0x31], record[0x14] & 7, record[0x1b]), (0, 3, 4, 0))
            self.assertTrue(data["passed"] and data["mill_phase_preserved"] and data["loaded_from_image"] and data["campaign_files_equal"])
            self.assertEqual(data["continued_updates"], 6000)
            self.assertEqual((data["initial_difference"], data["second_policy_difference"], data["roundtrip_difference"], data["roundtrip_after_100_difference"]), ("", "", "", ""))
        self.assertEqual({r["kind"] for r in proof["negative_controls"]}, {"sidecar-queue-looks", "sidecar-queue-cell"})
        for row in proof["negative_controls"]:
            source, result = repo / row["input"], repo / row["result"]
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), row["input_sha256"])
            self.assertEqual(hashlib.sha256(Path(str(source) + ".json").read_bytes()).hexdigest(), row["metadata_sha256"])
            self.assertEqual(hashlib.sha256(result.read_bytes()).hexdigest(), row["result_sha256"])
            data = json.loads(result.read_text())
            self.assertFalse(data["passed"] or data["mill_phase_preserved"])
            self.assertTrue(data["loaded_from_image"])
            self.assertEqual(data["initial_difference"], "")
            self.assertIn("Mill queue records/counters differ before policy", data["error"])
            self.assertNotIn("continued_updates", data)

    def test_c165_all_historical_images_migrate_eight_flags_without_ticking(self):
        names = {"Hostile", "TopAi", "WideSites", "HordeIncome", "WildBeasts", "MillDetours", "EvenTax", "Crowds"}
        expected = {f"1137-map{m}-{t}" for m in (1, 3, 6) for t in (500, 6000, 20000)}
        repo = ROOT.parents[2]
        for name, count in (("c165-1137-policy9.result.json", 9), ("c165-policy15.result.json", 15)):
            proof = json.loads((ROOT / name).read_text())
            self.assertTrue(proof["passed"])
            self.assertEqual((proof["cases"], len(proof["rows"])), (count, count))
            self.assertEqual(len({r["input"] for r in proof["rows"]}), count)
            if count == 9:
                self.assertEqual({r["case"] for r in proof["rows"]}, expected)
            for row in proof["rows"]:
                source, result = repo / row["input"], repo / row["result"]
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), row["input_sha256"])
                self.assertEqual(hashlib.sha256(result.read_bytes()).hexdigest(), row["result_sha256"])
                data = json.loads(result.read_text())
                self.assertTrue(data["passed"] and data["loaded_from_image"])
                self.assertEqual(data["flags_before"], dict.fromkeys(names, False))
                self.assertEqual(data["flags_after"], dict.fromkeys(names, True))
                self.assertEqual({n: data["orders_after"][n] - data["orders_before"][n] for n in names}, dict.fromkeys(names, 1))
                self.assertEqual(data["updates_before"], data["updates_after"])
                self.assertEqual(data["time_before"], data["time_after"])
                self.assertEqual(data["initial_difference"], "")
                self.assertEqual((data["second_policy_difference"], data["second_policy_extra_orders"]), ("", 0))

        for name, count in (("c165-1137-policy-invariants9.result.json", 9), ("c165-migration30.result.json", 30)):
            invariants = json.loads((ROOT / name).read_text())
            self.assertTrue(invariants["passed"])
            self.assertEqual((invariants["cases"], len(invariants["rows"])), (count, count))
            if count == 9:
                self.assertEqual({r["case"] for r in invariants["rows"]}, expected)
            self.assertEqual(len({r["input"] for r in invariants["rows"]}), count)
            self.assertEqual(hashlib.sha256((repo / invariants["inspector_source"]).read_bytes()).hexdigest(), invariants["inspector_source_sha256"])
            for row in invariants["rows"]:
                source, result = repo / row["input"], repo / row["result"]
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), row["input_sha256"])
                self.assertEqual(hashlib.sha256(result.read_bytes()).hexdigest(), row["result_sha256"])
                data = json.loads(result.read_text())
                self.assertTrue(data["loaded_from_image"] and data["resources_equal"] and data["participant_stores_equal"] and data["relations_equal"])
                self.assertEqual(data["resources_before"], data["resources_after"])
                self.assertEqual((data["tick_before"], data["elapsed_before"]), (data["tick_after"], data["elapsed_after"]))
                self.assertEqual(data["existing_actor_semantic_differences"], [])
                self.assertEqual(data["existing_actor_record_changes"], [])
                self.assertEqual(data["actors_after"] - data["actors_before"], len(data["added_actors"]))
                self.assertEqual(sum(row["added_by_template"].values()), len(data["added_actors"]))


    def test_c165_both_fixed_grids_are_complete_and_strict(self):
        repo = Path(__file__).resolve().parents[1]
        for name, revision in (("c165-1137-fixed9.result.json", "e3cb30aebb0dc61d096dfc6c87bad9afe07153b8"),
                               ("c165-main1167-fixed9.result.json", "9575cf8191733ab8b47c6a1af3d1ba48f65c9478")):
            proof = json.loads((ROOT / name).read_text())
            self.assertEqual(proof["counts"], dict(fixed_cells=9, strict_pass=9, failed=0, terminal_interrupted=0))
            self.assertEqual(proof["writer_revision"], revision)
            self.assertEqual(len(proof["rows"]), 9)
            self.assertEqual({(r["map"], r["saved_tick"]) for r in proof["rows"]},
                             {(m, t) for m in (1, 3, 6) for t in (500, 6000, 20000)})
            for row in proof["rows"]:
                with self.subTest(case=row["case"]):
                    case = repo / row["input"]
                    sidecar = Path(str(case) + ".json")
                    result_path = repo / row["result"]
                    metadata = json.loads(sidecar.read_text())
                    result = json.loads(result_path.read_text())
                    for path, expected in ((case, row["input_sha256"]), (sidecar, row["metadata_sha256"]),
                                           (result_path, row["result_sha256"])):
                        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
                    self.assertEqual((metadata["source_revision"], metadata["map"], metadata["saved_tick"]),
                                     (proof["writer_revision"], row["map"], row["saved_tick"]))
                    for field in ("passed", "loaded_from_image", "no_peeking_after_policy", "roundtrip_loaded_from_image", "campaign_files_equal"):
                        self.assertTrue(result[field], field)
                    self.assertEqual(result["continued_updates"], 6000)
                    self.assertEqual(result["second_policy_extra_orders"], 0)
                    for field in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                        self.assertEqual(result[field], "", field)

    def test_main1167_complete_fixed36_and_seventeen_scenario_cohorts(self):
        repo = ROOT.parents[2]
        fixed = json.loads((ROOT / "c157-main1167-fixed36.result.json").read_text())
        scenarios = json.loads((ROOT / "c157-main1167-scenarios17.result.json").read_text())
        self.assertEqual(fixed["counts"], {"cases": 36, "strict_pass": 36})
        self.assertEqual(scenarios["counts"], {"cases": 17, "strict_pass": 17, "active_phases": 12, "one_hop": 4, "combat": 1})
        revisions = {r["source_revision"] for r in fixed["rows"]}
        self.assertEqual(len(revisions), 4)
        self.assertEqual({(r["source_revision"], r["map"], r["saved_tick"]) for r in fixed["rows"]}, {(rev, m, t) for rev in revisions for m in (1, 3, 6) for t in (500, 6000, 20000)})
        self.assertEqual(len({r["input"] for r in scenarios["rows"]}), 17)
        phases = [r for r in scenarios["rows"] if r["phase"] in ("construction", "forge", "lesson")]
        self.assertEqual({(r["source_revision"], r["phase"]) for r in phases}, {(rev, phase) for rev in revisions for phase in ("construction", "forge", "lesson")})
        self.assertEqual(sum(r["map"] == 2 for r in scenarios["rows"]), 4)
        self.assertEqual(sum(r["phase"] == "combat" for r in scenarios["rows"]), 1)
        for proof in (fixed, scenarios):
            self.assertTrue(proof["passed"])
            self.assertEqual(proof["loader_game_revision"], "9575cf8191733ab8b47c6a1af3d1ba48f65c9478")
            for row in proof["rows"]:
                source, result = repo / row["input"], repo / row["result"]
                for path, digest in ((source, row["input_sha256"]), (Path(str(source) + ".json"), row["metadata_sha256"]), (result, row["result_sha256"])):
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
                metadata, data = json.loads(Path(str(source) + ".json").read_text()), json.loads(result.read_text())
                self.assertEqual((metadata["source_revision"], metadata["map"], metadata.get("saved_tick", metadata["state"]["tick"])), (row["source_revision"], row["map"], row["saved_tick"]))
                self.assertTrue(data["passed"] and data["loaded_from_image"] and data["no_peeking_after_policy"] and data["roundtrip_loaded_from_image"] and data["campaign_files_equal"])
                self.assertEqual((data["continued_updates"], data["second_policy_extra_orders"]), (6000, 0))
                for key in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                    self.assertEqual(data[key], "")

    def test_real_unfinished_lab_repair_survives_full_modern6000(self):
        proof = json.loads((ROOT / "c157-real-multistep-repair.result.json").read_text())
        repo = ROOT.parents[2]
        self.assertTrue(proof["passed"])
        self.assertEqual(proof["counts"], {"real_unfinished_images": 1, "strict6000_pass": 1, "negative_controls": 1})
        for entry in proof["files"].values():
            self.assertEqual(hashlib.sha256((repo / entry["path"]).read_bytes()).hexdigest(), entry["sha256"])
        folder = ROOT / "repair-more"
        metadata = json.loads((folder / "1123-multistep.sav.json").read_text())
        witness = metadata["phase_evidence"]
        self.assertEqual((metadata["saved_tick"], metadata["phase"]), (26355, "repair"))
        self.assertEqual((witness["actor_id"], witness["template"], witness["health_before"], witness["health_after"]), (1048627, 12, 30, 31))
        self.assertLess(witness["health_after"], proof["base_initial_condition"])
        self.assertTrue(witness["repairing"])
        self.assertFalse(witness["test_mode"])
        result = json.loads((folder / "1123-multistep-main1167.result.json").read_text())
        self.assertTrue(result["passed"] and result["loaded_from_image"] and result["repair_phase_preserved"] and result["no_peeking_after_policy"] and result["roundtrip_loaded_from_image"] and result["campaign_files_equal"])
        self.assertEqual(result["continued_updates"], 6000)
        for key in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
            self.assertEqual(result[key], "")
        negative = json.loads((folder / "1123-multistep-negative.result.json").read_text())
        self.assertFalse(negative["passed"] or negative["repair_phase_preserved"])
        self.assertTrue(negative["loaded_from_image"])
        self.assertEqual(negative["initial_difference"], "")
        self.assertEqual((folder / "1123-multistep.sav").read_bytes(), (folder / "1123-multistep-negative.sav").read_bytes())

    def test_authentic_repair_is_preserved_without_counting_terminal_as_full_continuation(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((ROOT / "repair1123-terminal.result.json").read_text())
        self.assertEqual(proof["counts"], dict(authentic_repair_images=1, strict_6000_pass=0,
                         terminal_equivalent=1, negative_controls=2, retreat_strict_pass=0))
        for entry in proof["files"].values():
            self.assertEqual(hashlib.sha256((repo / entry["path"]).read_bytes()).hexdigest(), entry["sha256"])
        folder = ROOT / "repair"
        metadata = json.loads((folder / "1123-map1-repair.sav.json").read_text())
        witness = metadata["phase_evidence"]
        actor = next(a for a in metadata["state"]["actors"] if a["id"] == witness["actor_id"])
        self.assertEqual((metadata["saved_tick"], metadata["phase"]), (37275, "repair"))
        self.assertEqual((witness["owner"], witness["health_before"], witness["health_after"]), (0, 126, 127))
        self.assertEqual((witness["counter_before"], witness["counter_after"], witness["repair_flags"]), (3, 0, 36))
        self.assertTrue(witness["repairing"])
        self.assertFalse(witness["test_mode"])
        self.assertEqual((actor["hp"], bytes.fromhex(actor["record"])[0x16]), (127, 0))
        self.assertTrue(any(order.startswith("Repair:1") for order in metadata["orders"]))
        strict = json.loads((folder / "1123-map1-repair.result.json").read_text())
        terminal = json.loads((folder / "1123-map1-repair-terminal.result.json").read_text())
        negative = json.loads((folder / "1123-map1-repair-negative.result.json").read_text())
        for result in (strict, terminal):
            self.assertFalse(result["passed"])
            self.assertTrue(result["loaded_from_image"] and result["repair_phase_preserved"] and result["no_peeking_after_policy"])
            self.assertEqual(result["initial_difference"], "")
            self.assertEqual(result["repair_phase_witness"], dict(actor_id=1, health=127, repairing=True, repair_flags=36, counter=0, owner=0))
        self.assertIn("4197/6000", strict["error"])
        self.assertEqual(terminal["terminal_updates"], 4197)
        self.assertTrue(terminal["diagnostic_passed"] and terminal["terminal_roundtrip_loaded_from_image"] and terminal["campaign_files_equal"])
        self.assertEqual((terminal["terminal_pair_difference"], terminal["terminal_roundtrip_difference"]), ("", ""))
        self.assertTrue(terminal["terminal_outcome"])
        self.assertTrue(negative["loaded_from_image"])
        self.assertEqual(negative["initial_difference"], "")
        self.assertFalse(negative["passed"] or negative["repair_phase_preserved"])
        broken = json.loads((folder / "1123-map1-repair-negative.sav.json").read_text())
        self.assertEqual(broken["state"], metadata["state"])
        self.assertEqual(broken["phase_evidence"]["repair_flags"], witness["repair_flags"] ^ 1)
        retreat = json.loads((folder / "1123-map1-repair-retreat.result.json").read_text())
        self.assertFalse(retreat["passed"])
        self.assertIn("4965/6000", retreat["error"])
        unknown = json.loads((folder / "unknown-legend-policy.result.json").read_text())
        self.assertTrue(unknown["loaded_from_image"] and unknown["repair_phase_preserved"])
        self.assertEqual(unknown["initial_difference"], "")
        self.assertFalse(unknown["passed"])
        self.assertIn("Unknown TickLegends call", unknown["error"])

    def test_full_policy_fixed36_has_complete_grid_and_real_no_peeking(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((ROOT / "full-policy-fixed36.result.json").read_text())
        self.assertEqual(proof["counts"], dict(fixed_cells=36, strict_pass=36, terminal_interrupted=0, failed=0))
        self.assertEqual(proof["game_source_commit"], "f7221bdb33a8046e907df0a59bd6c4b18c08a35f")
        provenance = proof["provenance"]
        self.assertEqual(hashlib.sha256((repo / provenance["path"]).read_bytes()).hexdigest(), provenance["sha256"])
        keys = set()
        for row in proof["rows"]:
            with self.subTest(case=row["case"]):
                case, result_path = repo / row["input"], repo / row["result"]
                metadata = json.loads(Path(str(case) + ".json").read_text())
                result = json.loads(result_path.read_text())
                self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), row["input_sha256"])
                self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), row["result_sha256"])
                self.assertEqual((row["native_exit"], row["native_errors"], row["status"]), (0, [], "PASS"))
                self.assertEqual((result["source_revision"], result["map"], result["saved_tick"]),
                                 (row["source_revision"], row["map"], row["saved_tick"]))
                self.assertEqual((metadata["source_revision"], metadata["map"], metadata.get("saved_tick", metadata["state"]["tick"])),
                                 (row["source_revision"], row["map"], row["saved_tick"]))
                self.assertEqual(result["loader_revision"], "source:" + proof["game_source_fingerprint"])
                for field in ("passed", "loaded_from_image", "no_peeking_after_policy", "roundtrip_loaded_from_image", "campaign_files_equal"):
                    self.assertTrue(result[field], field)
                self.assertEqual(result["overlay_policy_calls"].count("SetNoPeeking"), 1)
                self.assertTrue({"TakeBigPools", "TakeLongRoutes"} <= set(result["overlay_policy_calls"]))
                self.assertEqual("TryTakeLegends" in result["overlay_policy_calls"], row["map"] == 1)
                self.assertEqual(result["continued_updates"], 6000)
                self.assertEqual(result["second_policy_extra_orders"], 0)
                for field in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                    self.assertEqual(result[field], "", field)
                keys.add((row["source_revision"], row["map"], row["saved_tick"]))
        sources = {key[0] for key in keys}
        self.assertEqual(len(sources), 4)
        self.assertEqual(len(proof["rows"]), 36)
        self.assertEqual(keys, {(source, map_id, tick) for source in sources for map_id in (1, 3, 6) for tick in (500, 6000, 20000)})

    def test_authentic_combat_image_preserves_health_and_both_targets(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((ROOT / "combat1123-current.result.json").read_text())
        case = repo / proof["input"]
        metadata = json.loads(Path(str(case) + ".json").read_text())
        result_path = repo / proof["result"]
        result = json.loads(result_path.read_text())
        evidence = metadata["phase_evidence"]
        actors = {a["id"]: a for a in metadata["state"]["actors"]}
        victim, attacker = actors[evidence["actor_id"]], actors[evidence["attacker_id"]]
        self.assertEqual((metadata["map"], metadata["saved_tick"], metadata["phase"]), (1, 286, "combat"))
        self.assertFalse(evidence["test_mode"])
        self.assertTrue(victim["alive"] and attacker["alive"] and not victim["removed"] and not attacker["removed"])
        self.assertEqual((evidence["health_before"], evidence["health_after"], victim["hp"]), (50, 48, 48))
        record_target = lambda a: int.from_bytes(bytes.fromhex(a["record"])[0x1c:0x20], "little")
        self.assertEqual(record_target(victim), evidence["victim_target"])
        self.assertEqual(record_target(attacker), evidence["attacker_target"])
        self.assertEqual((evidence["victim_target"], evidence["attacker_target"]), (attacker["id"], victim["id"]))
        self.assertTrue(any(order.startswith("CombatMove:") and order.endswith(":2,28") for order in metadata["orders"]))
        self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), proof["input_sha256"])
        self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), proof["result_sha256"])
        self.assertTrue(result["passed"] and result["loaded_from_image"] and result["combat_phase_preserved"])
        self.assertTrue(result["no_peeking_after_policy"] and result["roundtrip_loaded_from_image"] and result["campaign_files_equal"])
        self.assertEqual(result["combat_phase_witness"]["health"], 48)
        self.assertEqual(result["combat_phase_witness"]["victim_target"], attacker["id"])
        self.assertEqual(result["combat_phase_witness"]["attacker_target"], victim["id"])
        self.assertEqual(result["continued_updates"], 6000)
        self.assertEqual(result["second_policy_extra_orders"], 0)
        for key in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
            self.assertEqual(result[key], "")

    def test_corrected_policy_covers_three_active_phases_in_four_historical_builds(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((ROOT / "phase-map1-four-builds.result.json").read_text())
        self.assertEqual(proof["counts"], dict(cases=12, strict_pass=12, historical_builds=4, active_phases=3))
        self.assertTrue(proof["outside_fixed36"])
        keys = set()
        for row in proof["rows"]:
            case = repo / row["input"]
            metadata = json.loads(Path(str(case) + ".json").read_text())
            result_path = repo / row["result"]
            result = json.loads(result_path.read_text())
            self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), row["input_sha256"])
            self.assertEqual(hashlib.sha256(Path(str(case) + ".json").read_bytes()).hexdigest(), row["metadata_sha256"])
            self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), row["result_sha256"])
            self.assertTrue(result["passed"] and result["loaded_from_image"] and result["roundtrip_loaded_from_image"])
            self.assertTrue(result["no_peeking_after_policy"])
            self.assertEqual(result["overlay_policy_calls"].count("SetNoPeeking"), 1)
            self.assertTrue({"TakeBigPools", "TakeLongRoutes"} <= set(result["overlay_policy_calls"]))
            self.assertEqual(result["loader_revision"], proof["game_revision"])
            self.assertEqual(result["saved_tick"], metadata["saved_tick"])
            self.assertLess(metadata["saved_tick"], metadata["requested_ticks"])
            self.assertEqual(result["continued_updates"], 6000)
            self.assertEqual(result["second_policy_extra_orders"], 0)
            self.assertTrue(result["campaign_files_equal"])
            for key in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                self.assertEqual(result[key], "")
            keys.add((row["source_revision"], row["phase"]))
        sources = {key[0] for key in keys}
        self.assertEqual(len(sources), 4)
        self.assertEqual(keys, {(source, phase) for source in sources for phase in ("construction", "forge", "lesson")})

    def test_unknown_nested_policy_is_rejected_by_the_native_driver(self):
        repo = Path(__file__).resolve().parents[1]
        control = json.loads((ROOT / "policy-parser-native.result.json").read_text())
        result_path = repo / control["result"]
        native = json.loads(result_path.read_text())
        self.assertTrue(control["passed"] and control["source_restored"] and control["world_image_accepted"])
        self.assertEqual(control["actual_native_exit"], 1)
        self.assertFalse(native["passed"])
        self.assertEqual(native["initial_difference"], "")
        self.assertIn("Unparsed nested overlay policy call", native["error"])
        self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), control["result_sha256"])

    def test_old_cohorts_preserve_results_with_an_explicit_policy_scope_correction(self):
        repo = Path(__file__).resolve().parents[1]
        correction = json.loads((ROOT / "policy-scope-erratum.result.json").read_text())
        self.assertEqual(correction["distinct_native_results"], 43)
        self.assertTrue(correction["existing_input_and_native_result_files_unchanged"])
        for row in correction["affected_summaries"]:
            summary_path = repo / row["proof"]
            summary = json.loads(summary_path.read_text())
            self.assertFalse(summary["policy_scope_correction"]["full_live_overlay_policy"])
            self.assertEqual(hashlib.sha256(summary_path.read_bytes()).hexdigest(), row["annotated_sha256"])

    def test_one_transition_saves_are_distinct_from_fixed_grid(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((ROOT / "journey-current-four.result.json").read_text())
        self.assertEqual(proof["counts"], dict(cases=4, strict_pass=4))
        self.assertEqual(len({x["source_revision"] for x in proof["rows"]}), 4)
        for row in proof["rows"]:
            with self.subTest(source=row["source_revision"]):
                case = repo / row["input"]
                metadata = json.loads(Path(str(case) + ".json").read_text())
                result_path = repo / row["result"]
                result = json.loads(result_path.read_text())
                self.assertEqual(metadata["route"], [1, 2])
                self.assertTrue(metadata["single_transition"])
                self.assertEqual((metadata["map"], metadata["saved_tick"]), (2, 500))
                self.assertEqual(sum(x.startswith("DepartArrival:") for x in metadata["orders"]), 1)
                self.assertTrue(any(x.startswith("Move:") for x in metadata["orders"]))
                self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
                self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), row["result_sha256"])
                self.assertTrue(result["outside_fixed36"])
                if "discarded_startup_attempt" in result:
                    self.assertFalse(result["discarded_startup_attempt"]["accepted"])
                self.assertTrue(result["passed"] and result["loaded_from_image"] and result["roundtrip_loaded_from_image"])
                self.assertEqual(result["loader_binary_sha256"], proof["loader_binary_sha256"])
                self.assertEqual(result["continued_updates"], 6000)
                self.assertEqual(result["second_policy_extra_orders"], 0)
                self.assertTrue(result["campaign_files_equal"])
                self.assertFalse(result["legends_after_policy"])
                for key in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                    self.assertEqual(result[key], "")

        c165 = json.loads((ROOT / "c165-journey-six.result.json").read_text())
        self.assertEqual({(r["source_revision"], r["saved_tick"]) for r in c165["rows"]}, {(rev, tick) for rev in ("e3cb30aebb0dc61d096dfc6c87bad9afe07153b8", "9575cf8191733ab8b47c6a1af3d1ba48f65c9478") for tick in (500, 6000, 20000)})
        self.assertEqual(c165["counts"], {"cases": 6, "strict_pass": 6})
        self.assertEqual({r["source_revision"] for r in c165["rows"]}, {"e3cb30aebb0dc61d096dfc6c87bad9afe07153b8", "9575cf8191733ab8b47c6a1af3d1ba48f65c9478"})
        for row in c165["rows"]:
            case, result_path = repo / row["input"], repo / row["result"]
            for path, expected in ((case, row["input_sha256"]), (Path(str(case) + ".json"), row["metadata_sha256"]), (result_path, row["result_sha256"])):
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
            metadata, result = json.loads(Path(str(case) + ".json").read_text()), json.loads(result_path.read_text())
            self.assertEqual(metadata["route"], [1, 2])
            self.assertTrue(metadata["single_transition"])
            self.assertEqual(metadata["map"], 2)
            self.assertIn(metadata["saved_tick"], (500, 6000, 20000))
            self.assertEqual(sum(o.startswith("DepartArrival:") for o in metadata["orders"]), 1)
            self.assertTrue(result["passed"] and result["loaded_from_image"] and result["roundtrip_loaded_from_image"] and result["campaign_files_equal"])
            self.assertEqual((result["continued_updates"], result["roundtrip_after_100_difference"], result["second_policy_extra_orders"]), (6000, "", 0))

    def test_current_loader_preserves_three_active_phase_images(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((ROOT / "phase-current-refresh.result.json").read_text())
        self.assertEqual(len(proof["rows"]), 3)
        kinds = set()
        for row in proof["rows"]:
            source = repo / row["input"]
            metadata = json.loads(Path(str(source) + ".json").read_text())
            result_path = repo / row["archived_result"]
            result = json.loads(result_path.read_text())
            kinds.add(metadata["phase"])
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), row["input_sha256"])
            self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), row["archived_result_sha256"])
            self.assertTrue(result["passed"] and result["loaded_from_image"] and result["roundtrip_loaded_from_image"])
            self.assertEqual(result["saved_tick"], metadata["saved_tick"])
            self.assertLess(metadata["saved_tick"], metadata["requested_ticks"])
            self.assertEqual(result["continued_updates"], 6000)
            self.assertEqual(result["second_policy_extra_orders"], 0)
            self.assertTrue(result["campaign_files_equal"])
            for key in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                self.assertEqual(result[key], "")
        self.assertEqual(kinds, {"construction", "forge", "lesson"})

    def test_uniform_current_loader_covers_all_36_fixed_states(self):
        repo = Path(__file__).resolve().parents[1]
        proof = json.loads((ROOT / "current-loader-fixed36.result.json").read_text())
        self.assertEqual(proof["counts"], dict(fixed_cells=36, strict_pass=36, terminal_interrupted=0, failed=0))
        self.assertEqual(len(proof["rows"]), 36)
        keys = set()
        for entry in proof["rows"]:
            with self.subTest(case=entry["case"]):
                result_path = repo / entry["result"]
                result = json.loads(result_path.read_text())
                self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), entry["result_sha256"])
                self.assertEqual(hashlib.sha256((repo / entry["input"]).read_bytes()).hexdigest(), entry["input_sha256"])
                self.assertEqual(result["loader_revision"], proof["game_revision"])
                self.assertTrue(result["passed"] and result["loaded_from_image"] and result["roundtrip_loaded_from_image"])
                self.assertEqual(result["continued_updates"], 6000)
                self.assertEqual(result["second_policy_extra_orders"], 0)
                self.assertTrue(result["campaign_files_equal"])
                for name in ("initial_difference", "second_policy_difference", "roundtrip_difference", "roundtrip_after_100_difference"):
                    self.assertEqual(result[name], "")
                keys.add((entry["source_revision"], entry["map"], entry["saved_tick"]))
        sources = {key[0] for key in keys}
        self.assertEqual(len(sources), 4)
        self.assertEqual(keys, {(s, m, t) for s in sources for m in (1, 3, 6) for t in (500, 6000, 20000)})
        old = json.loads((repo / proof["former_terminal"]["historical_result"]).read_text())
        self.assertFalse(old["passed"])
        self.assertEqual(old["input_sha256"], proof["former_terminal"]["input_sha256"])
        self.assertTrue(proof["former_terminal"]["current_passed"])

    def test_six_late_1101_images_use_verified_current_loader_and_c167_scope(self):
        summary = json.loads((ROOT / "1101-late-complete.result.json").read_text())
        loader = json.loads((ROOT / "current-loader-2026-12-31.json").read_text())
        self.assertEqual(len(summary["cases"]), 6)
        self.assertFalse(summary["historical_matrix"]["uniform_latest_loader"])
        for entry in summary["cases"]:
            with self.subTest(case=entry["case"]):
                case = ROOT / "archive" / (entry["case"] + ".sav")
                result_path = case.with_suffix(".result.json")
                result = json.loads(result_path.read_text())
                self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), entry["save_sha256"])
                self.assertEqual(hashlib.sha256(result_path.read_bytes()).hexdigest(), entry["proof_sha256"])
                self.assertEqual(result["loader_binary_sha256"], loader["loader_binary_sha256"])
                self.assertEqual(result["loader_driver_sha256"], loader["loader_driver_sha256"])
                self.assertNotEqual(result["writer_driver_sha256"], result["loader_driver_sha256"])
                self.assertTrue(result["loader_driver_modified_from_game_base"])
                self.assertFalse(result["legends_before_policy"])
                self.assertEqual(result["legends_after_policy"], result["map"] == 1)
                self.assertEqual(result["overlay_policy_calls"].count("TryTakeLegends"), int(result["map"] == 1))
                self.assertIn("TakeHordeForge", result["overlay_policy_calls"])
                self.assertEqual(result["second_policy_extra_orders"], 0)
                self.assertTrue(result["passed"] and result["loaded_from_image"])
                self.assertEqual(result["continued_updates"], 6000)

    def test_phase_saves_contain_active_work_and_strict_native_results(self):
        cases = sorted([*(ROOT / "phases").glob("*.sav"), *(ROOT / "phases-more").glob("*.sav")])
        self.assertGreater(len(cases), 0)
        for case in cases:
            with self.subTest(case=case.name):
                metadata = json.loads(Path(str(case) + ".json").read_text())
                result = json.loads(case.with_suffix(".result.json").read_text())
                state = metadata["state"]
                evidence = metadata["phase_evidence"]
                actor = next(a for a in state["actors"] if a["id"] == evidence["actor_id"])
                self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
                self.assertEqual(metadata["saved_tick"], state["tick"])
                self.assertEqual(state["tick"], result["saved_tick"])
                self.assertLess(metadata["saved_tick"], metadata["requested_ticks"])
                self.assertEqual(actor["file"], evidence["file"])
                self.assertEqual(actor["template"], evidence["template"])
                self.assertTrue(actor["alive"] and not actor["removed"])
                self.assertEqual((actor["team"], actor["owner"]), (0, evidence["owner"]))
                if metadata["phase"] == "construction":
                    self.assertTrue(evidence["structure"])
                    self.assertGreater(evidence["construction_before"], actor["construction"])
                    self.assertGreater(actor["construction"], 0)
                elif metadata["phase"] == "lesson":
                    self.assertEqual(actor["lesson"], 1)
                    self.assertGreater(actor["lesson_work"], 0)
                    self.assertEqual(evidence["lesson_owner"], actor["owner"])
                    self.assertEqual(base64.b64decode(state["skills"])[0], 0)
                elif metadata["phase"] == "forge":
                    self.assertTrue(evidence["smithy"])
                    self.assertEqual((actor["file"], actor["template"]), ("ARMY__02.DAT", 12))
                    self.assertEqual(base64.b64decode(actor["forge_queue"])[0], 1)
                    self.assertGreater(actor["forge_work"], 0)
                    self.assertEqual(base64.b64decode(state["grades"])[1], 0)
                else:
                    self.fail("Unknown phase fixture")
                self.assertTrue(result["passed"] and result["loaded_from_image"])
                self.assertTrue(result["roundtrip_loaded_from_image"] and result["campaign_files_equal"])
                self.assertEqual(result["continued_updates"], 6000)
                self.assertEqual(result["second_policy_extra_orders"], 0)
                for key in (
                    "image_refused",
                    "initial_difference",
                    "second_policy_difference",
                    "roundtrip_difference",
                    "roundtrip_after_100_difference",
                ):
                    self.assertEqual(result[key], "")

    def test_terminal_interruption_is_not_archived_as_a_pass(self):
        case = ROOT / "archive/incomplete/1123-map3-20000.sav"
        result = json.loads(case.with_suffix(".result.json").read_text())
        self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
        self.assertFalse(result["passed"])
        self.assertTrue(result["loaded_from_image"])
        self.assertEqual(result["initial_difference"], "")
        self.assertEqual(result["second_policy_difference"], "")
        self.assertEqual(result["second_policy_extra_orders"], 0)
        self.assertIn("Outcome after 2525/6000 updates", result["error"])
        self.assertNotIn("continued_updates", result)
        terminal = json.loads(case.with_suffix(".terminal.result.json").read_text())
        self.assertEqual(terminal["input_sha256"], result["input_sha256"])
        self.assertFalse(terminal["passed"])
        self.assertTrue(terminal["diagnostic_passed"])
        self.assertEqual(terminal["terminal_updates"], 2525)
        self.assertIn("предводитель погиб", terminal["terminal_outcome"])
        self.assertEqual(terminal["terminal_pair_difference"], "")
        self.assertTrue(terminal["terminal_roundtrip_loaded_from_image"])
        self.assertEqual(terminal["terminal_roundtrip_difference"], "")
        self.assertTrue(terminal["campaign_files_equal"])
        self.assertEqual(
            hashlib.sha256(case.with_suffix(".terminal.sav").read_bytes()).hexdigest(),
            terminal["terminal_image_sha256"],
        )

    def test_archived_native_results_match_their_saves(self):
        revisions = {
            "1101": "329d3522ea40ea630f0e2617da86b6aa7deab6cb",
            "1112": "92886de2c8398a48479241fb03527c739ae2a749",
            "1119": "e60356d781ae65da69937c1903c0b79553537468",
            "1123": "9c3a1b7367195a89a6204f533396ce5e713c6a55",
        }
        for case in sorted((ROOT / "archive").glob("*.sav")):
            with self.subTest(case=case.name):
                metadata = json.loads(Path(str(case) + ".json").read_text())
                result = json.loads(case.with_suffix(".result.json").read_text())
                state = metadata["state"]
                self.assertEqual(metadata["source_revision"], revisions[case.name.split("-")[0]])
                self.assertEqual(metadata["source_revision"], result["source_revision"])
                self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
                self.assertEqual(len(case.read_bytes()), metadata["packed_bytes"])
                self.assertEqual(metadata["requested_ticks"], state["tick"])
                self.assertEqual(state["tick"], result["saved_tick"])
                self.assertEqual(metadata["map"], state["map"])
                self.assertEqual(state["map"], result["map"])
                self.assertEqual(metadata["route"][-1], state["map"])
                self.assertEqual(state["actor_count"], len(state["actors"]))
                self.assertGreater(state["actor_count"], 0)
                self.assertTrue(metadata["orders"])
                self.assertTrue(result["passed"])
                self.assertTrue(result["loaded_from_image"])
                self.assertTrue(result["roundtrip_loaded_from_image"])
                self.assertTrue(result["campaign_files_equal"])
                self.assertEqual(result["continued_updates"], 6000)
                self.assertEqual(result["second_policy_extra_orders"], 0)
                for key in (
                    "image_refused",
                    "initial_difference",
                    "second_policy_difference",
                    "roundtrip_difference",
                    "roundtrip_after_100_difference",
                ):
                    self.assertEqual(result[key], "")

    def test_arrival_save_keeps_native_transfer_evidence(self):
        for map_number, route in ((3, [1, 2, 3]), (6, [1, 2, 3, 6])):
            case = ROOT / f"archive/1101-arrival-map{map_number}-500.sav"
            metadata = json.loads(Path(str(case) + ".json").read_text())
            result = json.loads(case.with_name(f"1101-arrival-map{map_number}-500.result.json").read_text())
            self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
            self.assertEqual(metadata["route"], route)
            self.assertEqual(metadata["ai_level"], len(route))
            self.assertEqual(metadata["state"]["tick"], 500)
            self.assertEqual(metadata["state"]["actor_count"], len(metadata["state"]["actors"]))
            self.assertTrue(
                result["passed"] and result["loaded_from_image"] and result["campaign_files_equal"]
            )
            self.assertEqual(result["continued_updates"], 6000)
            self.assertEqual(result["roundtrip_after_100_difference"], "")

    def test_original_save_and_native_result_agree(self):
        case = ROOT / "1101-map1-500.sav"
        metadata = json.loads(Path(str(case) + ".json").read_text())
        result = json.loads((ROOT / "1101-map1-500.result.json").read_text())
        self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
        self.assertEqual(len(case.read_bytes()), metadata["packed_bytes"])
        self.assertEqual(metadata["source_revision"], result["source_revision"])
        self.assertEqual(metadata["requested_ticks"], result["saved_tick"])
        state = metadata["state"]
        self.assertEqual((state["map"], state["tick"]), (1, 500))
        self.assertEqual(state["actor_count"], len(state["actors"]))
        farm_id = int(
            next(order.split(":")[1] for order in metadata["orders"] if order.startswith("BuildFarm:"))
        )
        farm = next(actor for actor in state["actors"] if actor["id"] == farm_id)
        self.assertTrue(farm["alive"])
        self.assertLess(len(bytes.fromhex(farm["record"])), 0x29)
        self.assertTrue(result["passed"] and result["loaded_from_image"])
        self.assertEqual(result["continued_updates"], 6000)
        self.assertEqual(result["second_policy_extra_orders"], 0)
        self.assertTrue(result["roundtrip_loaded_from_image"])
        for key in (
            "image_refused",
            "initial_difference",
            "second_policy_difference",
            "roundtrip_difference",
            "roundtrip_after_100_difference",
        ):
            self.assertEqual(result[key], "")
        self.assertEqual(result["mutated_short_building"]["exit"], 1)
        self.assertIn(".hp", result["mutated_short_building"]["difference"])


if __name__ == "__main__":
    unittest.main()
