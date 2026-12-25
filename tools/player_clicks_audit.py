#!/usr/bin/env python3
"""G92: Unicorn oracle + comparison table for right-click dispatcher 4C46 and object class 4607..4652 / 6845."""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_CS as CS,
    UC_X86_REG_DS as DS,
    UC_X86_REG_EAX as AX,
    UC_X86_REG_ECX as CX,
    UC_X86_REG_EDI as DI,
    UC_X86_REG_EFLAGS as FL,
    UC_X86_REG_ES as ES,
    UC_X86_REG_ESI as SI,
    UC_X86_REG_ESP as SP,
    UC_X86_REG_GDTR as GDTR,
    UC_X86_REG_SS as SS,
)

from campaign_initial_memory_audit import extract_le3_fixups  # noqa: E402
from fs_initialization_audit import extract_le1_fixups, load_verified_exe  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
OUT_JSON = ROOT / "tests" / "fixtures" / "player-clicks.json"
OUT_DOC = ROOT / "docs" / "player-clicks.md"
SKIRMISH_MAIN = ROOT / "scripts" / "SkirmishMain.cs"

CODE = 0x100000
DATA = 0x1A0000
STACK = 0x7E0000
GDT = 0x7F0000
STOP = 0x7FF000


class ClickHarness:
    def __init__(self, game: Path) -> None:
        raw, le, objects = load_verified_exe(game)
        bases = {1: CODE, 2: 0, 3: DATA}
        code = bytearray(objects[0]["payload"])
        data = bytearray(objects[2]["payload"])
        for f in extract_le1_fixups(raw, le, objects, 0, len(code)):
            struct.pack_into("<I", code, f.site, bases[f.target_obj] + f.target_off)
        for site, target, offset in extract_le3_fixups(raw, le, objects):
            struct.pack_into("<I", data, site, bases[target] + offset)

        self.cpu = cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        cpu.mem_map(0, 0x800000)
        cpu.mem_write(0, bytes(objects[1]["payload"]))
        cpu.mem_write(DATA, bytes(data))
        cpu.mem_write(CODE, bytes(code))
        flat = struct.pack("<HHBBBB", 65535, 0, 0, 0x93, 0xCF, 0)
        cpu.mem_write(GDT + 0x10, flat + flat[:5] + b"\x9b" + flat[6:])
        cpu.reg_write(GDTR, (0, GDT, 31, 0))
        for seg in (DS, ES, SS):
            cpu.reg_write(seg, 0x10)
        cpu.reg_write(CS, 0x18)

        # Stub callees of 4C46 so we observe the exact dispatched branch and order byte [19C0]
        self.dispatched: list[tuple[str, int]] = []
        for addr, name in (
            (0x50F4, "50F4"),
            (0x4D50, "4D50"),
            (0x53D3, "53D3"),
            (0x52A6, "52A6"),
            (0x4E40, "4E40"),
            (0x4B02, "4B02"),
        ):
            cpu.mem_write(CODE + addr, b"\xc3")
            cpu.hook_add(
                UC_HOOK_CODE,
                lambda uc, _pc, _sz, n: self.dispatched.append((n, uc.mem_read(0x19C0, 1)[0])),
                user_data=name,
                begin=CODE + addr,
                end=CODE + addr,
            )

        # Stub D101 (tile class) to return configurable self.tile_class
        self.tile_class = 0
        cpu.mem_write(CODE + 0xD101, b"\xc3")
        cpu.hook_add(
            UC_HOOK_CODE,
            lambda uc, _pc, _sz, _d: uc.reg_write(AX, self.tile_class),
            begin=CODE + 0xD101,
            end=CODE + 0xD101,
        )
        cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)

    def eval_class(self, flags40: int, owner: int, player: int, ally_slot: int, war_mask: int) -> int:
        """Execute real LE:1 4607..4652 to compute [0x0D] object class."""
        rec = 0x50000
        tpl = 0x51000
        self.cpu.mem_write(rec, bytes(0x40))
        self.cpu.mem_write(rec + 3, bytes([owner]))
        self.cpu.mem_write(tpl, bytes(0x80))
        self.cpu.mem_write(tpl + 0x40, struct.pack("<I", flags40))
        self.cpu.mem_write(0x1972, bytes([player]))
        self.cpu.mem_write(0x1971, bytes([ally_slot]))
        self.cpu.mem_write(0x97A + 0xF5 * player + 0x12, struct.pack("<I", war_mask))
        self.cpu.reg_write(SI, rec)
        self.cpu.reg_write(DI, tpl)
        self.cpu.reg_write(FL, 2)
        self.cpu.emu_start(CODE + 0x4607, CODE + 0x4658, count=200)
        return self.cpu.mem_read(DATA + 0x0D, 1)[0]

    def eval_6845(self, flags40: int, owner: int, player: int, vis_mask: int, cl_mode: int) -> int:
        """Execute real LE:1 6845..6876 pointer visibility check (returns AL)."""
        rec = 0x50000
        tpl = 0x51000
        self.cpu.mem_write(rec, bytes(0x40))
        self.cpu.mem_write(rec + 3, bytes([owner]))
        self.cpu.mem_write(rec + 0x20, bytes([vis_mask]))
        self.cpu.mem_write(tpl, bytes(0x80))
        self.cpu.mem_write(tpl + 0x40, struct.pack("<I", flags40))
        self.cpu.mem_write(0x1972, bytes([player]))
        self.cpu.mem_write(0x1CA8, bytes([1 << player]))
        self.cpu.mem_write(STACK, struct.pack("<I", STOP))
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(SI, rec)
        self.cpu.reg_write(DI, tpl)
        self.cpu.reg_write(CX, cl_mode)
        self.cpu.reg_write(AX, 0xAA)
        self.cpu.reg_write(FL, 2)
        self.cpu.emu_start(CODE + 0x6845, STOP, count=200)
        return self.cpu.reg_read(AX) & 0xFF

    def eval_4c46(
        self,
        *,
        obj_ptr: int,
        obj_flags40: int,
        obj_class: int,
        tile_class: int,
        slot0_mode: int,
        slot2_mode: int,
        slot3_mode: int,
        slot4_mode: int,
    ) -> dict[str, Any]:
        self.dispatched.clear()
        self.tile_class = tile_class
        self.cpu.mem_write(DATA + 0x04, b"\x02")
        self.cpu.mem_write(DATA + 0x05, struct.pack("<I", obj_ptr))
        tpl = 0x52000
        self.cpu.mem_write(tpl, bytes(0x80))
        self.cpu.mem_write(tpl + 0x40, struct.pack("<I", obj_flags40))
        self.cpu.mem_write(DATA + 0x09, struct.pack("<I", tpl))
        self.cpu.mem_write(DATA + 0x0D, bytes([obj_class]))
        self.cpu.mem_write(0x19C0, b"\x00")
        self.cpu.mem_write(0x1955, struct.pack("<I", 5 * 32))
        self.cpu.mem_write(0x1959, struct.pack("<I", 5 * 32))
        # Panel slots: (active byte, mode byte)
        self.cpu.mem_write(0x1986, bytes([1 if slot0_mode else 0]))
        self.cpu.mem_write(0x198A, bytes([slot0_mode]))
        self.cpu.mem_write(0x1992, bytes([1 if slot2_mode else 0]))
        self.cpu.mem_write(0x1996, bytes([slot2_mode]))
        self.cpu.mem_write(0x199E, bytes([1 if slot3_mode else 0]))
        self.cpu.mem_write(0x19A2, bytes([slot3_mode]))
        self.cpu.mem_write(0x19AA, bytes([1 if slot4_mode else 0]))
        self.cpu.mem_write(0x19AE, bytes([slot4_mode]))
        self.cpu.mem_write(STACK, struct.pack("<I", STOP))
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(FL, 2)
        self.cpu.emu_start(CODE + 0x4C46, STOP, count=500)
        branch, order = self.dispatched[0] if self.dispatched else ("none", 0)
        return {"branch": branch, "order": f"{order:02X}"}


def build_data(game: Path) -> dict[str, Any]:
    h = ClickHarness(game)

    class_cases = []
    for label, flags, owner, war_mask in (
        ("свой юнит", 0x00008, 0, 0),
        ("мирный чужой юнит", 0x00008, 1, 0),
        ("вражеский юнит", 0x00008, 3, 1 << 3),
        ("своё здание", 0x10008, 0, 0),
        ("мирное чужое здание", 0x10008, 1, 0),
        ("вражеское здание", 0x10008, 3, 1 << 3),
        ("шахта (ничья/мирная)", 0x10459, 4, 0),
        ("вражеская шахта", 0x10459, 3, 1 << 3),
        ("предмет (флаг 8000h)", 0x08000, 4, 0),
        ("невыделяемый объект (4)", 0x00004, 3, 1 << 3),
    ):
        cls_val = h.eval_class(flags, owner, 0, 0xFF, war_mask)
        class_cases.append(
            {"label": label, "flags40": f"{flags:05X}", "owner": owner, "war": bool(war_mask), "class_0d": f"{cls_val:02X}"}
        )

    vis_cases = [
        {"label": "предмет на земле (8000h), чужой", "flags40": "08000", "owner": 4, "vis": 1, "al": h.eval_6845(0x8000, 4, 0, 1, 0)},
        {"label": "скрытая чужая яма (+20=0)", "flags40": "00008", "owner": 3, "vis": 0, "al": h.eval_6845(0x0008, 3, 0, 0, 0)},
        {"label": "видимая чужая яма (+20=1)", "flags40": "00008", "owner": 3, "vis": 1, "al": h.eval_6845(0x0008, 3, 0, 1, 0)},
        {"label": "своя яма (+20=0)", "flags40": "00008", "owner": 0, "vis": 0, "al": h.eval_6845(0x0008, 0, 0, 0, 0)},
    ]

    # Selection profiles (slot0=move, slot2=attack, slot3=4 chop / 6 capture, slot4=8 mine)
    profiles = [
        ("воин", (1, 2, 0, 0)),
        ("рабочий (дровосек/пустой)", (1, 2, 4, 8)),
        ("носильщик", (1, 0, 0, 0)),
        ("осадная машина", (1, 2, 0, 0)),
        ("отряд с захватом (слот 3=6)", (1, 2, 6, 0)),
        ("здание (нет приказов карты)", (0, 0, 0, 0)),
    ]
    targets = [
        ("пустая земля", 0, 0x00000, 0x00, 0),
        ("лес (D101=1)", 0, 0x00000, 0x00, 1),
        ("вражеский юнит", 1, 0x00008, 0x03, 0),
        ("мирный чужой юнит", 1, 0x00008, 0x02, 0),
        ("вражеское здание", 1, 0x10008, 0x13, 0),
        ("мирное здание", 1, 0x10008, 0x12, 0),
        ("шахта (мирная)", 1, 0x10459, 0x12, 0),
        ("шахта (вражеская)", 1, 0x10459, 0x13, 0),
    ]

    matrix = []
    for p_name, (s0, s2, s3, s4) in profiles:
        for t_name, ptr, flags, cls_v, tile in targets:
            res = h.eval_4c46(
                obj_ptr=ptr,
                obj_flags40=flags,
                obj_class=cls_v,
                tile_class=tile,
                slot0_mode=s0,
                slot2_mode=s2,
                slot3_mode=s3,
                slot4_mode=s4,
            )
            matrix.append({"selected": p_name, "target": t_name, **res})

    return {
        "format_version": 1,
        "source": "NORWIND.EXE (Unicorn, real 4607..4652, 6845..6876, 4C46..4D40)",
        "class_0d": class_cases,
        "pointer_6845": vis_cases,
        "right_click_4c46": matrix,
    }


def render_report(data: dict[str, Any]) -> str:
    main_cs = SKIRMISH_MAIN.read_text(encoding="utf-8")
    has_team1_bug = "3 => target is { Team: 1 } && OrderAttack(target)," in main_cs
    has_attack_first = "if (target != null && Battle.Attackable(target)) OrderAttack(target);" in main_cs
    has_stop_and_mine = "private bool StopAndMine(SkirmishActor mine)" in main_cs
    has_mixed_adapter = "private bool Each(Func<bool> order)" in main_cs

    lines = [
        "# Щелчки игрока: порт против `LE:1 4C46` (G92)",
        "",
        "Отчёт сгенерирован командой `python3 tools/player_clicks_audit.py --write`.",
        "Фикстура: `tests/fixtures/player-clicks.json` (проверка: `--check`).",
        "Проверены настоящие `LE:1 4607..4652` (класс `[0D]`), `6845..6876` (видимость для указателя) и `4C46..4D40` (правая кнопка).",
        "",
        "## 1. Класс объекта `[0D]` (`LE:1 4607..4652`) и невидимость `6845`",
        "",
        "| Объект | `DAT[40]` | Владелец | Война? | `[0D]` (Unicorn) |",
        "| --- | :---: | :---: | :---: | :---: |",
    ]
    for c in data["class_0d"]:
        lines.append(f"| {c['label']} | `{c['flags40']}` | {c['owner']} | {'да' if c['war'] else 'нет'} | `{c['class_0d']}` |")

    lines.extend(["", "### Фильтр указателя `LE:1 6845..6876`", "", "| Случай | `DAT[40]` | Владелец | `+20` | Возврат `AL` (0 = не найден) |", "| --- | :---: | :---: | :---: | :---: |"])
    for v in data["pointer_6845"]:
        lines.append(f"| {v['label']} | `{v['flags40']}` | {v['owner']} | {v['vis']} | `{v['al']}` |")

    lines.extend(
        [
            "",
            "## 2. Матрица правой кнопки (`LE:1 4C46`, Unicorn)",
            "",
            "| Выделено | Цель под указателем | Ветка `4C46` | Приказ `[19C0]` | Порт (`SkirmishMain.IssueOrder`) |",
            "| --- | --- | :---: | :---: | --- |",
        ]
    )
    for row in data["right_click_4c46"]:
        port_note = "совпадает"
        if row["target"] in ("вражеское здание", "мирное здание") and row["selected"] == "отряд с захватом (слот 3=6)":
            port_note = "**отличие:** в `IssueOrder` нет ветки `52A6` («Захватить» только через панель)"
        elif row["target"] == "шахта (вражеская)" and row["selected"] == "рабочий (дровосек/пустой)":
            port_note = "**отличие:** `Attackable` идёт **раньше** проверки шахты (`SkirmishMain.cs`)"
        elif row["target"] == "шахта (мирная)" and row["selected"] == "рабочий (дровосек/пустой)":
            port_note = "совпадает; для отряда рабочих добавлен `StopAndMine` (адаптер)"
        elif row["target"] == "мирный чужой юнит" and row["selected"] in ("воин", "осадная машина"):
            port_note = "**отличие:** `Attackable` проверяет войну, а `4E40` разрешает бить любого не-своего"
        elif row["selected"] == "здание (нет приказов карты)":
            port_note = "в порте нет приказов `4C46` для здания"
        lines.append(f"| {row['selected']} | {row['target']} | `{row['branch']}` | `{row['order']}` | {port_note} |")

    lines.extend(
        [
            "",
            "## 3. Пять кнопок панели (`SkirmishMain.ApplyPanelOrder`)",
            "",
            "| Режим панели | Кнопка | Ветка оригинала | Код порта (`ApplyPanelOrder`) | Статус |",
            "| :---: | --- | --- | --- | --- |",
            "| `2` | Идти | `4D50` (`48h`) | `OrderMove(cell)` | совпадает |",
            f"| `3` | Атаковать | `4E40` (`50h`, любой не-свой без флага `0x08`) | `target is {{ Team: 1 }} && OrderAttack(target)` | {'**отличие: жёсткий `Team: 1`**' if has_team1_bug else 'исправлено'} |",
            "| `4` | Рубить | `50F4` (`58h`) | `OrderTimber(cell)` | совпадает |",
            "| `6` | Захватить | `52A6` (`58h` / `1FB9C`, для здания `[0D] & 0x10`) | `SquadCapture` / `OrderCapture` | совпадает |",
            "| `8` | В шахту | `53D3` (`60h`, `DAT[40] & 0xF00 == 0x400`) | `target?.Source.TemplateName == \"Шахта\" && OrderMine(target)` | совпадает |",
            "",
            "## 4. Сводка отличий и польза для игрока",
            "",
            f"1. **Панель «Атаковать» (`PendingOrder == 3`):** {'`target is { Team: 1 }` запрещает атаковать врагов с `Team != 1`' if has_team1_bug else 'исправлено'} (например, орду/нейтралов/чужих по кнопке панели), тогда как `LE:1 4E40` разрешает любую цель, кроме своего отряда и флага `0x08`.",
            f"2. **Правая кнопка по шахте:** {'`Attackable(target)` стоит раньше проверки шахты' if has_attack_first else 'порядок совпадает'}, поэтому по вражеской шахте рабочий пойдёт атаковать, а не добывать (`4CC2` проверяет шахту раньше `4D1A`).",
            "3. **Правая кнопка по зданию при режиме «Захватить»:** в `IssueOrder` ветки `52A6` нет (доступна только через панель `PendingOrder == 6`).",
            f"4. **Отряд рабочих → шахта (`StopAndMine`):** {'адаптер есть' if has_stop_and_mine else 'нет'} — **полезно игроку**: в оригинале `1F653` берёт только бездействующих, и рубящий отряд игнорировал бы клик по шахте.",
            f"5. **Смешанный отряд (`Each(...)`):** {'адаптер есть' if has_mixed_adapter else 'нет'} — **полезно игроку**: позволяет слать рабочих в смешанной рамке рубить/в шахту без расформирования вручную.",
            "",
            "## Что сделать Claude",
            "",
            "1. В `SkirmishMain.ApplyPanelOrder` заменить `target is { Team: 1 }` на проверку по правилу `4E40` (любой не-свой живой объект без флага `0x08`, в т. ч. `Battle.Attackable` или мирный чужой).",
            "2. В `SkirmishMain.IssueOrder` проверить приоритет шахты (`4CC2`) перед атакой (`4D1A`) для выделенных рабочих, если шахта не должна атаковаться правой кнопкой.",
            "3. Оставить `StopAndMine` и `Each` как полезные адаптеры (записав их отличие от `4C46`/`53D3`).",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G92: player clicks vs LE:1 4C46.")
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    data = build_data(args.game)
    rendered_json = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    rendered_doc = render_report(data)

    if args.write:
        OUT_JSON.write_text(rendered_json, encoding="utf-8")
        OUT_DOC.write_text(rendered_doc, encoding="utf-8")
        print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)}")
        return 0

    stale = []
    if not OUT_JSON.exists() or OUT_JSON.read_text(encoding="utf-8") != rendered_json:
        stale.append(str(OUT_JSON.relative_to(ROOT)))
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered_doc:
        stale.append(str(OUT_DOC.relative_to(ROOT)))
    if stale:
        print("stale: " + ", ".join(stale), file=sys.stderr)
        return 1
    print("G92 player-clicks fixture and report are up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
