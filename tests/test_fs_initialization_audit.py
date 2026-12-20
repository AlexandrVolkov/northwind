import json
import os
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from analyze_executable import EXE_SHA256
import docs_link_audit

try:
    import fs_initialization_audit as audit_mod
    HAS_UNICORN = True
except ImportError:
    audit_mod = None
    HAS_UNICORN = False

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "fs-initialization-audit.json"
DOC_PATH = ROOT / "docs" / "fs-initialization-audit.md"
CS_H285E_PATH = ROOT / "scripts" / "OriginalBlockH285E.cs"

GAME_ENV = os.environ.get("NORTHWIND_GAME")
GAME_DIR = Path(GAME_ENV) if GAME_ENV and Path(GAME_ENV).is_dir() else None


class FsInitializationAuditOfflineTests(unittest.TestCase):
    def test_fixture_structure_and_invariants(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["format_version"], 1)
        self.assertEqual(fixture["source_sha256"], EXE_SHA256)

        # Ensure no raw EXE bytes or disassembly listing leaked into the fixture.
        raw_text = FIXTURE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("disassembly", raw_text.lower())
        self.assertNotIn("raw_bytes", raw_text.lower())
        self.assertNotIn("payload", raw_text.lower())

        proc = fixture["procedure"]
        self.assertEqual(proc["proc_start"], "0x285E")
        self.assertEqual(proc["proc_end_exclusive"], "0x2CDA")
        self.assertEqual(proc["ret_offset"], "0x2CD9")
        self.assertEqual(proc["byte_length"], 1148)
        self.assertEqual(proc["instruction_count"], 129)
        self.assertEqual(proc["calls_inside_proc"], 0)
        self.assertEqual(proc["int31_sites"], ["0x2864", "0x2882", "0x289A"])
        self.assertEqual(proc["error_branch_sites"], ["0x286D", "0x2889", "0x28A1"])
        self.assertEqual(proc["mov_fs_site"], "0x28A7")
        self.assertEqual(proc["fs_write_count"], 107)
        self.assertEqual(proc["fs_limit_constant"], "0x01C3")
        self.assertEqual(proc["fs_region_bytes"], 452)
        self.assertEqual(proc["alloc_26f8_fs_stride"], "0x01C3")
        self.assertEqual(proc["fixup_counts"], {"LE:1": 105, "LE:2": 3, "LE:3": 0})

        table = fixture["service_table"]
        self.assertEqual(len(table), 107)
        le1_rows = [r for r in table if r["target_obj"] == "LE:1"]
        le2_rows = [r for r in table if r["target_obj"] == "LE:2"]
        self.assertEqual(len(le1_rows), 105)
        self.assertEqual(len(le2_rows), 2)
        self.assertEqual(
            {(r["fs_offset"], r["target_offset"]) for r in le2_rows},
            {("0x00C", "0x1C8E"), ("0x135", "0x1969")},
        )

        gaps = fixture["unwritten_gaps"]
        self.assertEqual(len(gaps), 7)
        self.assertEqual(sum(g["length"] for g in gaps), 24)

        scenarios = {s["name"]: s for s in fixture["scenarios"]}
        self.assertEqual(
            set(scenarios.keys()),
            {"success_a", "success_b", "fail_dpmi_0000", "fail_dpmi_0007", "fail_dpmi_0008"},
        )
        # Success cases: different raw hashes (relocation), identical normalized hashes
        self.assertNotEqual(
            scenarios["success_a"]["memory"]["hashes"]["fs_region_raw_sha256"],
            scenarios["success_b"]["memory"]["hashes"]["fs_region_raw_sha256"],
        )
        self.assertEqual(
            scenarios["success_a"]["memory"]["hashes"]["fs_region_normalized_sha256"],
            scenarios["success_b"]["memory"]["hashes"]["fs_region_normalized_sha256"],
        )
        for sname in ("success_a", "success_b"):
            s = scenarios[sname]
            self.assertTrue(s["execution"]["reached_ret"])
            self.assertEqual(s["execution"]["ldt_accessed_writes"], 1)
            self.assertEqual(s["host_descriptors_after"][0]["descriptor_after_cpu"]["access"], "0xF3")
            self.assertEqual(s["memory"]["fs_write_events"], 107)
            self.assertEqual(s["memory"]["outside_fs_write_count"], 0)
            self.assertEqual(s["memory"]["modified_byte_count"], 428)
            self.assertEqual(s["memory"]["preserved_byte_count"], 24)

        # Failure cases: EAX=6, CF=1, FS unchanged, 0 writes, partial descriptor consequences
        self.assertEqual(len(scenarios["fail_dpmi_0000"]["host_descriptors_after"]), 0)
        self.assertEqual(len(scenarios["fail_dpmi_0007"]["host_descriptors_after"]), 1)
        self.assertEqual(scenarios["fail_dpmi_0007"]["host_descriptors_after"][0]["base"], "0x00000000")
        self.assertEqual(len(scenarios["fail_dpmi_0008"]["host_descriptors_after"]), 1)
        self.assertEqual(scenarios["fail_dpmi_0008"]["host_descriptors_after"][0]["base"], "0x03F00000")
        self.assertEqual(scenarios["fail_dpmi_0008"]["host_descriptors_after"][0]["limit"], "0x00000000")
        for fname in ("fail_dpmi_0000", "fail_dpmi_0007", "fail_dpmi_0008"):
            f = scenarios[fname]
            self.assertTrue(f["execution"]["reached_ret"])
            self.assertEqual(f["final_state"]["eax"], "0x00000006")
            self.assertEqual(f["final_state"]["cf"], 1)
            self.assertFalse(f["final_state"]["fs_changed"])
            self.assertEqual(f["memory"]["modified_byte_count"], 0)

        self.assertGreaterEqual(len(fixture["sabotage_checks"]), 5)
        for sab in fixture["sabotage_checks"]:
            self.assertTrue(sab["reached_ret"])
            self.assertTrue(sab["detected"])

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_doc_matches_fixture_render(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        rendered = audit_mod.render_markdown(fixture)
        actual = DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(actual, rendered, "docs/fs-initialization-audit.md is stale vs fixture")

    def test_doc_has_no_broken_links_or_refs(self) -> None:
        issues = docs_link_audit.audit_docs(doc_files=[DOC_PATH])
        self.assertEqual(issues, [], f"Broken links/refs in docs/fs-initialization-audit.md: {issues}")

    def test_cross_check_original_block_h285e_slots(self) -> None:
        """Verify all 107 (fs_offset, target, write_order) entries match scripts/OriginalBlockH285E.cs."""
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        cs_text = CS_H285E_PATH.read_text(encoding="utf-8")
        pattern = re.compile(
            r"s\.M\.Write32\(unchecked\(s\.SegBase\[4\] \+ 0x([0-9a-fA-F]+)u\), \(0x([0-9a-fA-F]+)u\)\);"
        )
        cs_writes = [(int(m.group(1), 16), int(m.group(2), 16)) for m in pattern.finditer(cs_text)]
        fixture_writes_in_order = [
            (int(r["fs_offset"], 16), int(r["target_offset"], 16))
            for r in sorted(fixture["service_table"], key=lambda x: x["write_order"])
        ]
        self.assertEqual(len(cs_writes), 107)
        self.assertEqual(cs_writes, fixture_writes_in_order)

    @unittest.skipUnless(HAS_UNICORN, "unicorn not installed")
    def test_exe_identity_check_rejects_wrong_binary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "NORWIND.EXE"
            fake.write_bytes(b"MZ" + b"\x00" * 1024)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                audit_mod.load_verified_exe(Path(tmp))


@unittest.skipUnless(HAS_UNICORN and GAME_DIR is not None, "requires unicorn and NORTHWIND_GAME")
class FsInitializationAuditLiveUnicornTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw, cls.le, cls.objects = audit_mod.load_verified_exe(GAME_DIR)
        cls.code = cls.objects[0]["payload"]
        cls.le2 = cls.objects[1]["payload"]
        cls.fixups = audit_mod.extract_le1_fixups(cls.raw, cls.le, cls.objects)
        cls.structure = audit_mod.analyze_procedure_structure(cls.code, cls.fixups)
        cls.fs_writes = cls.structure["fs_writes"]

    def test_live_unicorn_audit_matches_committed_fixture_and_doc(self) -> None:
        live = audit_mod.run_audit(GAME_DIR)
        committed = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(live, committed)
        self.assertEqual(audit_mod.render_markdown(live), DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_mutations_all_reach_ret_and_produce_distinct_results(self) -> None:
        base_spec = audit_mod.DEFAULT_SCENARIOS[0]
        fail7_spec = audit_mod.DEFAULT_SCENARIOS[3]

        baseline = audit_mod.run_unicorn_scenario(self.code, self.le2, self.fixups, self.fs_writes, base_spec)
        baseline_fail7 = audit_mod.run_unicorn_scenario(self.code, self.le2, self.fixups, self.fs_writes, fail7_spec)

        # 1. Service target address sabotage (FS:[0x01D]: 0x81D9 -> 0x81DA)
        mut_target = audit_mod.run_unicorn_scenario(
            self.code,
            self.le2,
            self.fixups,
            self.fs_writes,
            base_spec,
            code_patches={0x28AF: struct.pack("<I", (base_spec.le1_base + 0x81DA) & 0xFFFFFFFF)},
        )
        self.assertTrue(mut_target["execution"]["reached_ret"])
        self.assertTrue(mut_target["execution"]["stack_balanced_ret4"])
        self.assertEqual(mut_target["final_state"]["eax"], "0x00000000")
        self.assertEqual(mut_target["final_state"]["cf"], 0)
        self.assertNotEqual(
            mut_target["memory"]["hashes"]["fs_region_normalized_sha256"],
            baseline["memory"]["hashes"]["fs_region_normalized_sha256"],
        )

        # 2. FS offset sabotage (FS:[0x01D] -> FS:[0x01C])
        mut_offset = audit_mod.run_unicorn_scenario(
            self.code,
            self.le2,
            self.fixups,
            self.fs_writes,
            base_spec,
            code_patches={0x28AD: struct.pack("<H", 0x001C)},
        )
        self.assertTrue(mut_offset["execution"]["reached_ret"])
        self.assertTrue(mut_offset["execution"]["stack_balanced_ret4"])
        self.assertEqual(mut_offset["final_state"]["eax"], "0x00000000")
        self.assertEqual(mut_offset["memory"]["modified_byte_count"], 427)
        self.assertNotEqual(mut_offset["memory"]["preserved_gaps"], baseline["memory"]["preserved_gaps"])
        self.assertNotEqual(
            mut_offset["memory"]["hashes"]["fs_region_raw_sha256"],
            baseline["memory"]["hashes"]["fs_region_raw_sha256"],
        )

        # 3. Descriptor limit sabotage (DPMI 0008h DX: 0x01C3 -> 0x01C2)
        mut_limit = audit_mod.run_unicorn_scenario(
            self.code,
            self.le2,
            self.fixups,
            self.fs_writes,
            base_spec,
            code_patches={0x2894: struct.pack("<H", 0x01C2)},
        )
        self.assertTrue(mut_limit["execution"]["reached_ret"])
        self.assertTrue(mut_limit["execution"]["stack_balanced_ret4"])
        self.assertEqual(mut_limit["host_descriptors_after"][0]["limit"], "0x000001C2")
        self.assertEqual(mut_limit["dpmi_calls"][2]["segment_limit"], "0x000001C2")
        self.assertNotEqual(
            mut_limit["host_descriptors_after"][0]["descriptor_after_cpu"]["limit"],
            baseline["host_descriptors_after"][0]["descriptor_after_cpu"]["limit"],
        )

        # 4. Descriptor base sabotage ([LE:2:0x69E]: 0x03F00000 -> 0x03F00010)
        mut_base = audit_mod.run_unicorn_scenario(
            self.code,
            self.le2,
            self.fixups,
            self.fs_writes,
            base_spec,
            fs_base_override=base_spec.fs_base + 0x10,
        )
        self.assertTrue(mut_base["execution"]["reached_ret"])
        self.assertTrue(mut_base["execution"]["stack_balanced_ret4"])
        self.assertEqual(mut_base["host_descriptors_after"][0]["base"], "0x03F00010")
        self.assertFalse(mut_base["memory"]["post_guard_unchanged"])
        self.assertGreater(mut_base["memory"]["outside_fs_write_count"], 0)
        self.assertNotEqual(
            mut_base["memory"]["hashes"]["fs_region_raw_sha256"],
            baseline["memory"]["hashes"]["fs_region_raw_sha256"],
        )

        # 5. Failure branch sabotage (DPMI 0007h fail error code EAX: 6 -> 7)
        mut_fail = audit_mod.run_unicorn_scenario(
            self.code,
            self.le2,
            self.fixups,
            self.fs_writes,
            fail7_spec,
            code_patches={0x2885: struct.pack("<I", 7)},
        )
        self.assertTrue(mut_fail["execution"]["reached_ret"])
        self.assertTrue(mut_fail["execution"]["stack_balanced_ret4"])
        self.assertEqual(mut_fail["final_state"]["cf"], 1)
        self.assertEqual(mut_fail["final_state"]["eax"], "0x00000007")
        self.assertNotEqual(mut_fail["final_state"]["eax"], baseline_fail7["final_state"]["eax"])
        self.assertFalse(mut_fail["final_state"]["fs_changed"])
        self.assertEqual(mut_fail["memory"]["modified_byte_count"], 0)


if __name__ == "__main__":
    unittest.main()
