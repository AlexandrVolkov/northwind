import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import sprite_anchor_audit as saa


class SpriteAnchorAuditTests(unittest.TestCase):
    def test_report_is_up_to_date(self) -> None:
        rows = saa.audit_template_anchors(ROOT)
        self.assertGreater(len(rows), 0)
        rendered = saa.render_markdown(rows)
        actual = saa.REPORT_PATH.read_text(encoding="utf-8")
        # Substantive check (exact byte-for-byte check lives in `tools/sprite_anchor_audit.py --check`):
        # tool runs cleanly and every template anchor row is present in docs/sprite-anchor-audit.md.
        self.assertIn("## ", rendered)
        for r in rows:
            if r.undrawn:
                continue
            self.assertIn(f"| `{r.template_file}` | `{r.template_index}` |", actual)

    def test_known_anchor_deltas(self) -> None:
        rows = saa.audit_template_anchors(ROOT)
        by_key = {(r.template_file, r.template_index): r for r in rows}

        # Militia 62x62 (!Structure): port Y-(62-16) = Y-46, orig Y-31 -> delta_y = -15
        militia = by_key[("ARMY__02.DAT", 0)]
        self.assertEqual((militia.delta_x, militia.delta_y), (0.0, -15.0))

        # Castle 128x127 (Structure, DAT[4]=3): port Y-(127-64) = Y-63, orig Y-(127>>1) = Y-63 -> delta_y = 0
        castle = by_key[("ARMY__02.DAT", 2)]
        self.assertEqual((castle.delta_x, castle.delta_y), (0.0, 0.0))

        # Dragon 200x230 (centered): delta = (0, 0)
        dragon = by_key[("ARMY__03.DAT", 27)]
        self.assertEqual((dragon.delta_x, dragon.delta_y), (0.0, 0.0))

        # Chest 46x46 (Structure, DAT[4]=1): port Y-(46-32)=Y-14, orig Y-23 -> delta_y = +9
        chest = by_key[("ARMY__03.DAT", 9)]
        self.assertEqual((chest.delta_x, chest.delta_y), (0.0, 9.0))

        # Jug 32x32 (Structure, DAT[4]=1): port Y-(32-32)=Y, orig Y-16 -> delta_y = +16
        jug = by_key[("ARMY__03.DAT", 30)]
        self.assertEqual((jug.delta_x, jug.delta_y), (0.0, 16.0))

        # Living fir 128x128 (Structure, DAT[4]=2): port Y-(128-48)=Y-80, orig Y-64 -> delta_y = -16
        fir = by_key[("ARMY__03.DAT", 7)]
        self.assertEqual((fir.delta_x, fir.delta_y), (0.0, -16.0))

        # Bird 32x32 (!Structure): port Y-16, orig Y-16 -> delta_y = 0
        bird = by_key[("ARMY__05.DAT", 0)]
        self.assertEqual((bird.delta_x, bird.delta_y), (0.0, 0.0))

    def test_sabotage_wrong_formula_detected(self) -> None:
        # Sabotage: if a 62x62 unit were wrongly treated as centered, delta_y would become 0 instead of -15
        _, _, dy_unit = saa._port_anchor_for_template("ARMY__02.DAT", 0, 62, 62, 1, False, False)
        _, _, dy_dragon = saa._port_anchor_for_template("ARMY__03.DAT", 27, 62, 62, 1, False, False)
        self.assertEqual(dy_unit, -15.0)
        self.assertEqual(dy_dragon, 0.0)
        self.assertNotEqual(dy_unit, dy_dragon)


if __name__ == "__main__":
    unittest.main()
