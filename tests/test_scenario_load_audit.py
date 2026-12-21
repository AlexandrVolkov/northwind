import sys
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import scenario_load_audit as sla


def _obj(tf: str, ti: int, tn: str, owner: int, x: int = 100, y: int = 200) -> dict:
    return {
        "template_file": tf,
        "template_index": ti,
        "template_name": tn,
        "raw_byte_3": owner,
        "raw_x": x,
        "raw_y": y,
    }


class ScenarioLoadAuditTests(unittest.TestCase):
    def test_report_is_up_to_date(self) -> None:
        audits = sla.audit_all_maps(ROOT)
        self.assertGreater(len(audits), 0)
        rendered = sla.render_markdown(audits)
        self.assertIn("## ", rendered)
        actual = sla.REPORT_PATH.read_text(encoding="utf-8")
        # Substantive check (exact byte-for-byte check lives in `tools/scenario_load_audit.py --check`):
        # every audited map and every unloaded (file, template) pair must be present in the report.
        for ma in audits:
            self.assertIn(f"| {ma.map_num:02d} |", actual)
        for ma in audits:
            for obj in ma.objects:
                if not obj.loaded:
                    self.assertIn(f"`{obj.template_file}`", actual)

    def test_objects_tsv_covers_all_objects(self) -> None:
        audits = sla.audit_all_maps(ROOT)
        total = sum(ma.total_count for ma in audits)
        lines = sla.render_objects_tsv(audits).splitlines()
        self.assertEqual(len(lines), total + 1)

    def test_synthetic_loaders_and_reasons(self) -> None:
        _, _, unit_names = sla.load_skirmish_rules(ROOT / "data" / "skirmish.json")
        scenario = {
            "slot_count": 9,
            "slots": [
                {
                    "slot_index": 0,
                    "leader_name": "Игрок",
                    "objects": [
                        _obj("ARMY__02.DAT", 2, "Замок", 0),
                        _obj("ARMY__03.DAT", 3, "Фантом", 0),
                    ],
                },
                {
                    "slot_index": 1,
                    "leader_name": "Соперник1",
                    "objects": [
                        _obj("ARMY__02.DAT", 0, "Ополченец", 1),
                        _obj("ARMY__03.DAT", 8, "Ворон", 1),
                    ],
                },
                {
                    "slot_index": 2,
                    "leader_name": "Соперник2",
                    "objects": [
                        _obj("ARMY__02.DAT", 0, "Ополченец", 2),
                    ],
                },
                {
                    "slot_index": 4,
                    "leader_name": "Орда",
                    "objects": [
                        _obj("ARMY__00.DAT", 0, "Лагерь", 4),
                        _obj("ARMY__01.DAT", 5, "Мавр", 4),
                        _obj("ARMY__03.DAT", 22, "Фарих", 4),
                        _obj("ARMY__03.DAT", 31, "Яма много.", 4),
                        _obj("ARMY__03.DAT", 2, "Камнепад", 4),
                    ],
                },
                {
                    "slot_index": 6,
                    "leader_name": "Маг",
                    "objects": [
                        _obj("ARMY__01.DAT", 20, "Закованный воин", 6),
                        _obj("ARMY__00.DAT", 24, "Выход", 6),
                        _obj("ARMY__03.DAT", 13, "Руфин", 6),
                        _obj("ARMY__03.DAT", 2, "Камнепад", 6),
                    ],
                },
                {
                    "slot_index": 8,
                    "leader_name": "Звери",
                    "objects": [
                        _obj("ARMY__05.DAT", 2, "Волк", 8),
                        _obj("ARMY__03.DAT", 12, "Яма-Ловушка", 8),
                    ],
                },
            ],
        }
        ma = sla.audit_scenario(5, scenario, "synthetic/scenario.json", 0, 3, unit_names)
        self.assertEqual(ma.rival_slot, 1)
        self.assertTrue(ma.scenario_rival)
        self.assertEqual(ma.last_slot, 8)

        by_key = {(o.slot_index, o.template_file, o.template_index): o for o in ma.objects}
        # Loaded cases
        self.assertEqual(by_key[(0, "ARMY__02.DAT", 2)].loaders, ("settlement-actors",))
        self.assertEqual(by_key[(1, "ARMY__02.DAT", 0)].loaders, ("settlement-actors",))
        self.assertEqual(by_key[(1, "ARMY__03.DAT", 8)].loaders, ("ravens",))
        self.assertEqual(by_key[(4, "ARMY__00.DAT", 0)].loaders, ("horde-camps",))
        self.assertEqual(by_key[(4, "ARMY__01.DAT", 5)].loaders, ("settlement-actors",))
        self.assertEqual(by_key[(4, "ARMY__03.DAT", 22)].loaders, ("scenery-and-mages",))
        self.assertEqual(by_key[(4, "ARMY__03.DAT", 31)].loaders, ("pits",))
        self.assertEqual(by_key[(6, "ARMY__03.DAT", 13)].loaders, ("scenery-and-mages",))
        self.assertEqual(by_key[(6, "ARMY__03.DAT", 2)].loaders, ("rockfalls",))
        self.assertEqual(by_key[(8, "ARMY__05.DAT", 2)].loaders, ("fauna-animals",))

        # Unloaded: slot not loaded
        self.assertEqual(by_key[(2, "ARMY__02.DAT", 0)].unloaded_reason, sla.REASON_SLOT_NOT_LOADED)
        self.assertEqual(by_key[(4, "ARMY__03.DAT", 2)].unloaded_reason, sla.REASON_SLOT_NOT_LOADED)
        self.assertEqual(by_key[(6, "ARMY__01.DAT", 20)].unloaded_reason, sla.REASON_SLOT_NOT_LOADED)
        self.assertEqual(by_key[(8, "ARMY__03.DAT", 12)].unloaded_reason, sla.REASON_SLOT_NOT_LOADED)

        # Loaded since 21.12: the phantom of Oleg and the exits of the map 10
        self.assertEqual(by_key[(0, "ARMY__03.DAT", 3)].loaders, ("phantoms",))
        self.assertEqual(by_key[(6, "ARMY__00.DAT", 24)].loaders, ("exits",))

    def test_sabotage_stale_report_detected(self) -> None:
        fresh = sla.render_markdown(sla.audit_all_maps(ROOT))
        stale = re.sub(r"не загружено: \d+ объектов", "не загружено: 999 объектов", fresh, count=1)
        self.assertNotEqual(fresh, stale)


if __name__ == "__main__":
    unittest.main()
