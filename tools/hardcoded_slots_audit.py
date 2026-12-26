#!/usr/bin/env python3
"""G74 + G141: scan scripts/*.cs for hardcoded participant/slot numbers (3, 4, 6, 7, 8)
and verify each site against all 12 imported scenario.json maps."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "hardcoded-slots.md"
OUT_FIXTURE = ROOT / "tests" / "fixtures" / "hardcoded-slots.json"

CHAR_LABELS: dict[int, str] = {
    0: "игрок",
    1: "поселение",
    2: "маг/нейтрал",
    4: "орда",
    6: "звери",
    7: "герой-1",
    8: "герой-2",
}


def scenario_paths(root: Path = ROOT) -> list[tuple[int, Path]]:
    """Return sorted (map_number, path) pairs for all imported scenario.json files."""
    out: list[tuple[int, Path]] = []
    map1 = root / "assets" / "imported" / "scenario.json"
    if map1.exists():
        out.append((1, map1))
    maps_dir = root / "assets" / "imported" / "maps"
    if maps_dir.exists():
        for p in sorted(maps_dir.glob("*/scenario.json")):
            if p.parent.name.isdigit():
                out.append((int(p.parent.name), p))
    out.sort(key=lambda pair: pair[0])
    return out


def load_scenarios(root: Path = ROOT) -> list[dict[str, Any]]:
    """Load all 12 scenario.json files and decode every participant slot."""
    maps: list[dict[str, Any]] = []
    for map_num, path in scenario_paths(root):
        raw_bytes = path.read_bytes()
        sha = hashlib.sha256(raw_bytes).hexdigest()
        data = json.loads(raw_bytes.decode("utf-8"))
        slot_count = int(data["slot_count"])
        slots: list[dict[str, Any]] = []
        for s in sorted(data["slots"], key=lambda x: int(x["slot_index"])):
            rec = bytes.fromhex(s["raw_record_hex"])
            ch = rec[0x13] if len(rec) > 0x13 else -1
            name = (
                rec[0x25:0x39]
                .split(b"\xff")[0]
                .split(b"\x00")[0]
                .decode("cp866", errors="replace")
                .strip()
            )
            war_mask = int.from_bytes(rec[0x0F:0x13], "little") if len(rec) >= 0x13 else 0
            objs = s.get("objects", [])
            armies = sorted({o["template_file"] for o in objs})
            has_army02 = "ARMY__02.DAT" in armies
            has_castle = any(
                o["template_file"] in ("ARMY__01.DAT", "ARMY__02.DAT")
                and int(o["template_index"]) == 2
                for o in objs
            )
            has_raven = any(
                o["template_file"] == "ARMY__03.DAT" and int(o["template_index"]) == 8
                for o in objs
            )
            slots.append(
                {
                    "slot": int(s["slot_index"]),
                    "name": name,
                    "scn_character": ch,
                    "role": CHAR_LABELS.get(ch, f"ch={ch}"),
                    "object_count": len(objs),
                    "armies": armies,
                    "has_army02": has_army02,
                    "has_castle": has_castle,
                    "has_raven": has_raven,
                    "war_mask": war_mask,
                }
            )
        maps.append(
            {
                "map": map_num,
                "path": path.relative_to(root).as_posix(),
                "sha256": sha,
                "slot_count": slot_count,
                "last_slot": slot_count - 1,
                "slots": slots,
            }
        )
    if not maps:
        raise RuntimeError(f"No scenario.json files found under {root}")
    return maps


def _slot_by_index(m: dict[str, Any], idx: int) -> dict[str, Any] | None:
    for s in m["slots"]:
        if s["slot"] == idx:
            return s
    return None


def _slot_brief(s: dict[str, Any] | None) -> str:
    if s is None:
        return "—"
    label = s["name"] or s["role"]
    if s["name"] and s["role"] != s["name"]:
        return f"{s['name']} ({s['role']}, {s['object_count']})"
    return f"{label} ({s['object_count']})"


def evaluate_wrong_maps(check: str, maps: list[dict[str, Any]]) -> dict[str, Any]:
    """Programmatically check a slot assumption against all loaded scenario.json maps."""
    bad_maps: list[int] = []
    details: list[str] = []

    if check == "slot6_triggers_slot7_beasts":
        for m in maps:
            s6 = _slot_by_index(m, 6)
            s7 = _slot_by_index(m, 7)
            last = m["last_slot"]
            if s7 is None or s7["scn_character"] != 6 or last != 7:
                bad_maps.append(m["map"])
                s_last = _slot_by_index(m, last)
                details.append(
                    f"карта {m['map']}: s6={_slot_brief(s6)}, s7={_slot_brief(s7)} (не звери!), звери в s{last}={_slot_brief(s_last)}"
                )
        summary = (
            "; ".join(details)
            + "; кроме того, в оригинале `F000` война со слотом 6 не объявляет войну зверям ни на одной карте (G125)"
            if details
            else "в оригинале `F000` война со слотом 6 не объявляет войну зверям ни на одной карте (G125)"
        )
        return {"wrong_maps": bad_maps, "summary": summary}

    if check == "owner_mod_8":
        for m in maps:
            if m["slot_count"] > 8:
                bad_maps.append(m["map"])
                s0 = _slot_by_index(m, 0)
                s8 = _slot_by_index(m, 8)
                details.append(
                    f"карта {m['map']} (`[6C6]={m['slot_count']}`): `owner=8` ({_slot_brief(s8)}) сворачивается по `& 7` в `0` ({_slot_brief(s0)})"
                )
        return {
            "wrong_maps": bad_maps,
            "summary": "; ".join(details) if details else "нет карт с `[6C6] > 8`",
        }

    if check == "slot_count_le_8":
        for m in maps:
            if m["slot_count"] > 8:
                bad_maps.append(m["map"])
                s8 = _slot_by_index(m, 8)
                details.append(
                    f"карта {m['map']} (`[6C6]={m['slot_count']}`, `[1971]={m['last_slot']}`: s8={_slot_brief(s8)})"
                )
        return {
            "wrong_maps": bad_maps,
            "summary": "; ".join(details) if details else "нет карт с `[6C6] > 8`",
        }

    if check == "slot6_7_is_fauna":
        for m in maps:
            s6 = _slot_by_index(m, 6)
            s7 = _slot_by_index(m, 7)
            if m["last_slot"] != 7 or (s7 is not None and s7["scn_character"] != 6):
                bad_maps.append(m["map"])
                details.append(
                    f"карта {m['map']}: s6={_slot_brief(s6)}, s7={_slot_brief(s7)} (оба маги `ch=2`), звери в s{m['last_slot']}"
                )
        return {
            "wrong_maps": bad_maps,
            "summary": "; ".join(details)
            + "; на всех картах объединяет магов (`ch=2`) и зверей (`ch=6`) в один признак"
            if details
            else "объединяет магов (`ch=2`) и зверей (`ch=6`)",
        }

    if check == "team4_collapses_neutral_slots":
        for m in maps:
            neutrals = [
                s for s in m["slots"] if s["slot"] >= 6 and s["object_count"] > 0
            ]
            if len(neutrals) >= 2 or any(s["slot"] != m["last_slot"] for s in neutrals):
                bad_maps.append(m["map"])
        m5 = next((m for m in maps if m["slot_count"] > 8), None)
        extra = (
            f"; на карте {m5['map']} в `Team=4` слиты сразу s6 ({_slot_brief(_slot_by_index(m5, 6))}), "
            f"s7 ({_slot_brief(_slot_by_index(m5, 7))}) и s{m5['last_slot']} (звери), а `SlotOfTeam(4)` отдаёт только `{m5['last_slot']}`"
            if m5
            else ""
        )
        return {
            "wrong_maps": bad_maps,
            "summary": f"карты {', '.join(str(x) for x in bad_maps)}: s6 (`ch=2`) и s{maps[0]['last_slot']} (`ch=6`) сливаются в `Team=4`{extra}",
        }

    if check == "bird_nonplayer_is_team4":
        for m in maps:
            non_neutral_birds = [
                s["slot"]
                for s in m["slots"]
                if s["slot"] < 6 and s["has_raven"]
            ]
            if non_neutral_birds:
                bad_maps.append(m["map"])
                names = ", ".join(
                    f"s{idx}={_slot_brief(_slot_by_index(m, idx))}"
                    for idx in non_neutral_birds
                )
                details.append(f"карта {m['map']} ({names})")
        return {
            "wrong_maps": bad_maps,
            "summary": "; ".join(details)
            + " (при игре за другого героя ворон чужого слота < 6 получает `Team=4` вместо `TeamOfSlot(owner)`)"
            if details
            else "нет воронов `ARMY__03:8` в слотах < 6",
        }

    if check == "slot3_is_single_enemy":
        empty_s3: list[int] = []
        multi_ai: list[int] = []
        for m in maps:
            s3 = _slot_by_index(m, 3)
            if s3 is None or s3["object_count"] == 0:
                empty_s3.append(m["map"])
            settlements = [
                s["slot"]
                for s in m["slots"]
                if s["slot"] >= 3 and s["slot"] != 4 and s["has_army02"]
            ]
            if len(settlements) > 1:
                multi_ai.append(m["map"])
        bad_maps = sorted(set(empty_s3 + multi_ai))
        parts: list[str] = []
        if empty_s3:
            parts.append(f"карты {', '.join(map(str, empty_s3))} (`s3` пуст)")
        if multi_ai:
            parts.append(
                f"карты {', '.join(map(str, multi_ai))} (два ИИ-поселения `ARMY__02`: `s3` и `s5`)"
            )
        return {"wrong_maps": bad_maps, "summary": "; ".join(parts) or "нет"}

    if check == "slot4_is_horde":
        empty_s4: list[int] = []
        settled_s4: list[int] = []
        for m in maps:
            s4 = _slot_by_index(m, 4)
            if s4 is None or s4["object_count"] == 0:
                empty_s4.append(m["map"])
            elif s4["scn_character"] == 1:
                settled_s4.append(m["map"])
        bad_maps = sorted(set(empty_s4))
        parts = []
        if empty_s4:
            parts.append(f"карты {', '.join(map(str, empty_s4))} (`s4` пуст)")
        if settled_s4:
            parts.append(
                f"карты {', '.join(map(str, settled_s4))} (`s4` = Теймур с ролью `SCN +13h = 1` поселение, но слот всё равно 4)"
            )
        return {
            "wrong_maps": bad_maps,
            "summary": "; ".join(parts) or "совпадает на всех 12 картах",
        }

    if check == "team1_is_all_enemies":
        no_castle: list[int] = []
        multi: list[int] = []
        for m in maps:
            s3 = _slot_by_index(m, 3)
            if s3 is None or not s3["has_castle"]:
                no_castle.append(m["map"])
            other_castles = [
                s["slot"]
                for s in m["slots"]
                if s["slot"] not in (0, 3) and s["has_castle"]
            ]
            if other_castles:
                multi.append(m["map"])
        bad_maps = sorted(set(no_castle + multi))
        parts = []
        if no_castle:
            parts.append(f"карты {', '.join(map(str, no_castle))} (в `s3` нет замка)")
        if multi:
            parts.append(
                f"карты {', '.join(map(str, multi))} (замки есть и вне `Team=1`)"
            )
        return {"wrong_maps": bad_maps, "summary": "; ".join(parts) or "нет"}

    if check == "wrk_owner6_wall":
        non_mage = [
            m["map"]
            for m in maps
            if (_slot_by_index(m, 6) or {}).get("scn_character") != 2
        ]
        return {
            "wrong_maps": non_mage,
            "summary": "нет: на всех 12 картах `s6` имеет `ch=2` (на карте 5 — Магус); константа `6` стоит в `ARMY__03.WRK 319C/31D0`"
            if not non_mage
            else f"карты {', '.join(map(str, non_mage))}",
        }

    if check == "wrk_owner4_horde":
        non_t = [
            m["map"]
            for m in maps
            if (_slot_by_index(m, 4) or {}).get("scn_character") not in (1, 4)
        ]
        return {
            "wrong_maps": non_t,
            "summary": "нет: на всех 12 картах `s4` — Теймур/Марат (`ARMY__01`); константа `4` стоит в оригинальном WRK (`ARMY__00.WRK 371`, `ARMY__01.WRK F64`)"
            if not non_t
            else f"карты {', '.join(map(str, non_t))}",
        }

    if check == "fog_8bit_original":
        over8 = [m["map"] for m in maps if m["slot_count"] > 8]
        return {
            "wrong_maps": over8,
            "summary": (
                f"карта {', '.join(map(str, over8))}: `s8` (звери) вне 8-битного байта тумана `[18DA]` / маски `+20`, "
                f"но это поведение самого оригинала (`SHL AL, CL` по байту тумана)"
                if over8
                else "нет карт с `[6C6] > 8`"
            ),
        }

    raise ValueError(f"Unknown scenario check: {check}")


# Known rules (G74 + G141): each rule is verified dynamically against scripts/*.cs
# and evaluated programmatically against all 12 scenario.json files.
RULES: list[dict[str, str]] = [
    # --- High-priority active port bugs / slot 6, 7, 8 assumptions (G141) ---
    {
        "id": "S13",
        "priority": "высокая",
        "kind": "порт",
        "file": "scripts/Skirmish.cs",
        "pattern": r"if \(them == 6 && Rules\.Fauna\) _diplomacyRules\.Send\(Diplomacy, 5, 7, me, 7, 0\);",
        "number": "6, 7",
        "assumption": "`DeclareWarByOrder`: война со слотом `6` автоматически шлёт `EDD5(5)` слоту `7`",
        "check": "slot6_triggers_slot7_beasts",
        "replacement": "убрать адаптер (в оригинале `F000` не связывает слот 6 со зверями, G125); если оставлять, слать только в `_lastSlot` при `ch == 6`",
    },
    {
        "id": "S14",
        "priority": "высокая",
        "kind": "порт",
        "file": "scripts/SkirmishMessages.cs",
        "pattern": r"if \(type == 5 && owner == me && other == 6 && Rules\.Fauna\) _diplomacyRules\.Send\(Diplomacy, 5, 7, me, 7, 0\);",
        "number": "6, 7",
        "assumption": "`SendMessage`: объявление войны слоту `6` из окна дипломатии автоматически шлёт `EDD5(5)` слоту `7`",
        "check": "slot6_triggers_slot7_beasts",
        "replacement": "убрать адаптер (оригинал `EDD5`/`F000` не связывает слот 6 со слотом 7, G125) либо брать `_lastSlot`",
    },
    {
        "id": "S15",
        "priority": "высокая",
        "kind": "порт",
        "file": "scripts/SkirmishContainers.cs",
        "pattern": r"public bool Stat5\(int owner\) => battle\.Diplomacy\.Dead\[owner & 7\];",
        "number": "7 (& 7)",
        "assumption": "`Stat5(owner)` маскирует номер участника по `& 7` (только `0..7`)",
        "check": "owner_mod_8",
        "replacement": "`(uint)owner < (uint)battle.Diplomacy.Dead.Length && battle.Diplomacy.Dead[owner]`",
    },
    {
        "id": "S23",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/Skirmish.cs",
        "pattern": r"if \(Rules\.OldWars && them == 6 && Rules\.Fauna\)",
        "number": "6, 7",
        "assumption": "`DeclareWarByOrder`: только журнал старше версии 18 (`SkirmishRules.OldWars`) шлёт войну слоту `7` вслед за слотом `6`",
        "check": "slot6_triggers_slot7_beasts",
        "replacement": "не нужна: старое сохранение повторяется по правилам, с которыми играли; в новой игре связки нет (исправлено 26.12)",
    },
    {
        "id": "S24",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/SkirmishMessages.cs",
        "pattern": r"if \(Rules\.OldWars && type == 5 && owner == me && other == 6 && Rules\.Fauna\)",
        "number": "6, 7",
        "assumption": "`SendMessage`: только журнал старше версии 18 (`SkirmishRules.OldWars`) шлёт войну слоту `7` вслед за слотом `6`",
        "check": "slot6_triggers_slot7_beasts",
        "replacement": "не нужна: старое сохранение повторяется по правилам, с которыми играли; в новой игре связки нет (исправлено 26.12)",
    },
    {
        "id": "S07",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/SkirmishFauna.cs",
        "pattern": r"slot is 6 or 7 \|\|",
        "number": "6, 7",
        "assumption": "`IsFaunaSlot` жёстко включает слоты `6` и `7` вместе с `_lastSlot`",
        "check": "slot6_7_is_fauna",
        "replacement": "разделить по `SCN +13h` (`scn_character == 2` маги, `slot == _lastSlot` / `scn_character == 6` звери)",
    },
    {
        "id": "S16",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/SkirmishFauna.cs",
        "pattern": r"private int _lastSlot = 7;",
        "number": "7",
        "assumption": "начальное значение `_lastSlot = 7` до `InitializeDiplomacy`",
        "check": "slot_count_le_8",
        "replacement": "не ошибка: `Skirmish.InitializeDiplomacy` ставит `_lastSlot = count - 1` раньше `InitializeFauna`",
    },
    {
        "id": "S05",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/Skirmish.cs",
        "pattern": r"public int EnemySlot \{ get; set; \} = 3;",
        "number": "3",
        "assumption": "`EnemySlot` по умолчанию `3`",
        "check": "slot3_is_single_enemy",
        "replacement": "брать активные слоты ИИ из данных сценария (`SCN +13h` + объекты `ARMY__02` / `data/campaign_map_roles.json`)",
    },
    # --- Medium-priority slot / team assumptions ---
    {
        "id": "S17",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/SkirmishRival.cs",
        "pattern": r"s\.SlotIndex is not \(6 or 7\) && !\(last > 7 && s\.SlotIndex == last\)",
        "number": "6, 7, 8 (last > 7)",
        "assumption": "`ScenarioRivalSlot` отбрасывает `6`, `7` и `last` по номеру вместо роли `SCN +13h`",
        "check": "slot6_7_is_fauna",
        "replacement": "проверять роль участника из `SCN +13h` (`raw[0x13] is 1 or 7 or 8`) и `s.SlotIndex != last`",
    },
    {
        "id": "S18",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/Skirmish.cs",
        "pattern": r"public DiplomacyState Diplomacy \{ get; private set; \} = new\(8\);",
        "number": "8",
        "assumption": "начальный размер `Diplomacy` равен `8` до `InitializeDiplomacy`",
        "check": "slot_count_le_8",
        "replacement": "не ошибка: `Skirmish.InitializeDiplomacy` создаёт состояние на число участников карты",
    },
    {
        "id": "S19",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/SkirmishAi.cs",
        "pattern": r"private int _aiSlot = 3;",
        "number": "3",
        "assumption": "начальный `_aiSlot = 3`",
        "check": "slot3_is_single_enemy",
        "replacement": "не ошибка: `_aiSlot` получает `Rules.EnemySlot` при запуске ИИ",
    },
    {
        "id": "S20",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/SkirmishAi.cs",
        "pattern": r"team == 4 && Rules\.Fauna \? _lastSlot",
        "number": "4 (команда ← 6/7/8)",
        "assumption": "`TeamOfSlot`/`SlotOfTeam` сводят слоты `6`, `7` и `_lastSlot` в одну команду `4` (`SlotOfTeam(4)` → `_lastSlot`)",
        "check": "team4_collapses_neutral_slots",
        "replacement": "адресовать владельца напрямую по `Record[3]` без обратной свёртки через `Team = 4`",
    },
    {
        "id": "S21",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/SkirmishBirds.cs",
        "pattern": r"Team = record\[3\] == Rules\.PlayerSlot \? 0 : 4",
        "number": "4 (команда)",
        "assumption": "любая неигровая птица получает `Team = 4`",
        "check": "bird_nonplayer_is_team4",
        "replacement": "`Team = TeamOfSlot(record[3])`",
    },
    {
        "id": "S06",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/SkirmishMain.cs",
        "pattern": r"rules\.HordeSlot = 4;",
        "number": "4",
        "assumption": "`HordeSlot` задан числом `4`",
        "check": "slot4_is_horde",
        "replacement": "выбирать по `ARMY__01.DAT` / `SCN +13h` из сценария (на всех 12 картах это слот `4`, на 10 и 21 он пуст)",
    },
    {
        "id": "S08",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/Skirmish.cs",
        "pattern": r'Actors\.FirstOrDefault\(a => a\.Team == 1 && a\.Source\.TemplateName == "Замок"\)',
        "number": "1 (Team=1 ← s3)",
        "assumption": "`Objective` ищет замок только в `Team == 1`",
        "check": "team1_is_all_enemies",
        "replacement": "ориентироваться на замки из данных сценария (`castles`) и выход карты 10 (`ARMY__00:24`)",
    },
    {
        "id": "S09",
        "priority": "средняя",
        "kind": "порт",
        "file": "scripts/Skirmish.cs",
        "pattern": r"LocalVictory && !Rules\.TestMode.*a\.Team == 1",
        "number": "1 (Team=1 ← s3)",
        "assumption": "проверочная `LocalVictory` учитывает только `Team == 1`",
        "check": "team1_is_all_enemies",
        "replacement": "оставить только для тестовых режимов или проверять все ИИ-поселения (`AiSlots`)",
    },
    # --- Low-priority Team=4 assignments (G74 + G141) ---
    {
        "id": "S10",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/SkirmishCaptives.cs",
        "pattern": r"Team = 4, Scenery = true",
        "number": "4 (команда)",
        "assumption": "сюжетные объекты получают жёсткую команду `4`",
        "check": "team4_collapses_neutral_slots",
        "replacement": "`Team = TeamOfSlot(record[3])` (владелец из `+3` записи сценария)",
    },
    {
        "id": "S11",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/SkirmishFauna.cs",
        "pattern": r"SpecOf\(FaunaFile, template, parameters\), Team = 4",
        "number": "4 (команда)",
        "assumption": "звери получают жёсткую команду `4`",
        "check": "team4_collapses_neutral_slots",
        "replacement": "`Team = TeamOfSlot(slot.SlotIndex)` (или `Record[3]`)",
    },
    {
        "id": "S12",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/SkirmishGroundItems.cs",
        "pattern": r"Team = 4, Scenery = true, PoolRecord = offset",
        "number": "4 (команда)",
        "assumption": "предметы на земле получают жёсткую команду `4`",
        "check": "team4_collapses_neutral_slots",
        "replacement": "`Team = TeamOfSlot(owner)`",
    },
    {
        "id": "S22",
        "priority": "низкая",
        "kind": "порт",
        "file": "scripts/SkirmishScenery.cs",
        "pattern": r"obj\.TemplateIndex is 0 or 22 or 23 \? TeamOfSlot\(record\[3\]\) : 4",
        "number": "4 (команда)",
        "assumption": "декорации (сундуки/кувшины/ловушки) получают `Team = 4`",
        "check": "team4_collapses_neutral_slots",
        "replacement": "`Team = TeamOfSlot(record[3])`",
    },
    # --- Watched closed G74 regressions (must remain absent) ---
    {
        "id": "S01",
        "priority": "высокая",
        "kind": "порт",
        "file": "scripts/SkirmishAi.cs",
        "pattern": r"team == 4 && Rules\.Fauna \? 7",
        "number": "7",
        "assumption": "`SlotOfTeam(4)` возвращает жёсткий слот `7` (закрыто в G74, под наблюдением)",
        "check": "slot_count_le_8",
        "replacement": "`_lastSlot`",
    },
    {
        "id": "S02",
        "priority": "высокая",
        "kind": "порт",
        "file": "scripts/SkirmishCampaign.cs",
        "pattern": r"for \(int slot = 0; slot < 8; slot\+\+\)",
        "number": "8",
        "assumption": "в цикле `CampaignArmyStates` жёстко `8` участников (закрыто в G74, под наблюдением)",
        "check": "slot_count_le_8",
        "replacement": "`for (int slot = 0; slot < _participantCount; slot++)`",
    },
    {
        "id": "S03",
        "priority": "высокая",
        "kind": "порт",
        "file": "scripts/SkirmishCampaign.cs",
        "pattern": r"Team = owner == Rules\.PlayerSlot \? 0 : 1",
        "number": "1",
        "assumption": "любой чужой прибывающий объект получает `Team = 1` (закрыто в G74, под наблюдением)",
        "check": "slot3_is_single_enemy",
        "replacement": "`Team = TeamOfSlot(owner)`",
    },
    {
        "id": "S04",
        "priority": "высокая",
        "kind": "порт",
        "file": "scripts/SkirmishContainers.cs",
        "pattern": r"owner >= 0 && owner < 8",
        "number": "8",
        "assumption": "в `Other(owner)` жёсткий предел `8` участников (закрыто в G74, под наблюдением)",
        "check": "slot_count_le_8",
        "replacement": "`owner < _participantCount`",
    },
    # --- Faithful original constants in Original*.cs (verified against all 12 maps) ---
    {
        "id": "O01",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalObjectScripts.cs",
        "pattern": r"w\.FindObject\(6, parent\[0\], 5, \(byte\)skip\)",
        "number": "6",
        "assumption": "`ARMY__03.WRK 319C/31D0`: снятие стен у владельца `6`",
        "check": "wrk_owner6_wall",
        "replacement": "не менять — константа оригинального WRK",
    },
    {
        "id": "O02",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalObjectScripts.cs",
        "pattern": r"w\.FindObject\(4, 3, template, 0\)",
        "number": "4",
        "assumption": "`ARMY__00.WRK 371`: переключатель снимает `+31` у шаблонов 16h/17h владельца `4`",
        "check": "wrk_owner4_horde",
        "replacement": "не менять — константа оригинального WRK",
    },
    {
        "id": "O03",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalObjectScripts.cs",
        "pattern": r"w\.Create\(r\[0\], 4, 0x13, 1,",
        "number": "4",
        "assumption": "`ARMY__01.WRK F64`: освобождённый воин создаётся с владельцем `4`",
        "check": "wrk_owner4_horde",
        "replacement": "не менять — константа оригинального WRK",
    },
    {
        "id": "O04",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalVisibilityRules.cs",
        "pattern": r"owner >= 8 && \(owner & 31\) >= 8",
        "number": "8",
        "assumption": "`LE:1 813E`: 1-байтовая карта тумана `[18DA]` хранит биты только для `0..7`",
        "check": "fog_8bit_original",
        "replacement": "не менять — 8-битный формат `[18DA]` оригинала",
    },
    {
        "id": "O05",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalVisibilityRules.cs",
        "pattern": r"participant >= 8 && \(participant & 31\) >= 8",
        "number": "8",
        "assumption": "`LE:1 8197`: сброс бита тумана только для `0..7`",
        "check": "fog_8bit_original",
        "replacement": "не менять — 8-битный формат `[18DA]` оригинала",
    },
    {
        "id": "O06",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalFogGraphics.cs",
        "pattern": r"byte bit = participant < 8 \? \(byte\)\(1 << participant\) : \(byte\)0;",
        "number": "8",
        "assumption": "`LE:1 813E`/графика тумана: биты `0..7`",
        "check": "fog_8bit_original",
        "replacement": "не менять — 8-битный формат `[18DA]` оригинала",
    },
    {
        "id": "O07",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalAiSquads.cs",
        "pattern": r"byte visible = \(byte\)\(owner < 8 \? 1 << owner : 0\);",
        "number": "8",
        "assumption": "`LE:1` отряды ИИ: проверка бита видимости `+20` для `0..7`",
        "check": "fog_8bit_original",
        "replacement": "не менять — 8-битная маска `+20` оригинала",
    },
    {
        "id": "O08",
        "priority": "оригинал",
        "kind": "оригинал",
        "file": "scripts/OriginalAiSquads.cs",
        "pattern": r"byte bit = \(byte\)\(participant < 8 \? 1 << participant : 0\);",
        "number": "8",
        "assumption": "`LE:1` туман ИИ: проверка бита `[18DA]` для `0..7`",
        "check": "fog_8bit_original",
        "replacement": "не менять — 8-битный формат `[18DA]` оригинала",
    },
]

PRIORITY_ORDER = {"высокая": 0, "средняя": 1, "низкая": 2, "оригинал": 3}

# Generic catch-all patterns for ANY new hardcoded participant check added to Skirmish*.cs / Campaign*.cs
GENERIC_SLOT_RX = re.compile(
    r"(?:"
    r"\b(?:slot|owner|other|them|participant|SlotIndex)\b\s*(?:==|!=)\s*(?:3|4|6|7|8)\b"
    r"|\b(?:slot|owner|other|them|participant|SlotIndex)\b\s*is\b[^\n;]*\b(?:3|4|6|7|8)\b"
    r"|\b(?:slot|owner|other|them|participant|SlotIndex)\b\s*&\s*7\b"
    r"|\b(?:owner|participant|SlotIndex)\b\s*(?:<|>=)\s*8\b"
    r")"
)

TYPE_DECL_RX = re.compile(
    r"\b(?:class|struct|record|interface)\s+([A-Za-z_][A-Za-z0-9_]*)"
)
MEMBER_DECL_RX = re.compile(
    r"^\s*(?:(?:public|private|internal|protected|static|readonly|override|virtual|sealed|new|unsafe|async|partial|const)\s+)+"
    r"(?:[\w<>,\.\[\]\?\(\)\s]+?)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(|=>|\{|=\s|;)"
)
# Exclude control keywords that look like methods
CONTROL_WORDS = {"if", "for", "foreach", "while", "switch", "catch", "lock", "using", "return", "throw"}


def infer_symbol(lines: list[str], target_lineno: int) -> str:
    """Infer enclosing C# Type.Member symbol for a 1-based line number."""
    type_stack: list[tuple[str, int]] = []
    brace_depth = 0
    current_member = ""
    member_depth = -1

    for idx, raw in enumerate(lines[:target_lineno], 1):
        code = raw.split("//")[0]
        m_type = TYPE_DECL_RX.search(code)
        if m_type and "record struct" not in code and not code.strip().endswith(";"):
            type_stack.append((m_type.group(1), brace_depth))
            current_member = ""
            member_depth = -1

        if idx == target_lineno:
            m_mem = MEMBER_DECL_RX.match(code)
            if m_mem and m_mem.group(1) not in CONTROL_WORDS:
                current_member = m_mem.group(1)
            prefix = ".".join(t for t, _ in type_stack) if type_stack else "Global"
            return f"{prefix}.{current_member}" if current_member else prefix

        m_mem = MEMBER_DECL_RX.match(code)
        if m_mem and m_mem.group(1) not in CONTROL_WORDS:
            if "{" in code or (";" not in code and "=>" not in code):
                current_member = m_mem.group(1)
                member_depth = brace_depth

        opens = code.count("{")
        closes = code.count("}")
        brace_depth += opens - closes
        if closes > 0:
            while type_stack and brace_depth <= type_stack[-1][1]:
                type_stack.pop()
                current_member = ""
                member_depth = -1
            if member_depth >= 0 and brace_depth <= member_depth:
                current_member = ""
                member_depth = -1

    prefix = ".".join(t for t, _ in type_stack) if type_stack else "Global"
    return f"{prefix}.{current_member}" if current_member else prefix


def scan_findings(
    root: Path = ROOT,
    maps: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Scan scripts/*.cs for all known and newly introduced hardcoded participant literals."""
    if maps is None:
        maps = load_scenarios(root) if scenario_paths(root) else []

    findings: list[dict[str, Any]] = []
    matched_lines: set[tuple[str, int]] = set()

    for rule in RULES:
        path = root / rule["file"]
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        rx = re.compile(rule["pattern"])
        for lineno, line in enumerate(lines, 1):
            code = line.split("//")[0]
            if rx.search(code):
                symbol = infer_symbol(lines, lineno)
                eval_res = (
                    evaluate_wrong_maps(rule["check"], maps)
                    if maps
                    else {"wrong_maps": [], "summary": "(нет данных карт)"}
                )
                findings.append(
                    {
                        "id": rule["id"],
                        "priority": rule["priority"],
                        "kind": rule["kind"],
                        "file": rule["file"],
                        "symbol": symbol,
                        "line": lineno,
                        "number": rule["number"],
                        "assumption": rule["assumption"],
                        "wrong_maps": eval_res["wrong_maps"],
                        "wrong_maps_text": eval_res["summary"],
                        "replacement": rule["replacement"],
                        "code": code.strip(),
                    }
                )
                matched_lines.add((rule["file"], lineno))
                break

    # Generic sweep across Skirmish*.cs / Campaign*.cs to catch ANY unclassified numeric participant check
    scripts_dir = root / "scripts"
    extra_idx = 1
    if scripts_dir.exists():
        for p in sorted(scripts_dir.glob("*.cs")):
            if not (p.name.startswith("Skirmish") or p.name.startswith("Campaign")):
                continue
            rel = p.relative_to(root).as_posix()
            lines = p.read_text(encoding="utf-8").splitlines()
            for lineno, raw in enumerate(lines, 1):
                if (rel, lineno) in matched_lines:
                    continue
                code = raw.split("//")[0]
                if not code.strip():
                    continue
                # Skip message-queue slot bounds (Diplomacy.Queue[p, slot], 8 queue entries per participant)
                if "Queue[" in code or "Diplomacy.Queue" in code or "Slot is >= 0 and < 8" in code:
                    continue
                if "slot is >= 0 and < 8" in code:
                    continue
                if "slot < 6" in code or "slot >= 6" in code:
                    continue
                # Skip terrain/direction & 7 masks
                if "TerrainByte" in code or "Map.Cells" in code or "Directions" in code:
                    continue
                m = GENERIC_SLOT_RX.search(code)
                if not m:
                    continue
                nums = sorted(set(re.findall(r"(?<![A-Za-z0-9_xX])(?:3|4|6|7|8)(?![A-Za-z0-9_xX])", m.group(0))))
                symbol = infer_symbol(lines, lineno)
                eval_res = (
                    evaluate_wrong_maps("slot_count_le_8", maps)
                    if maps
                    else {"wrong_maps": [], "summary": "(нет данных карт)"}
                )
                findings.append(
                    {
                        "id": f"U{extra_idx:02}",
                        "priority": "высокая",
                        "kind": "порт",
                        "file": rel,
                        "symbol": symbol,
                        "line": lineno,
                        "number": ", ".join(nums),
                        "assumption": f"неучтённое сравнение участника: `{m.group(0).strip()}`",
                        "wrong_maps": eval_res["wrong_maps"],
                        "wrong_maps_text": eval_res["summary"],
                        "replacement": "заменить на `_lastSlot`, `_participantCount` или поле сценария (`SCN +13h`)",
                        "code": code.strip(),
                    }
                )
                extra_idx += 1

    findings.sort(key=lambda r: (PRIORITY_ORDER[r["priority"]], r["id"]))
    return findings


def build_payload(root: Path = ROOT) -> dict[str, Any]:
    maps = load_scenarios(root)
    findings = scan_findings(root, maps)
    if not findings:
        raise RuntimeError("No hardcoded slot findings discovered — check scanner paths.")
    return {
        "schema_version": 2,
        "task": "G141",
        "map_count": len(maps),
        "maps": [
            {
                "map": m["map"],
                "path": m["path"],
                "sha256": m["sha256"],
                "slot_count": m["slot_count"],
                "last_slot": m["last_slot"],
                "slots_3_4_6_7_8": {
                    str(idx): _slot_by_index(m, idx)
                    for idx in (3, 4, 6, 7, 8)
                },
            }
            for m in maps
        ],
        "findings": [
            {
                "id": f["id"],
                "priority": f["priority"],
                "kind": f["kind"],
                "file": f["file"],
                "symbol": f["symbol"],
                "number": f["number"],
                "assumption": f["assumption"],
                "wrong_maps": f["wrong_maps"],
                "wrong_maps_text": f["wrong_maps_text"],
                "replacement": f["replacement"],
                "code": f["code"],
            }
            for f in findings
        ],
    }


def _check_non_constant_columns(rows: list[list[str]], table_name: str) -> None:
    if not rows:
        raise RuntimeError(f"Table '{table_name}' is empty")
    if len(rows) < 2:
        return
    cols = len(rows[0])
    for c in range(cols):
        vals = {r[c] for r in rows}
        if len(vals) == 1:
            raise RuntimeError(
                f"Table '{table_name}' column {c} has identical value in all {len(rows)} rows: {next(iter(vals))!r}"
            )


def render_report(payload: dict[str, Any]) -> str:
    maps = payload["maps"]
    findings = payload["findings"]
    port_findings = [f for f in findings if f["kind"] == "порт"]
    orig_findings = [f for f in findings if f["kind"] == "оригинал"]

    by_prio = {
        k: sum(1 for f in port_findings if f["priority"] == k)
        for k in ("высокая", "средняя", "низкая")
    }

    lines = [
        "# Жёстко заданные участники (3, 4, 6, 7, 8) в `scripts/` (G74, G141)",
        "",
        "Отчёт и фикстура [`tests/fixtures/hardcoded-slots.json`](../tests/fixtures/hardcoded-slots.json) построены автоматически командой `python3 tools/hardcoded_slots_audit.py --write`.",
        "",
        "## Итог",
        "",
        f"- Проверено карт сценариев (`scenario.json`): **{len(maps)}** (у 11 карт `[6C6] = 8`, `[1971] = 7`; у карты **5** — `[6C6] = 9`, `[1971] = 8`, слот 7 — маг Кевин, звери в слоте 8).",
        f"- Найдено жёстких обращений к участнику в коде порта: **{len(port_findings)}** (`высокая`: **{by_prio['высокая']}**, `средняя`: **{by_prio['средняя']}**, `низкая`: **{by_prio['низкая']}**).",
        f"- Дополнительно сверено констант оригинала в `Original*.cs`: **{len(orig_findings)}** (WRK-владельцы `4`/`6` и 8-битный туман `[18DA]`).",
        "- **Что важно на карте 5 (`[6C6] = 9`):**",
        "  1. *(исправлено 26.12)* Война со слотом `6` (Магус) больше не объявляется слоту `7` (Кевин): связка осталась только для сохранений старше версии 18 (`SkirmishRules.OldWars`).",
        "  2. *(исправлено 26.12)* `Skirmish.SkirmishItemWorld.Stat5` читает признак самого участника `8` (звери), а не участника `0`.",
        "  3. `Skirmish.IsFaunaSlot` / `Skirmish.SlotOfTeam`: смешивают слоты магов (`6`, на карте 5 также `7`) и слот зверей (`_lastSlot`), из-за чего `Team = 4` не различает Магуса, Кевина и зверей. Видимое последствие в игре не показано.",
        "- **Важность уточнена Claude 26.12:** S16, S18 и S19 — начальные значения полей, которые заменяются до первого хода; S05 и S07 понижены: ошибка в игре по ним не показана.",
        "",
        "## 1. Кто сидит в слотах 3, 4, 6, 7 и 8 на 12 картах (`scenario.json`)",
        "",
        "| Карта | `[6C6]` / `[1971]` | Слот 3 | Слот 4 | Слот 6 | Слот 7 | Слот 8 |",
        "|---:|---:|---|---|---|---|---|",
    ]
    map_rows: list[list[str]] = []
    for m in maps:
        s = m["slots_3_4_6_7_8"]
        row = [
            str(m["map"]),
            f"{m['slot_count']} / {m['last_slot']}",
            _slot_brief(s["3"]),
            _slot_brief(s["4"]),
            _slot_brief(s["6"]),
            _slot_brief(s["7"]),
            _slot_brief(s["8"]),
        ]
        map_rows.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(map_rows, "maps_slots")

    lines.extend(
        [
            "",
            "## 2. Жёстко заданные участники в коде порта (`scripts/*.cs`)",
            "",
            "| ID | Важность | Символ | Число | На каких картах неверно (по 12 `scenario.json`) | Чем заменить |",
            "|---|---|---|---|---|---|",
        ]
    )
    port_rows: list[list[str]] = []
    for f in port_findings:
        row = [
            f["id"],
            f"**{f['priority']}**",
            f"`{f['symbol']}` (`{f['file']}`)",
            f"`{f['number']}`",
            f["wrong_maps_text"],
            f["replacement"],
        ]
        port_rows.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(port_rows, "port_findings")

    lines.extend(
        [
            "",
            "## 3. Константы оригинала в `Original*.cs` (проверено по 12 картам, не ошибки порта)",
            "",
            "| ID | Символ | Число | Что делает оригинал | Сверка с 12 картами |",
            "|---|---|---|---|---|",
        ]
    )
    orig_rows: list[list[str]] = []
    for f in orig_findings:
        row = [
            f["id"],
            f"`{f['symbol']}` (`{f['file']}`)",
            f"`{f['number']}`",
            f["assumption"],
            f["wrong_maps_text"],
        ]
        orig_rows.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(orig_rows, "original_constants")

    lines.extend(
        [
            "",
            "## 4. Закрытые места G74 (под наблюдением сканера)",
            "",
            "- **S01, S02, S03, S04**: закрыты 22.12 (`map5-slots`); сканер продолжает искать эти образцы и падает, если они вернутся в код, а также ловит любые новые сравнения `(slot|owner|other|them|participant) == 3/4/6/7/8`, `& 7` или `< 8` в `scripts/Skirmish*.cs` и `scripts/Campaign*.cs`.",
            "",
            "## Проверка",
            "",
            "Запустить `python3 tools/hardcoded_slots_audit.py --check` и `python3 -m unittest tests/test_hardcoded_slots.py -v`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="G74 + G141: audit hardcoded participant slot numbers (3, 4, 6, 7, 8) across scripts/*.cs and 12 scenario.json maps."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    payload = build_payload(ROOT)
    fixture_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    report_text = render_report(payload)

    if args.write:
        OUT_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        OUT_FIXTURE.write_text(fixture_text, encoding="utf-8")
        OUT_DOC.write_text(report_text, encoding="utf-8")
        print(
            f"wrote {OUT_FIXTURE.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)} "
            f"({len(payload['maps'])} maps, {len(payload['findings'])} findings)"
        )
        return 0

    ok = True
    if not OUT_FIXTURE.exists() or OUT_FIXTURE.read_text(encoding="utf-8") != fixture_text:
        print(f"{OUT_FIXTURE.relative_to(ROOT)} is stale or mismatched", file=sys.stderr)
        ok = False
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != report_text:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale or mismatched", file=sys.stderr)
        ok = False
    if not ok:
        return 1
    print(
        f"OK: hardcoded-slots ({len(payload['maps'])} maps, {len(payload['findings'])} findings)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
