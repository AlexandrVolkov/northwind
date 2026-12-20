#!/usr/bin/env python3
"""Audit battle_frames.json atlas coverage for every (army, template) appearing in imported scenarios (G4).

Usage:
  python3 tools/atlas_coverage_audit.py          # print markdown report to stdout
  python3 tools/atlas_coverage_audit.py --write  # write docs/atlas-coverage-audit.md
"""

from __future__ import annotations

import argparse
import sys
import json
import re
import struct
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import scenario_load_audit as sla

ROOT = Path(__file__).resolve().parent.parent
ATLAS_JSON_PATH = ROOT / "assets" / "imported" / "battle_frames.json"
TEMPLATES_JSON_PATH = ROOT / "assets" / "imported" / "templates.json"
PREPARE_SCRIPT_PATH = ROOT / "tools" / "prepare_skirmish_frames.py"
REPORT_PATH = ROOT / "docs" / "atlas-coverage-audit.md"

STATUS_DIRECT = "в атласе (свои кадры)"
STATUS_FALLBACK = "только через общий кадр армии (FrameOfArmy / pit 12)"
STATUS_MISSING = "нет в атласе"
STATUS_UNDRAWN = "не рисуется (DAT[40] & 80000h)"


@dataclass(frozen=True)
class TemplateAtlasRow:
    template_file: str
    template_index: int
    template_name: str
    width: int
    height: int
    base_frame: int
    undrawn: bool
    maps_present: tuple[int, ...]
    maps_loaded_g1: tuple[int, ...]
    scenario_frames: tuple[int, ...]
    direct_atlas_frames: int
    missing_direct_scenario_frames: tuple[int, ...]
    missing_any_army_frames: tuple[int, ...]
    status: str

    @property
    def loaded_in_skirmish(self) -> bool:
        return bool(self.maps_loaded_g1)


def audit_atlas_coverage(
    root: Path = ROOT,
    atlas_path: Path | None = None,
    templates_path: Path | None = None,
) -> list[TemplateAtlasRow]:
    if atlas_path is None:
        atlas_path = root / "assets" / "imported" / "battle_frames.json"
    if templates_path is None:
        templates_path = root / "assets" / "imported" / "templates.json"

    bf = json.loads(atlas_path.read_text(encoding="utf-8"))
    templates = json.loads(templates_path.read_text(encoding="utf-8"))["armies"]

    direct_frames: dict[tuple[str, int], set[int]] = defaultdict(set)
    army_frames: dict[str, set[int]] = defaultdict(set)
    for e in bf["frames"]:
        tf = str(e["template_file"])
        ti = int(e["template_index"])
        fr = int(e["frame"])
        direct_frames[(tf, ti)].add(fr)
        army_frames[tf].add(fr)

    audits = sla.audit_all_maps(root)
    pair_maps: dict[tuple[str, int], set[int]] = defaultdict(set)
    pair_loaded_maps: dict[tuple[str, int], set[int]] = defaultdict(set)
    pair_scenario_frames: dict[tuple[str, int], set[int]] = defaultdict(set)
    pair_names: dict[tuple[str, int], str] = {}

    for ma in audits:
        sc = json.loads((root / ma.scenario_path).read_text(encoding="utf-8"))
        for slot in sc["slots"]:
            for obj in slot["objects"]:
                key = (str(obj["template_file"]), int(obj["template_index"]))
                raw = bytes.fromhex(obj["raw_record_hex"])
                pair_scenario_frames[key].add(struct.unpack_from("<H", raw, 1)[0])
        for ao in ma.objects:
            key = (ao.template_file, ao.template_index)
            pair_maps[key].add(ma.map_num)
            pair_names[key] = ao.template_name
            if ao.loaded:
                pair_loaded_maps[key].add(ma.map_num)

    rows: list[TemplateAtlasRow] = []
    for key in sorted(pair_maps):
        tf, ti = key
        t_entry = templates[tf]["templates"][ti]
        t_raw = bytes.fromhex(t_entry["raw_record_hex"])
        flags = struct.unpack_from("<I", t_raw, 0x40)[0] if len(t_raw) >= 0x44 else 0
        base_frame = struct.unpack_from("<H", t_raw, 0x48)[0] if len(t_raw) >= 0x4A else int(t_entry.get("initial_frame", 0))
        undrawn = bool(flags & 0x80000)

        sc_frames = tuple(sorted(pair_scenario_frames[key]))
        dir_set = direct_frames.get(key, set())
        arm_set = army_frames.get(tf, set())
        missing_direct = tuple(f for f in sc_frames if f not in dir_set)
        missing_any = tuple(f for f in sc_frames if f not in arm_set)

        if undrawn:
            status = STATUS_UNDRAWN
        elif dir_set and not missing_direct:
            status = STATUS_DIRECT
        elif not missing_any:
            status = STATUS_FALLBACK
        else:
            status = STATUS_MISSING

        rows.append(
            TemplateAtlasRow(
                template_file=tf,
                template_index=ti,
                template_name=pair_names[key],
                width=int(t_entry["width"]),
                height=int(t_entry["height"]),
                base_frame=base_frame,
                undrawn=undrawn,
                maps_present=tuple(sorted(pair_maps[key])),
                maps_loaded_g1=tuple(sorted(pair_loaded_maps[key])),
                scenario_frames=sc_frames,
                direct_atlas_frames=len(dir_set),
                missing_direct_scenario_frames=missing_direct,
                missing_any_army_frames=missing_any,
                status=status,
            )
        )
    return rows


def render_markdown(rows: list[TemplateAtlasRow]) -> str:
    direct = [r for r in rows if r.status == STATUS_DIRECT]
    fallback = [r for r in rows if r.status == STATUS_FALLBACK]
    missing_visible = [r for r in rows if r.status == STATUS_MISSING]
    undrawn = [r for r in rows if r.status == STATUS_UNDRAWN]

    loaded_missing_visible = [r for r in missing_visible if r.loaded_in_skirmish]
    loaded_fallback = [r for r in fallback if r.loaded_in_skirmish]
    loaded_undrawn = [r for r in undrawn if r.loaded_in_skirmish]
    unloaded_missing_visible = [r for r in missing_visible if not r.loaded_in_skirmish]

    def _fmt_maps(ms: tuple[int, ...]) -> str:
        return ", ".join(f"{m:02d}" for m in ms) if ms else "—"

    def _fmt_frames(fs: tuple[int, ...]) -> str:
        return ", ".join(f"{f} (`0x{f:x}`)" for f in fs) if fs else "—"

    lines: list[str] = [
        "# Аудит покрытия атласа кадров (G4)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/atlas_coverage_audit.py --write`.",
        "Источники: `assets/imported/battle_frames.json`, `assets/imported/templates.json`, сценарии всех 12 импортированных карт (правила загрузки — `tools/scenario_load_audit.py`, G1), сборщик атласа `tools/prepare_skirmish_frames.py`, поиск кадра при отрисовке `scripts/SkirmishMain.cs:920,1155,1182-1183`.",
        "",
        "## Итог",
        "",
        f"- Уникальных пар `(армия, шаблон)` в сценариях 12 карт: **{len(rows)}**",
        f"  - `{STATUS_DIRECT}`: **{len(direct)}**",
        f"  - `{STATUS_FALLBACK}`: **{len(fallback)}** (своих записей в атласе нет, но кадр находится по номеру в той же армии)",
        f"  - `{STATUS_MISSING}` (видимые шаблоны без кадра в атласе): **{len(missing_visible)}**",
        f"    - **загружаются схваткой (по G1)**: **{len(loaded_missing_visible)}** *(рисуются кругом/заглушкой)*",
        f"    - не загружаются схваткой (по G1): **{len(unloaded_missing_visible)}**",
        f"  - `{STATUS_UNDRAWN}`: **{len(undrawn)}** (из них загружаются схваткой: {len(loaded_undrawn)})",
        "",
        "## Загружаются схваткой (G1), но видимых кадров нет в атласе",
        "",
    ]
    if not loaded_missing_visible:
        lines.append("Таких шаблонов нет.")
    else:
        lines.extend(
            [
                "| Файл армии | Шаблон | Имя | Размер | База (`DAT[48]`) | Кадры в сценариях | Карты (G1) | Причина в `prepare_skirmish_frames.py` |",
                "| --- | ---: | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for r in loaded_missing_visible:
            reason = _reason_in_prepare(r.template_file, r.template_index)
            lines.append(
                f"| `{r.template_file}` | `{r.template_index}` | {r.template_name} | {r.width}×{r.height} | "
                f"{r.base_frame} (`0x{r.base_frame:x}`) | {_fmt_frames(r.scenario_frames)} | {_fmt_maps(r.maps_loaded_g1)} | {reason} |"
            )

    lines.extend(["", "## Не загружаются схваткой (G1) и кадров нет в атласе (видимые)", ""])
    if not unloaded_missing_visible:
        lines.append("Таких шаблонов нет.")
    else:
        lines.extend(
            [
                "| Файл армии | Шаблон | Имя | Размер | База (`DAT[48]`) | Кадры в сценариях | Карты | Причина в `prepare_skirmish_frames.py` |",
                "| --- | ---: | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for r in unloaded_missing_visible:
            reason = _reason_in_prepare(r.template_file, r.template_index)
            lines.append(
                f"| `{r.template_file}` | `{r.template_index}` | {r.template_name} | {r.width}×{r.height} | "
                f"{r.base_frame} (`0x{r.base_frame:x}`) | {_fmt_frames(r.scenario_frames)} | {_fmt_maps(r.maps_present)} | {reason} |"
            )

    lines.extend(["", "## Загружаются схваткой (G1) без своих записей — работают через `FrameOfArmy` / шаблон 12", ""])
    if not loaded_fallback:
        lines.append("Таких шаблонов нет.")
    else:
        lines.extend(
            [
                "| Файл армии | Шаблон | Имя | Размер | База (`DAT[48]`) | Кадры в сценариях | Карты (G1) |",
                "| --- | ---: | --- | --- | --- | --- | --- |",
            ]
        )
        for r in loaded_fallback:
            lines.append(
                f"| `{r.template_file}` | `{r.template_index}` | {r.template_name} | {r.width}×{r.height} | "
                f"{r.base_frame} (`0x{r.base_frame:x}`) | {_fmt_frames(r.scenario_frames)} | {_fmt_maps(r.maps_loaded_g1)} |"
            )

    lines.extend(
        [
            "",
            "## Полная таблица всех 79 пар `(армия, шаблон)` из сценариев",
            "",
            "| Файл армии | Шаблон | Имя | Размер | Своих кадров в атласе | Кадры сценариев | Карты | Загружается (G1) | Статус |",
            "| --- | ---: | --- | --- | ---: | --- | --- | --- | --- |",
        ]
    )
    for r in rows:
        loaded_str = f"да ({_fmt_maps(r.maps_loaded_g1)})" if r.loaded_in_skirmish else "нет"
        lines.append(
            f"| `{r.template_file}` | `{r.template_index}` | {r.template_name} | {r.width}×{r.height} | "
            f"{r.direct_atlas_frames} | {_fmt_frames(r.scenario_frames)} | {_fmt_maps(r.maps_present)} | {loaded_str} | {r.status} |"
        )

    lines.append("")
    return "\n".join(lines)


def _reason_in_prepare(template_file: str, template_index: int) -> str:
    if template_file == "ARMY__01.DAT" and template_index == 15:
        return "`prepare_skirmish_frames.py:73` перечисляет `[0,1,5,7,12,19,18]` — рабочие орды (`15`..`17`) не добавлены"
    if template_file == "ARMY__01.DAT" and template_index == 20:
        return "`prepare_skirmish_frames.py:72-73` упоминает `20 shackled` в комментарии, но `20` пропущен в списке `[0,1,5,7,12,19,18]`"
    if template_file == "ARMY__03.DAT" and template_index in (10, 11):
        return "`prepare_skirmish_frames.py:88-92` читает только `scenario.json` карты 1 (где есть только сундук 9), а 10/11 не добавлены явно"
    return "шаблон не добавлен в `prepare_skirmish_frames.py`"


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit battle_frames.json atlas coverage across imported maps.")
    parser.add_argument("--write", action="store_true", help="Write report to docs/atlas-coverage-audit.md")
    parser.add_argument("--check", action="store_true", help="Verify docs/atlas-coverage-audit.md matches byte-for-byte")
    args = parser.parse_args()

    rows = audit_atlas_coverage(ROOT)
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
