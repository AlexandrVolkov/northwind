#!/usr/bin/env python3
"""Audit sprite anchor formulas in SkirmishMain.cs vs verified OriginalSpriteRenderer / LE:1 (G5).

Usage:
  python3 tools/sprite_anchor_audit.py          # print markdown report to stdout
  python3 tools/sprite_anchor_audit.py --write  # write docs/sprite-anchor-audit.md
"""

from __future__ import annotations

import argparse
import sys
import json
import struct
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import scenario_load_audit as sla

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
ATLAS_PATH = ROOT / "assets" / "imported" / "battle_frames.json"
EFFECT_TYPES_PATH = ROOT / "data" / "original_effect_types.json"
REPORT_PATH = ROOT / "docs" / "sprite-anchor-audit.md"


@dataclass(frozen=True)
class CategoryAnchorSpec:
    category: str
    port_source: str
    port_formula: str
    orig_source: str
    orig_formula: str
    delta_formula: str
    z_handling: str


CATEGORY_SPECS: tuple[CategoryAnchorSpec, ...] = (
    CategoryAnchorSpec(
        category="Юниты (`!Structure`, не дракон, в т.ч. птицы/вороны)",
        port_source="scripts/SkirmishMain.cs:1196,1198 (`DrawActor`)",
        port_formula="`left = X - W/2f`, `top = Y - (H - 16) - GateLift`",
        orig_source="LE:1 `1D4EA..1D52D` (`1D3A4`), `OriginalSpriteRenderer.cs:164`",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - OBE[+0Ch]`",
        delta_formula="`ΔX = (W>>1) - W/2f` (0 или -0.5), `ΔY = 16 - (H - (H>>1)) + Z` (при `Z=0`, чётном `H`: `16 - H/2`; для 62×62: **-15 px**)",
        z_handling="Порт **игнорирует `OBE[+0Ch]`** (например, высота полёта птиц/воронов).",
    ),
    CategoryAnchorSpec(
        category="Здания (`Structure`: `DAT[40] & 8 != 0`, кроме ворот 02:14)",
        port_source="scripts/SkirmishMain.cs:1158,1196,1198 (`DrawActor`)",
        port_formula="`left = X - W/2f`, `top = Y - (H - (DAT[4]*16 + 16))`",
        orig_source="LE:1 `1D4EA..1D52D` (`1D3A4`), `OriginalSpriteRenderer.cs:164`",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - OBE[+0Ch]`",
        delta_formula="`ΔX = (W>>1) - W/2f`, `ΔY = DAT[4]*16 + 16 - (H - (H>>1)) + Z` (замок 128×127, казарма/ферма/лесопилка/завод/лаборатория 128×95, башня 64×95, шахта 96×95: **0 px**; забор/мост/конюшня/церковь: **+1 px**; мельница 96×120: **+4 px**)",
        z_handling="Порт игнорирует `OBE[+0Ch]` (для большинства зданий `Z = 0`).",
    ),
    CategoryAnchorSpec(
        category="Ворота (`ARMY__02:14` и `ARMY__01:11`)",
        port_source="scripts/SkirmishMain.cs:1196,1198; `scripts/SkirmishGates.cs:16` (`GateLift`)",
        port_formula="`ARMY__02:14`: `top = Y - (H - (DAT[4]*16 + 16)) - OBE[+22h]`; `ARMY__01:11`: без `- OBE[+22h]`",
        orig_source="LE:1 `1D4EA..1D52D` (`1D3A4`); `D5B1`/`D61D` меняют `+0Ch` и `+22h` синхронно",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - OBE[+0Ch]`",
        delta_formula="`ARMY__02:14` (74×56, `DAT[4]=1`): `32 - 28 =` **+4 px** при `Z=0` (в сценариях карт 3,5,6,8 `OBE[+0Ch] = 10`!); `ARMY__01:11` дополнительно не поднимается на `OBE[+0Ch]`",
        z_handling="`GateLift` привязан к `Index02 == 14` и `+22h` вместо общего `OBE[+0Ch]`.",
    ),
    CategoryAnchorSpec(
        category="Декорации `ARMY__03` (отшельники, кувшины, сундуки, рукописи, лицо, стена, ёлка)",
        port_source="scripts/SkirmishMain.cs:1196,1198 (`DrawActor`)",
        port_formula="По `actor.Structure` (`DAT[40] & 8`): `!Structure` → `Y - (H - 16)`; `Structure` → `Y - (H - (DAT[4]*16 + 16))`",
        orig_source="LE:1 `1D4EA..1D52D` (`1D3A4`), `OriginalSpriteRenderer.cs:164`",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - OBE[+0Ch]`",
        delta_formula="Кувшины/рукописи 32×32 (`Structure`, `DAT[4]=1`): **+16 px**; сундуки 46×46 (`Structure`): **+9 px**; лицо 32×64 и стена 64×64 (`DAT[4]=2`): **+16 px**; ёлка 128×128 (`DAT[4]=2`): **-16 px**; вороны 50×48 (`!Structure`): **-8 px**; отшельники 62×62 (`!Structure`): **-15 px**",
        z_handling="Порт игнорирует `OBE[+0Ch]`.",
    ),
    CategoryAnchorSpec(
        category="Дракон (`ARMY__03:27`)",
        port_source="scripts/SkirmishMain.cs:1188-1193 (`DrawActor`)",
        port_formula="`left = X - W/2f`, `top = Y - H/2f` (200×230)",
        orig_source="LE:1 `1D4EA..1D52D` (`1D3A4`), `OriginalSpriteRenderer.cs:164`",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - OBE[+0Ch]`",
        delta_formula="`ΔX = 0`, `ΔY = 0` (при `Z = 0`)",
        z_handling="Порт игнорирует `OBE[+0Ch]` (у дракона `Z = 0`).",
    ),
    CategoryAnchorSpec(
        category="Ямы-ловушки (`ARMY__03:12, 31`)",
        port_source="scripts/SkirmishMain.cs:916-922 (`DrawBody`)",
        port_formula="`left = X - W/2f`, `top = Y - H/2f` (64×64)",
        orig_source="LE:1 `1D4EA..1D52D` (`1D3A4`), `OriginalSpriteRenderer.cs:164`",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - OBE[+0Ch]`",
        delta_formula="`ΔX = 0`, `ΔY = 0` (при `Z = 0`)",
        z_handling="Порт игнорирует `OBE[+0Ch]` (у ям `Z = 0`).",
    ),
    CategoryAnchorSpec(
        category="Эффекты пула: искры (`Sparks`), обломки (`Fragments`), камни обвала (`Rocks`), остатки кувшина, эффекты дракона",
        port_source="scripts/SkirmishMain.cs:909-911,1082-1102,1141-1147",
        port_formula="`left = X - W/2f`, `top = Y - H/2f - Z_port` (`Z_port = u16(FX[+10h])/256f` для 9/18h/12h, `0` для остальных)",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`), `OriginalSpriteRenderer.cs:164`",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="`ΔX = 0` (чётные `W`), `ΔY ≈ 0` (субпиксельный сдвиг `-(FX[+10h]/256)` для летящих; без `-FX[+11h]` для искр/остатков/дракона `10h,11h,13h`)",
        z_handling="В оригинале `1D425` берёт только целый старший байт `FX[+11h]`, порт делит `u16(+10h)/256f` (дробь < 1 px) или берёт `0`.",
    ),
    CategoryAnchorSpec(
        category="Эффекты пула: стрелы, камни катапульты, взрывы, дым (`Arrows`, `Stones` 8, 0A..0E, 11, 12, 1D)",
        port_source="scripts/SkirmishMain.cs:1058-1070,1141-1147",
        port_formula="`left = X - W/2f`, `top = Y - H/2f - u16(FX[+10h])/256f - 16`",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`)",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="`ΔX = 0`, `ΔY =` **-16 px** (плюс `-FX[+10h]/256`)",
        z_handling="Порт добавляет лишний сдвиг `-16 px` вверх поверх высоты `+10h`.",
    ),
    CategoryAnchorSpec(
        category="Эффекты пула: языки пламени (`Stones` `ARMY__00.EFF` 13h, 14h, 15h)",
        port_source="scripts/SkirmishMain.cs:1070,1141-1147",
        port_formula="`left = X - W/2f`, `top = Y - H/2f - u16(FX[+10h])/256f - {8, 19, 34}`",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`)",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="`ΔY =` **-8 px** (13h), **-19 px** (14h), **-34 px** (15h)",
        z_handling="Порт вручную приподнимает пламя на `8 / 19 / 34 px`.",
    ),
    CategoryAnchorSpec(
        category="Эффекты пула: пыль груза (`ARMY__02.EFF:1Ah`, 62×62) и пыль ворот (`ARMY__02.EFF:7`, 7×70)",
        port_source="scripts/SkirmishMain.cs:912-915 (`DrawBody`)",
        port_formula="`left = X - W/2f`, `top = Y - (H - 16)`",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`)",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="`ARMY__02.EFF:1Ah` (62×62): **-15 px**; `ARMY__02.EFF:7` (7×70): `ΔX = -0.5 px`, `ΔY =` **-19 px**",
        z_handling="Порт игнорирует `FX[+11h]` и ставит от «ног» (`H - 16`).",
    ),
    CategoryAnchorSpec(
        category="Эффекты пула: разряд мага (`MageFlashes`, `ARMY__03.EFF:0`, 72×72)",
        port_source="scripts/SkirmishMain.cs:1103-1105 (`DrawBody`)",
        port_formula="`left = X - 36`, `top = Y - 52` (`H/2 + 16`)",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`)",
        orig_formula="`left = X - 36`, `top = Y - 36 - FX[+11h]`",
        delta_formula="`ΔX = 0`, `ΔY =` **-16 px** (при `Z = 0`)",
        z_handling="Порт игнорирует `FX[+11h]` и сдвигает на `-16 px` вверх.",
    ),
    CategoryAnchorSpec(
        category="Эффекты пула: трупы (`ARMY__02.EFF:1` / кадр юнита) и кровь (`ARMY__00.EFF:3`)",
        port_source="scripts/SkirmishMain.cs:1039-1057 (`DrawBody`)",
        port_formula="Труп (`army == 2`): `top = Y - (H - 16)`; кровь (`army != 2`): `top = Y - H/2f`",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`)",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="Труп 62×62: `ΔY =` **-15 px**; кровь 32×32: `ΔY = 0` (при `Z = 0`)",
        z_handling="Порт игнорирует `FX[+11h]`.",
    ),
    CategoryAnchorSpec(
        category="Флаги и искры флагов (`ARMY__02.EFF:1Ch,1Dh`, `ARMY__01.EFF:1Dh,1Eh`)",
        port_source="scripts/SkirmishMain.cs:1130-1139 (`DrawFlag`)",
        port_formula="`left = X - W/2f`, `top = Y - H/2f - flag[0x11]`",
        orig_source="LE:1 `1D53F`, `1D59C..1D5C6` (эффекты с `mode & 4`)",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="49×49 (1Ch/1Dh): `ΔX = -0.5 px`, `ΔY = -0.5 px` (float `/2f` против целого `>>1`); 32×32: **0 px**",
        z_handling="Совпадает с оригиналом (`flag[0x11]`).",
    ),
    CategoryAnchorSpec(
        category="Руины: падение (`Battle.Ruins`) и руины пула (`Battle.PoolRuins`)",
        port_source="scripts/SkirmishMain.cs:1007-1038 (`DrawBody`, `StructureBottom`)",
        port_formula="`left = X - W/2f`, `top = Y - (H - (DAT[4]*16 + 16))`",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`, типы руин в пуле эффектов)",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="`ΔY = DAT[4]*16 + 16 - (H - (H>>1))` (то же расхождение, что у исходного здания; см. таблицу зданий)",
        z_handling="Порт игнорирует `FX[+11h]` (`Z = 0` для руин).",
    ),
    CategoryAnchorSpec(
        category="Следы шагов (`ARMY__00.EFF:1, 10h, 17h`)",
        port_source="scripts/SkirmishMain.cs:933-934; `scripts/OriginalFootsteps.cs:31-37` (`Anchor`)",
        port_formula="`left = X - W / 2` (int), `top = Y - H / 2 - FX[+11h]` (int)",
        orig_source="LE:1 `1D403..1D428` (`1D3A4`)",
        orig_formula="`left = X - (W >> 1)`, `top = Y - (H >> 1) - FX[+11h]`",
        delta_formula="`ΔX = 0`, `ΔY = 0` (точное целочисленное совпадение)",
        z_handling="Точно соответствует оригиналу (`effect[17]`).",
    ),
)


@dataclass(frozen=True)
class TemplateAnchorRow:
    template_file: str
    template_index: int
    template_name: str
    width: int
    height: int
    footprint_w: int
    footprint_h: int
    is_structure: bool
    undrawn: bool
    port_mode: str
    delta_x: float
    delta_y: float
    maps: tuple[int, ...]
    nonzero_z_values: tuple[int, ...]


def _port_anchor_for_template(
    tf: str,
    ti: int,
    w: int,
    h: int,
    fp_h: int,
    is_structure: bool,
    undrawn: bool,
) -> tuple[str, float, float]:
    """Compute (port_mode, delta_x, delta_y) where delta = port_top_left - orig_top_left at Z=0."""
    orig_dx = -(w >> 1)
    orig_dy = -(h >> 1)

    if undrawn:
        return ("не рисуется (80000h)", 0.0, 0.0)
    if tf == "ARMY__03.DAT" and ti == 27:
        port_dx = -(w / 2.0)
        port_dy = -(h / 2.0)
        return ("центр (дракон, L1188)", port_dx - orig_dx, port_dy - orig_dy)
    if tf == "ARMY__03.DAT" and ti in (12, 31):
        port_dx = -(w / 2.0)
        port_dy = -(h / 2.0)
        return ("центр (яма, L921)", port_dx - orig_dx, port_dy - orig_dy)
    if is_structure:
        port_dx = -(w / 2.0)
        port_dy = -(h - (fp_h * 16 + 16))
        return ("здание (DAT[4]*16+16, L1196)", port_dx - orig_dx, port_dy - orig_dy)
    port_dx = -(w / 2.0)
    port_dy = -(h - 16)
    return ("от ног (+16, L1196)", port_dx - orig_dx, port_dy - orig_dy)


def audit_template_anchors(root: Path = ROOT) -> list[TemplateAnchorRow]:
    templates = json.loads((root / "assets" / "imported" / "templates.json").read_text(encoding="utf-8"))["armies"]
    audits = sla.audit_all_maps(root)

    pair_maps: dict[tuple[str, int], set[int]] = defaultdict(set)
    pair_names: dict[tuple[str, int], str] = {}
    pair_z: dict[tuple[str, int], set[int]] = defaultdict(set)

    for ma in audits:
        sc = json.loads((root / ma.scenario_path).read_text(encoding="utf-8"))
        for slot in sc["slots"]:
            for obj in slot["objects"]:
                k = (str(obj["template_file"]), int(obj["template_index"]))
                pair_maps[k].add(ma.map_num)
                pair_names[k] = str(obj["template_name"])
                raw = bytes.fromhex(obj["raw_record_hex"])
                if len(raw) > 0x0C and raw[0x0C] != 0:
                    pair_z[k].add(raw[0x0C])

    rows: list[TemplateAnchorRow] = []
    for key in sorted(pair_maps):
        tf, ti = key
        t = templates[tf]["templates"][ti]
        raw = bytes.fromhex(t["raw_record_hex"])
        w = raw[1] if len(raw) > 2 else int(t["width"])
        h = raw[2] if len(raw) > 2 else int(t["height"])
        fp_w = raw[3] if len(raw) > 4 else int(t["construction"]["footprint_width"])
        fp_h = raw[4] if len(raw) > 4 else int(t["construction"]["footprint_height"])
        flags = struct.unpack_from("<I", raw, 0x40)[0] if len(raw) >= 0x44 else 0
        is_structure = bool(flags & 8)
        undrawn = bool(flags & 0x80000)

        mode, dx, dy = _port_anchor_for_template(tf, ti, w, h, fp_h, is_structure, undrawn)
        rows.append(
            TemplateAnchorRow(
                template_file=tf,
                template_index=ti,
                template_name=pair_names[key],
                width=w,
                height=h,
                footprint_w=fp_w,
                footprint_h=fp_h,
                is_structure=is_structure,
                undrawn=undrawn,
                port_mode=mode,
                delta_x=dx,
                delta_y=dy,
                maps=tuple(sorted(pair_maps[key])),
                nonzero_z_values=tuple(sorted(pair_z.get(key, set()))),
            )
        )
    return rows


def _fmt_delta(v: float) -> str:
    if v == int(v):
        iv = int(v)
        return f"{iv:+d}" if iv != 0 else "0"
    return f"{v:+.1f}"


def render_markdown(rows: list[TemplateAnchorRow]) -> str:
    visible = [r for r in rows if not r.undrawn]
    shifted = [r for r in visible if r.delta_x != 0 or r.delta_y != 0]
    exact = [r for r in visible if r.delta_x == 0 and r.delta_y == 0]
    nonzero_z = [r for r in visible if r.nonzero_z_values]

    lines: list[str] = [
        "# Аудит якорей рисования: порт против оригинала (G5)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/sprite_anchor_audit.py --write`.",
        "Источники: `scripts/OriginalSpriteRenderer.cs`, `docs/sprite-renderer.md`, `scripts/SkirmishMain.cs`, `scripts/OriginalFootsteps.cs`, `scripts/SkirmishGates.cs`, дизассемблер `NORWIND.LE1.asm` (`1D227..1D5C6`, ветка `game-files`), `assets/imported/templates.json` и 12 сценариев импортированных карт.",
        "",
        "## Ключевой вывод по полям DAT/SPR (доказательство из x86)",
        "",
        "В оригинале **ни запись шаблона `DAT`, ни заголовок кадра `SPR` не содержат отдельного поля смещения (anchor offset)**:",
        "",
        "- **Объекты (`LE:1 1D4EA..1D52D`, процедура `1D3A4`)**:",
        "  - `1D505`: `Z = byte [OBE + 0Ch]` (подъём над землёй);",
        "  - `1D508`, `1D511`: `X = dword [OBE + 04h]`, `Y = dword [OBE + 08h]`;",
        "  - `1D51C..1D528`: `W = byte [DAT + 01h]`, `H = byte [DAT + 02h]`, затем `shr dl, 1` и вычитание из `X` и `Y`;",
        "  - `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - Z - (H >> 1)` (`OriginalSpriteRenderer.cs:164`).",
        "  - Поля **`DAT+03` / `DAT+04`** (размер следа в клетках) в `1D3A4` **не читаются** — они используются для занятости, проверки постройки (`AE57`) и рамок выделения (`1DCE4`).",
        "- **Эффекты пула (`LE:1 1D403..1D428` в `1D3A4` и `1D59C..1D5C6` в `1D53F`)**:",
        "  - `X = dword [FX + 07h]`, `Y = dword [FX + 0Ch]`, `Z = byte [FX + 11h]` (целая часть 8.8-высоты `+10h..+11h`);",
        "  - `W = byte [EFF_TYPE + 00h]`, `H = byte [EFF_TYPE + 01h]` из 7-байтовой таблицы типов эффектов в `ARMY__0n.DAT`;",
        "  - `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - (H >> 1) - FX[+11h]`.",
        "- **Почему в порте появилась формула `DAT[4]*16 + 16`**: на снимке замка (`docs/castle-reference.md`) `ARMY__02:2` имеет `W = 128, H = 127, DAT[4] = 3` и наблюдаемый угол `(-64, -63)`. По совпадению `H - (DAT[4]*16 + 16) = 127 - 64 = 63 == 127 >> 1`, но для других зданий и юнитов формула «от ног» даёт вертикальный сдвиг.",
        "",
        "## Итог по шаблонам 12 импортированных карт",
        "",
        f"- Всего пар `(армия, шаблон)` в сценариях: **{len(rows)}** (видимых: **{len(visible)}**, скрытых `DAT[40] & 80000h`: {len(rows) - len(visible)}).",
        f"- Видимых шаблонов **с ненулевым сдвигом (`ΔX ≠ 0` или `ΔY ≠ 0`)**: **{len(shifted)}** из {len(visible)}.",
        f"- Видимых шаблонов с точным совпадением при `Z = 0`: **{len(exact)}**.",
        f"- Видимых шаблонов с ненулевым `OBE[+0Ch]` (`Z`) в стартовых сценариях: **{len(nonzero_z)}**"
        + (
            " ("
            + ", ".join(f"`{r.template_file}:{r.template_index}` Z={list(r.nonzero_z_values)}" for r in nonzero_z)
            + ")"
            if nonzero_z
            else ""
        )
        + ".",
        "",
        "## Сравнение формул по видам объектов",
        "",
        "Знак разницы: `Δ = координата_порта − координата_оригинала` (отрицательный `ΔY` означает, что порт рисует спрайт **выше** оригинала на `|ΔY|` пикселей).",
        "",
        "| Вид объектов | Порт (`SkirmishMain.cs`) | Формула порта | Оригинал (`LE:1`) | Формула оригинала | Разница (px) | Высота `Z` |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in CATEGORY_SPECS:
        lines.append(
            f"| {s.category} | {s.port_source} | {s.port_formula} | {s.orig_source} | {s.orig_formula} | {s.delta_formula} | {s.z_handling} |"
        )

    lines.extend(
        [
            "",
            "## Разница якорей для всех видимых шаблонов импортированных карт (`Z = 0`)",
            "",
            "| Файл армии | Шаблон | Имя | `DAT+01×+02` (W×H) | След `DAT+03×+04` | `Structure` | Режим порта | `ΔX` (px) | `ΔY` (px) | `Z` в SCN | Карты |",
            "| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | --- | --- |",
        ]
    )
    for r in visible:
        z_str = ",".join(str(v) for v in r.nonzero_z_values) if r.nonzero_z_values else "0"
        maps_str = ",".join(f"{m:02d}" for m in r.maps)
        lines.append(
            f"| `{r.template_file}` | `{r.template_index}` | {r.template_name} | {r.width}×{r.height} | "
            f"{r.footprint_w}×{r.footprint_h} | {'да' if r.is_structure else 'нет'} | {r.port_mode} | "
            f"{_fmt_delta(r.delta_x)} | {_fmt_delta(r.delta_y)} | {z_str} | {maps_str} |"
        )

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit sprite anchor differences between SkirmishMain and OriginalSpriteRenderer.")
    parser.add_argument("--write", action="store_true", help="Write report to docs/sprite-anchor-audit.md")
    parser.add_argument("--check", action="store_true", help="Verify docs/sprite-anchor-audit.md matches byte-for-byte")
    args = parser.parse_args()

    rows = audit_template_anchors(ROOT)
    report = render_markdown(rows)
    if args.check:
        actual = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.is_file() else ""
        if actual != report:
            print(f"OUT OF DATE: {REPORT_PATH.relative_to(ROOT)} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {REPORT_PATH.relative_to(ROOT)} is up to date ({len(rows)} templates)")
        return 0
    if args.write:
        REPORT_PATH.write_text(report, encoding="utf-8")
        print(f"Wrote {REPORT_PATH.relative_to(ROOT)} ({len(rows)} templates)")
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
