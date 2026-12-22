#!/usr/bin/env python3
"""G73: audit objects occupying cells in the initial 3-plane occupancy grid across all 12 maps,
checking whether each is in Skirmish.Actors, a separate loader, or an invisible barrier."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "occupancy-barriers.md"

MAP_DATA: list[tuple[int, Path, Path]] = [
    (1, ROOT / "assets" / "imported" / "map.json", ROOT / "assets" / "imported" / "scenario.json"),
    *[
        (n, ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "map.json", ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json")
        for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)
    ],
]

# Templates handled by SceneryTemplates (SkirmishScenery.cs) -> added to Actors
SCENERY_ARMY03 = {1, 4, 5, 7, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21, 24, 25, 26, 27, 29, 30, 33}
SCENERY_ARMY00 = {29}
# Separate non-Actor loaders
PIT_ARMY03 = {12, 31}
ROCKFALL_ONLY_ARMY03 = {2, 34, 36}  # 4,5,7,27,29 are already in SceneryTemplates -> Actors


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _is_fauna_slot(slot: int, slot_count: int) -> bool:
    last = max(8, slot_count) - 1
    return slot in (6, 7) or (last > 7 and slot == last)


def _classify_loader(obj: dict[str, Any], slot: int, slot_count: int, dat_flags: int) -> str:
    tf = obj["template_file"]
    ti = int(obj["template_index"])
    tname = obj.get("template_name", "")
    # Mirrors Skirmish*.cs after #972/#973
    if tf == "ARMY__03.DAT" and ti in (3, 32):
        return "actors:phantom"
    if tf == "ARMY__02.DAT" and slot not in (6, 7) and not (slot_count > 8 and slot == slot_count - 1):
        return "actors:settlement"
    if tf == "ARMY__01.DAT" and slot == 4:
        return "actors:horde"
    if tf == "ARMY__00.DAT" and slot == 4 and tname == "Лагерь":
        return "separate:horde-camp"
    if _is_fauna_slot(slot, slot_count):
        if tf == "ARMY__05.DAT" and ti in (2, 3, 4):
            return "actors:fauna"
        if tf == "ARMY__05.DAT" and ti == 0:
            return "actors:bird"
        if tf == "ARMY__05.DAT" and ti == 1:
            return "separate:bird-gen"
        if tf == "ARMY__03.DAT" and ti in SCENERY_ARMY03:
            return "actors:scenery"
        if tf == "ARMY__00.DAT" and ti in SCENERY_ARMY00:
            return "actors:scenery"
        if tf == "ARMY__01.DAT" and ti in (20, 21):
            return "actors:captive"
        if tf == "ARMY__00.DAT" and ti in (15, 28, 29):
            return "actors:ground-item"
        if tf == "ARMY__00.DAT" and ti == 24:
            return "separate:exit"
        if tf == "ARMY__03.DAT" and ti in PIT_ARMY03:
            return "separate:pit"
        if tf == "ARMY__03.DAT" and ti in ROCKFALL_ONLY_ARMY03:
            return "separate:rockfall"
    if tf == "ARMY__03.DAT" and ti in (0, 22, 23) and slot == 4:
        return "actors:horde-mage"
    if tf == "ARMY__03.DAT" and ti == 8:
        return "actors:raven"
    if tf == "ARMY__03.DAT" and ti == 28:
        return "separate:raven-gen"
    if tf == "ARMY__03.DAT" and ti in PIT_ARMY03 and slot == 4:
        return "separate:pit"
    return "NONE"


def _build_occupancy_grid(
    mdata: dict[str, Any],
    scen: dict[str, Any],
    tpls: dict[str, Any],
) -> tuple[list[int], int, str, list[dict[str, Any]]]:
    w, h = int(mdata["width"]), int(mdata["height"])
    plane_sz = w * h
    grid = [0] * (3 * plane_sz)
    conflicts = 0
    written_objs: list[dict[str, Any]] = []

    for s in scen["slots"]:
        slot_idx = int(s["slot_index"])
        for obj in s["objects"]:
            ref = int(obj["runtime_reference"])
            tf = obj["template_file"]
            ti = int(obj["template_index"])
            tpl = tpls[tf]["templates"][ti]
            cons = tpl["construction"]
            fw, fh = int(cons["footprint_width"]), int(cons["footprint_height"])
            plane = int(obj["raw_layer"]) & 3
            cx = (int(obj["raw_x"]) >> 5) - (fw >> 1)
            cy = (int(obj["raw_y"]) >> 5) - (fh >> 1)
            mode = obj["occupancy_mode"]
            if mode == "overwrite":
                for ry in range(fh):
                    base = plane * plane_sz + (cy + ry) * w + cx
                    for rx in range(fw):
                        grid[base + rx] = ref
            elif mode == "claim_empty":
                for ry in range(fh):
                    base = plane * plane_sz + (cy + ry) * w + cx
                    for rx in range(fw):
                        if grid[base + rx] == 0:
                            grid[base + rx] = ref
                        elif grid[base + rx] != ref:
                            conflicts += 1
            elif mode in ("excluded_common_flag", "deferred_first_update"):
                continue
            else:
                raise ValueError(f"Unknown occupancy_mode: {mode}")

            raw_tpl = bytes.fromhex(tpl["raw_record_hex"])
            dat_flags = struct.unpack_from("<I", raw_tpl, 0x40)[0] if len(raw_tpl) >= 0x44 else 0
            raw_rec = bytes.fromhex(obj["raw_record_hex"])
            flag_14_40 = bool(raw_rec[0x14] & 0x40) if len(raw_rec) > 0x14 else False
            loader = _classify_loader(obj, slot_idx, int(scen["slot_count"]), dat_flags)
            written_objs.append(
                {
                    "slot": slot_idx,
                    "ref": ref,
                    "tf": tf,
                    "ti": ti,
                    "name": obj["template_name"],
                    "cell_x": int(obj["raw_x"]) >> 5,
                    "cell_y": int(obj["raw_y"]) >> 5,
                    "fw": fw,
                    "fh": fh,
                    "plane": plane,
                    "mode": mode,
                    "flag_14_40": flag_14_40,
                    "loader": loader,
                }
            )

    sha = hashlib.sha256(struct.pack(f"<{len(grid)}I", *grid)).hexdigest()
    return grid, conflicts, sha, written_objs


def _shortest_path_blocked(
    mdata: dict[str, Any],
    grid: list[int],
    start: tuple[int, int],
    target_cell: tuple[int, int],
) -> bool:
    """Check if blocking target_cell on ground plane 1 reduces reachability from start to any map border."""
    w, h = int(mdata["width"]), int(mdata["height"])
    props = bytes.fromhex(mdata["segment_properties_hex"])
    cells = mdata["cells"]
    p1 = w * h

    def walkable(x: int, y: int, block: tuple[int, int] | None) -> bool:
        if x < 0 or y < 0 or x >= w or y >= h:
            return False
        if block == (x, y):
            return False
        if (props[(int(cells[y * w + x]) & 0xFFFF) * 8] & 7) == 1:
            return False
        return grid[p1 + y * w + x] == 0

    def reached_edges(block: tuple[int, int] | None) -> set[str]:
        if not walkable(start[0], start[1], block):
            return set()
        q = deque([start])
        seen = {start}
        edges: set[str] = set()
        while q:
            x, y = q.popleft()
            if y == 0:
                edges.add("N")
            if y == h - 1:
                edges.add("S")
            if x == 0:
                edges.add("W")
            if x == w - 1:
                edges.add("E")
            if len(edges) == 4:
                break
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                nx, ny = x + dx, y + dy
                if (nx, ny) not in seen and walkable(nx, ny, block):
                    seen.add((nx, ny))
                    q.append((nx, ny))
        return edges

    base = reached_edges(None)
    after = reached_edges(target_cell)
    return after != base


def analyze_all(override_map1_phantom: bool = False) -> dict[str, Any]:
    tpls = _load_json(ROOT / "assets" / "imported" / "templates.json")["armies"]
    map_summaries: list[dict[str, Any]] = []
    barriers: list[dict[str, Any]] = []
    separate_plane1: list[dict[str, Any]] = []
    deferred_objs: list[dict[str, Any]] = []
    # Also count plane-0 separate loaders (pits, walls)
    separate_plane0_count = 0

    for map_num, map_path, scen_path in MAP_DATA:
        mdata = _load_json(map_path)
        scen = _load_json(scen_path)
        grid, conflicts, sha, written = _build_occupancy_grid(mdata, scen, tpls)
        exp = scen["initial_occupancy"]
        sha_ok = (sha == exp["expected_sha256"]) and (conflicts == int(exp["claim_conflicts"]))

        # Find nearest castle / hero cell for importance ranking
        anchors: list[tuple[int, int]] = []
        for s in scen["slots"]:
            for o in s["objects"]:
                if o["template_file"] == "ARMY__02.DAT" and o["template_name"] in ("Замок", "Предводитель"):
                    anchors.append((int(o["raw_x"]) >> 5, int(o["raw_y"]) >> 5))

        if override_map1_phantom and map_num == 1:
            for w in written:
                if w["tf"] == "ARMY__03.DAT" and w["ti"] == 3:
                    w["loader"] = "NONE"

        present_refs = set(grid)
        present_refs.discard(0)

        m_none = 0
        m_sep = 0
        for w in written:
            if w["flag_14_40"]:
                dist = min((abs(w["cell_x"] - ax) + abs(w["cell_y"] - ay) for ax, ay in anchors), default=999)
                deferred_objs.append({**w, "map": map_num, "dist": dist})
            if w["ref"] not in present_refs:
                continue  # completely overwritten in initial load
            if w["loader"] == "NONE":
                m_none += 1
                dist = min((abs(w["cell_x"] - ax) + abs(w["cell_y"] - ay) for ax, ay in anchors), default=999)
                blocks = _shortest_path_blocked(mdata, grid, anchors[0], (w["cell_x"], w["cell_y"])) if (anchors and w["plane"] == 1) else False
                barriers.append({**w, "map": map_num, "dist": dist, "blocks_edge": blocks})
            elif w["loader"].startswith("separate:"):
                m_sep += 1
                if w["plane"] == 1:
                    dist = min((abs(w["cell_x"] - ax) + abs(w["cell_y"] - ay) for ax, ay in anchors), default=999)
                    separate_plane1.append({**w, "map": map_num, "dist": dist})
                elif w["plane"] == 0:
                    separate_plane0_count += 1

        map_summaries.append(
            {
                "map": map_num,
                "sha_ok": sha_ok,
                "conflicts": conflicts,
                "written": len(written),
                "barriers": m_none,
                "separate": m_sep,
            }
        )

    barriers.sort(key=lambda r: (0 if r["blocks_edge"] else 1, r["dist"], r["map"]))
    return {
        "maps": map_summaries,
        "barriers": barriers,
        "separate_plane1": separate_plane1,
        "separate_plane0_count": separate_plane0_count,
        "deferred_objs": deferred_objs,
        "all_sha_ok": all(m["sha_ok"] for m in map_summaries),
    }


def render_report(data: dict[str, Any]) -> str:
    lines = [
        "# Невидимые преграды: объекты в плане занятости без юнита (G73)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/occupancy_barriers_audit.py --write`.",
        "Повторяет `OriginalOccupancySnapshot.Build` (`scripts/OriginalOccupancyMap.cs`) на всех 12 картах и сверяет",
        "SHA-256 3-плоскостного плана занятости с `scenario.json[\"initial_occupancy\"][\"expected_sha256\"]`.",
        "",
        "## Итог",
        "",
        f"- Сверка SHA-256 начальной занятости на 12 картах: **{'12/12 совпало' if data['all_sha_ok'] else 'РАСХОЖДЕНИЕ'}**.",
        f"- Невидимых преград (в плане занятости, **нет** в `Actors` и **нет** в отдельном загрузчике): **{len(data['barriers'])}**.",
        f"- Объектов отдельных загрузчиков на наземной плоскости (`plane = 1`): **{len(data['separate_plane1'])}**.",
        f"- Объектов отдельных загрузчиков на нижней плоскости (`plane = 0`, ямы): **{data['separate_plane0_count']}** (пешеходам не мешают).",
        f"- Объектов с флагом `+0x14 & 0x40` (единственный во всей кампании — Фантом Олега, исправлен в `#972` через `InitializePhantoms`): **{len(data['deferred_objs'])}**.",
        "",
        "> **Почему раньше возникала преграда `(13, 29)` на карте 1:** Фантом Олега (`ARMY__03:3`, `plane=1`, `+14 = 0xD8`, `+14 & 40h = да`) записывал свой отпечаток в `OriginalOccupancySnapshot.Build`, но до PR `#972` (`InitializePhantoms`) не создавался в `Skirmish.Actors`. После `#972` он является полноценным юнитом (`actors:phantom`).",
        "",
        "## Таблица по важности: преграды без юнита и объекты с `+14 & 40h`",
        "",
        "| Карта | Клетка `(x, y)` | Слой | Объект | `+14 & 40h` | Загрузчик | До замка/героя (Манх.) | Закрыт ли проход к краю? |",
        "| ---: | --- | ---: | --- | :---: | --- | ---: | :---: |",
    ]
    rows = data["barriers"] + [
        {**d, "blocks_edge": False}
        for d in data["deferred_objs"]
        if not any(b["map"] == d["map"] and b["ref"] == d["ref"] for b in data["barriers"])
    ]
    if not rows:
        lines.append("| — | — | — | — | — | — | — | — |")
    for r in rows:
        lines.append(
            f"| {r['map']:02d} | `({r['cell_x']}, {r['cell_y']})` | {r['plane']} | `{r['tf']}:{r['ti']}` ({r['name']}) | "
            f"{'да' if r['flag_14_40'] else 'нет'} | `{r['loader']}` | {r['dist']} | {'**ДА**' if r.get('blocks_edge') else 'нет'} |"
        )

    lines.extend(
        [
            "",
            "## Сводка по 12 картам",
            "",
            "| Карта | SHA-256 плана | Конфликтов `claim_empty` | Объектов в плане | Преград без юнита | В отдельных загрузчиках |",
            "| ---: | :---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for m in data["maps"]:
        lines.append(
            f"| {m['map']:02d} | {'ок' if m['sha_ok'] else '**FAIL**'} | {m['conflicts']} | {m['written']} | {m['barriers']} | {m['separate']} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **После `#972` невидимых преград в начальной занятости 12 карт — 0.** Оставить `python3 tools/occupancy_barriers_audit.py --check` (и `tests/test_occupancy_barriers.py`) как страж от появления новых объектов в `OriginalOccupancySnapshot`, которых не создаёт ни один загрузчик.",
            "2. **Проверять `plane = 0` vs `plane = 1` для новых загрузчиков**: ямы (`ARMY__03:12,31`) сидят на `plane = 0`, поэтому проходу на `plane = 1` не мешают.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G73 occupancy barriers across 12 maps.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    rendered = render_report(analyze_all())
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print("G73 docs/occupancy-barriers.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
