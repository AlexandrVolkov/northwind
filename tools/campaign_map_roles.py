#!/usr/bin/env python3
"""G69: build extended port-ready data/campaign_map_roles.json from data/campaign_roles.json,
all 12 assets/imported/**/scenario.json files, and GAME.EPI (without modifying Codex's campaign_roles.json)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ROLES_SRC = ROOT / "data" / "campaign_roles.json"
GAME_EPI = ROOT / "assets" / "imported" / "campaign" / "game_epi.json"
OUT_JSON = ROOT / "data" / "campaign_map_roles.json"
OUT_DOC = ROOT / "docs" / "campaign-map-roles.md"

SCENARIO_FILES: dict[int, Path] = {
    1: ROOT / "assets" / "imported" / "scenario.json",
    **{n: ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json" for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)},
}

ROLE_LABELS: dict[int, str] = {
    0: "человек",
    1: "поселение",
    2: "маг",
    4: "орда",
    6: "звери",
    7: "поселение/герой-1",
    8: "поселение/герой-2",
}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _effective_character(slot: int, scenario_character: int, player: int) -> int:
    """Mirror OriginalCampaignRoles.Character(slot, scenarioCharacter, player)."""
    return 0 if slot == player else scenario_character


def _role_kind(effective_char: int, dat: str) -> str:
    if effective_char == 0:
        return "человек"
    if effective_char == 6:
        return "звери"
    if effective_char == 2:
        return "маг"
    if effective_char == 4 or dat == "ARMY__01.DAT":
        return "орда"
    return "поселение"


def _scenario_slot_objects(map_num: int) -> dict[int, list[dict[str, Any]]]:
    scen = _load_json(SCENARIO_FILES[map_num])
    out: dict[int, list[dict[str, Any]]] = {}
    for s in scen.get("slots", []):
        idx = int(s.get("slot_index", s.get("slot", -1)))
        out[idx] = list(s.get("objects", []))
    return out


def build_payload() -> dict[str, Any]:
    raw_roles = _load_json(ROLES_SRC)
    epi = _load_json(GAME_EPI)
    heroes = [
        {"player_slot": i, "name": p["name"], "start_place": p["place"], "start_map": int(epi["maps"][p["place"][1]][p["place"][0]])}
        for i, p in enumerate(epi["participants"])
    ]

    maps_out: list[dict[str, Any]] = []
    for entry in raw_roles["scenarios"]:
        m = int(entry["map"])
        objs_by_slot = _scenario_slot_objects(m)
        slots_info: list[dict[str, Any]] = []
        castles_by_slot: dict[str, list[dict[str, int]]] = {}
        ai_settlements_base: list[int] = []
        horde_slots: list[int] = []
        beast_slots: list[int] = []
        mage_slots: list[int] = []

        for p in entry["participants"]:
            slot = int(p["slot"])
            ch = int(p["character"])
            dat = p["dat"]
            objs = objs_by_slot.get(slot, [])
            castles = [
                {"x": int(o["raw_x"]) >> 5, "y": int(o["raw_y"]) >> 5}
                for o in objs
                if o.get("template_file") == "ARMY__02.DAT" and o.get("template_name") == "Замок"
            ]
            if castles:
                castles_by_slot[str(slot)] = castles
            has_army02 = any(o.get("template_file") == "ARMY__02.DAT" for o in objs)
            has_camp = any(o.get("template_file") == "ARMY__00.DAT" and int(o.get("template_index", -1)) == 0 for o in objs)
            kind = _role_kind(ch, dat)
            if kind == "звери":
                beast_slots.append(slot)
            elif kind == "маг":
                mage_slots.append(slot)
            elif kind == "орда":
                horde_slots.append(slot)
            elif has_army02 and slot not in (0, 1, 2):
                ai_settlements_base.append(slot)

            slots_info.append(
                {
                    "slot": slot,
                    "name": p["name"],
                    "scn_character": ch,
                    "role_label": ROLE_LABELS.get(ch, f"код-{ch}"),
                    "kind": kind,
                    "dat": dat,
                    "object_count": len(objs),
                    "has_army02": has_army02,
                    "has_camp": has_camp,
                    "castles": castles,
                    "war_mask": int(p["war_mask"]),
                    "enemies": list(p["enemies"]),
                }
            )

        by_hero: dict[str, Any] = {}
        for h in heroes:
            ps = h["player_slot"]
            hero_ai = [
                s["slot"]
                for s in slots_info
                if s["slot"] != ps
                and _role_kind(_effective_character(s["slot"], s["scn_character"], ps), s["dat"]) == "поселение"
                and s["has_army02"]
            ]
            by_hero[str(ps)] = {
                "hero": h["name"],
                "player_slot_1972": ps,
                "player_effective_character": _effective_character(ps, next(x["scn_character"] for x in slots_info if x["slot"] == ps), ps),
                "ai_settlement_slots": hero_ai,
                "horde_slots": [s["slot"] for s in slots_info if s["slot"] != ps and s["kind"] == "орда"],
                "mage_slots": mage_slots,
                "beast_slots": beast_slots,
                "player_has_start_objects": next(x["object_count"] for x in slots_info if x["slot"] == ps) > 0,
                "castles": {str(sl): castles_by_slot[str(sl)] for sl in hero_ai if str(sl) in castles_by_slot},
            }

        maps_out.append(
            {
                "map": m,
                "file": entry["file"],
                "sha256": entry["sha256"],
                "slot_count": len(slots_info),
                "beast_slots": beast_slots,
                "mage_slots": mage_slots,
                "horde_slots": horde_slots,
                "ai_settlement_slots_base": ai_settlements_base,
                "castles": castles_by_slot,
                "slots": slots_info,
                "by_hero": by_hero,
            }
        )

    return {
        "format_version": 1,
        "source_roles": "data/campaign_roles.json",
        "source_episode": "assets/imported/campaign/game_epi.json",
        "heroes": heroes,
        "maps": maps_out,
    }


def render_doc(payload: dict[str, Any]) -> str:
    lines = [
        "# Роли участников и замки по 12 картам (G69)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_map_roles.py --write`.",
        "Машиночитаемый файл для порта: [campaign_map_roles.json](../data/campaign_map_roles.json).",
        "Исходный файл Codex [campaign_roles.json](../data/campaign_roles.json) используется **только на чтение**.",
        "",
        "## Итог",
        "",
        f"- Проверено карт: **{len(payload['maps'])}** (1–10, 21, 22).",
        "- Герои `GAME.EPI`: " + ", ".join(f"**{h['name']}** (слот `{h['player_slot']}`, старт `{h['start_place']}` → к.{h['start_map']})" for h in payload["heroes"]) + ".",
        "- Карта **5** имеет **9** участников (два мага `s6 Магус`, `s7 Кевин`, звери в `s8`).",
        "- Слот **4 (`Теймур`)** имеет `character = 1` (не `4`!) на картах `3, 7, 8, 9, 10`, хотя его армия — `ARMY__01.DAT`.",
        "- На карте **10** нет ни одного поселения `ARMY__02` и ни одного замка (только `s6 Дракон`, 36 объектов).",
        "",
        "## Сводная таблица по картам",
        "",
        "| Карта | Слотов | Поселения ИИ (`ARMY__02`) | Замки `(x, y)` | Орда (`ARMY__01`) | Маги (`char=2`) | Звери (`char=6`) | Олег (s0) AI | Игорь (s1) AI | Эйрик (s2) AI |",
        "| ---: | ---: | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for m in payload["maps"]:
        castles = "; ".join(f"s{sl}: " + ",".join(f"({c['x']},{c['y']})" for c in cl) for sl, cl in m["castles"].items()) or "—"
        ai_base = ", ".join(f"s{x}" for x in m["ai_settlement_slots_base"]) or "—"
        horde = ", ".join(f"s{x}" for x in m["horde_slots"]) or "—"
        mages = ", ".join(f"s{x}" for x in m["mage_slots"]) or "—"
        beasts = ", ".join(f"s{x}" for x in m["beast_slots"]) or "—"
        h0 = ",".join(f"s{x}" for x in m["by_hero"]["0"]["ai_settlement_slots"]) or "—"
        h1 = ",".join(f"s{x}" for x in m["by_hero"]["1"]["ai_settlement_slots"]) or "—"
        h2 = ",".join(f"s{x}" for x in m["by_hero"]["2"]["ai_settlement_slots"]) or "—"
        lines.append(f"| {m['map']:02d} | {m['slot_count']} | {ai_base} | {castles} | {horde} | {mages} | {beasts} | {h0} | {h1} | {h2} |")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Заменить жёсткие `EnemySlot=3`/`HordeSlot=4`/`RivalSlot` (B04/B05)** — читать `data/campaign_map_roles.json` в `scripts/SkirmishMain.cs` (`Restart`) и `scripts/Skirmish.cs`: брать `ai_settlement_slots`, `horde_slots`, `mage_slots`, `beast_slots` и координаты замков для выбранного героя `by_hero[player_slot]`. Проверить: загрузка всех 12 карт (вкл. карту 5 с 9 слотами и карту 10 без замков).",
            "2. **Синхронизация с `OriginalCampaignRoles.cs`** — метод `_effective_character` повторяет `OriginalCampaignRoles.Character(slot, scnChar, player)` (`0` для игрока `[1972]`).",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/check G69 data/campaign_map_roles.json.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    payload = build_payload()
    js = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    doc = render_doc(payload)

    if args.write:
        OUT_JSON.write_text(js, encoding="utf-8")
        OUT_DOC.write_text(doc, encoding="utf-8")
        print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)}")
        return 0

    ok = True
    if not OUT_JSON.exists() or OUT_JSON.read_text(encoding="utf-8") != js:
        print(f"{OUT_JSON.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != doc:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if ok:
        print("G69 campaign_map_roles.json and doc are up to date")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
