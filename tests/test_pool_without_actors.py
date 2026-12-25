import json
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pool_without_actors_audit as pwa  # noqa: E402


class PoolWithoutActorsTests(unittest.TestCase):
    def test_no_new_unactored_pool_records_and_doc_in_sync(self) -> None:
        saved = json.loads(pwa.FIXTURE_PATH.read_text(encoding="utf-8"))
        live = pwa.audit_maps()
        self.assertEqual(live, saved, "Pool records without SkirmishActor changed!")
        self.assertEqual(pwa.render_doc(live), pwa.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_new_non_actor_template_detected(self) -> None:
        saved = json.loads(pwa.FIXTURE_PATH.read_text(encoding="utf-8"))
        orig = pwa.render_doc(saved)
        saved["maps"][0]["without_actor"] += 1
        self.assertNotEqual(pwa.render_doc(saved), orig)

    def test_no_walk_of_the_original_takes_a_record_without_an_actor(self) -> None:
        # The pits are drawn (1D2E5); no other condition over the template lets such a record through.
        self.assertEqual({(0x1D2E5, ("ARMY__03.DAT", 12)), (0x1D2E5, ("ARMY__03.DAT", 31))}, set(pwa.leaks()))

    def test_the_records_have_no_group_and_full_health(self) -> None:
        templates = pwa.loose_templates()
        records = pwa.loose_records()
        self.assertGreater(len(records), 100)
        for key, record in records:
            self.assertEqual(0, record[0x1B], key)
            if templates[key][0x46] < 127:
                self.assertEqual(templates[key][0x45], record[0x19], key)

    def test_sabotage_a_building_gets_through(self) -> None:
        # The same conditions take a real building (class 1 without 60h) in the surrender, the census and B319.
        building = bytearray(0xAB)
        building[0x40:0x44] = (0x108).to_bytes(4, "little")
        for site in (0xF23C, 0xD51B, 0xB38C, 0x1EA34):
            kind, arg, _ = pwa.CHAIN_WALKS[site]
            self.assertTrue(pwa.passes(kind, arg, bytes(building)), f"{site:X}")

    def test_the_list_of_walks_is_the_listing(self) -> None:
        folder = os.environ.get("NORTHWIND_DISASM")
        if not folder or not (Path(folder) / "NORWIND.LE1.asm").exists():
            self.skipTest("no disassembly (branch game-files)")
        step = re.compile(r"add\s+(e[a-z]{2}), dword ptr \[\1 \+ 0x10\]\s*$")
        def sites(name: str) -> set[int]:
            return {int(line.split()[0], 16) for line in (Path(folder) / name).read_text(encoding="utf-8", errors="replace").splitlines() if step.search(line)}
        self.assertEqual(set(pwa.CHAIN_WALKS), sites("NORWIND.LE1.asm"))
        for wrk, (site, _) in pwa.WRK_WALKS.items():
            self.assertEqual({site}, sites(wrk + ".asm"))

    def test_the_conditions_are_in_the_loops(self) -> None:
        # The mask of a condition (or its second byte: `and ah, 0Fh`) is an immediate of the loop that ends at the step; the masks of 2035C, 21DD4, 224AA and C439 come from their callers.
        folder = os.environ.get("NORTHWIND_DISASM")
        if not folder or not (Path(folder) / "NORWIND.LE1.asm").exists():
            self.skipTest("no disassembly (branch game-files)")
        code = []
        for line in (Path(folder) / "NORWIND.LE1.asm").read_text(encoding="utf-8", errors="replace").splitlines():
            if m := re.match(r"\s*([0-9A-F]+)\s+[0-9a-f]+\s+(\S.*)$", line):
                code.append((int(m[1], 16), m[2].strip()))
        index = {a: i for i, (a, _) in enumerate(code)}
        for site, (kind, arg, _) in pwa.CHAIN_WALKS.items():
            if kind not in ("mask", "none", "any0") and site != 0x1EA34:
                continue
            back = next(int(m[1], 16) for _, t in code[index[site]:index[site] + 12] if (m := re.match(r"j\w+\s+0x([0-9a-f]+)$", t)) and int(m[1], 16) < site)
            seen = set()
            for _, text in code[index[back]:index[site]]:
                if m := re.match(r"(?:and|test)\s.*, (0x[0-9a-f]+|\d+)$", text):
                    value = int(m[1], 0)
                    seen |= {value, value << 8} if re.match(r"and\s+[abcd]h,", text) else {value}
            for mask in {pair[0] for pair in arg} if kind == "masks" else {arg[0]}:
                self.assertTrue(any(value & mask == mask for value in seen), f"{site:X}")   # 2276D: `and eax, F28h; cmp al, 8`


if __name__ == "__main__":
    unittest.main()
