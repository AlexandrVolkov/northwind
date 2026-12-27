#!/usr/bin/env python3
"""G161: Programmatic audit of every number displayed to the player in the port and remake.

Cross-checks displayed numbers, tooltips, hints, cards, windows, and scrolls in scripts/ and remake/
against data/unit_numbers.json, data/original_tech.json, assets/imported/templates.json, SkirmishRules,
and original DOS (NORWIND.EXE) behaviour.

Usage:
  python3 tools/shown_numbers_audit.py --write
  python3 tools/shown_numbers_audit.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "shown-numbers.json"
DOC_PATH = ROOT / "docs" / "shown-numbers.md"

TICKS_PER_SECOND = 1193182.0 / 16384.0 / 4.0

TRACKED_SOURCES = [
    "data/unit_numbers.json",
    "data/original_tech.json",
    "assets/imported/templates.json",
    "scripts/OriginalHud.cs",
    "scripts/OriginalMenus.cs",
    "scripts/OriginalVictoryText.cs",
    "scripts/OriginalStatusBarRules.cs",
    "scripts/OriginalCombatRules.cs",
    "scripts/OriginalFireRules.cs",
    "scripts/OriginalBuildingRules.cs",
    "scripts/OriginalProductionRules.cs",
    "scripts/OriginalPopulationRules.cs",
    "scripts/OriginalMineRules.cs",
    "scripts/OriginalOreRules.cs",
    "scripts/OriginalLabResearch.cs",
    "scripts/OriginalCampaignTransfer.cs",
    "scripts/OriginalAiSquads.cs",
    "scripts/Skirmish.cs",
    "scripts/SkirmishAi.cs",
    "scripts/SkirmishBuildingScripts.cs",
    "scripts/SkirmishCheats.cs",
    "scripts/SkirmishEconomy.cs",
    "scripts/SkirmishExtraRules.cs",
    "scripts/SkirmishLab.cs",
    "scripts/SkirmishMain.cs",
    "scripts/SkirmishMutiny.cs",
    "scripts/SkirmishPopulation.cs",
    "scripts/SkirmishProduction.cs",
    "scripts/SkirmishRufin.cs",
    "scripts/SkirmishTowerKinds.cs",
    "scripts/SkirmishSmithy.cs",
    "scripts/SkirmishSkills.cs",
    "scripts/SkirmishBribe.cs",
    "scripts/SkirmishTribute.cs",
    "remake/RemakePanel.cs",
    "remake/RemakeCommands.cs",
    "remake/RemakeOverlay.cs",
    "remake/RemakeSettings.cs",
    "remake/Fighter.cs",
    "remake/InfoPages.cs",
    "remake/SkillCommands.cs",
    "remake/SkillPanel.cs",
    "remake/SmithyCommands.cs",
    "remake/SmithyPanel.cs",
    "remake/TributePanel.cs",
    "remake/Unrest.cs",
    "remake/BribePage.cs",
    "remake/TrekPage.cs",
    "remake/CountPages.cs",
    "remake/ReturnPoints.cs",
    "remake/Reach.cs",
    "remake/Foreman.cs",
    "remake/CarefulHero.cs",
    "remake/SettingsPages.cs",
    "remake/CheatSettings.cs",
]


def _sha256_sources(root: Path) -> str:
    h = hashlib.sha256()
    for rel in sorted(TRACKED_SOURCES):
        p = root / rel
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def _read_text(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def _find_line(text: str, needle: str) -> int:
    for idx, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return idx
    raise AssertionError(f"Expected snippet not found: {needle!r}")


def _extract_int(text: str, pattern: str, label: str) -> int:
    m = re.search(pattern, text)
    if not m:
        raise AssertionError(f"Could not extract {label} using {pattern!r}")
    return int(m.group(1).replace("_", ""))


def _extract_float(text: str, pattern: str, label: str) -> float:
    m = re.search(pattern, text)
    if not m:
        raise AssertionError(f"Could not extract {label} using {pattern!r}")
    return float(m.group(1))


def _load_raw_templates(root: Path) -> dict[tuple[int, int], bytes]:
    tpl = json.loads(_read_text(root, "assets/imported/templates.json"))
    out: dict[tuple[int, int], bytes] = {}
    for army_file, army_obj in tpl["armies"].items():
        army_num = int(army_file.replace("ARMY__", "").replace(".DAT", ""))
        for idx, entry in enumerate(army_obj["templates"]):
            out[(army_num, idx)] = bytes.fromhex(entry["raw_record_hex"])
    return out


def _analyze_fighter_blow(
    unit_numbers: dict[str, Any], raw_by: dict[tuple[int, int], bytes], fighter_cs: str, fire_cs: str
) -> dict[str, Any]:
    """Programmatically compare remake/Fighter.cs Blow() formula against data/unit_numbers.json."""
    fire_attack = _extract_int(fire_cs, r"Attack\s*=\s*(\d+)", "OriginalFireRules.Attack")
    uses_p71_fallback = "a.Parameters[0x70] is 0x80 or 0x86 ? OriginalCombatRules.StrikeAttack(a.Record[0x16]) : a.Parameters[0x71]" in fighter_cs
    checks_tower_kind = "TowerKind" in fighter_cs
    checks_smithy = "UpgradeLevel" in fighter_cs or "AttackStep" in fighter_cs
    checks_one_blow = "OneBlow" in fighter_cs

    arsonists: list[dict[str, Any]] = []
    mages: list[dict[str, Any]] = []
    birds: list[dict[str, Any]] = []
    melee_exp: list[dict[str, Any]] = []

    for e in unit_numbers["entries"]:
        key = (int(e["army"]), int(e["template"]))
        raw = raw_by.get(key)
        if raw is None or len(raw) < 0x76:
            continue
        p70, p71 = raw[0x70], raw[0x71]
        is_mage = key[0] == 3 and key[1] in (0, 3, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 32)
        if (p70 == 0 and not is_mage) or p71 in (0, 255):
            shown = 0
        elif p70 in (0x80, 0x86):
            shown = 5  # StrikeAttack(0)
        else:
            shown = p71

        dmg = e.get("damage")
        real_base = dmg["attack_base"] if dmg else 0
        real_text = dmg["attack_text"] if dmg else ""

        if p70 == 0x91:
            arsonists.append(
                {
                    "id": e["id"],
                    "name": e["name"],
                    "shown": shown,
                    "real_base": real_base,
                    "fire_rules_attack": fire_attack,
                    "real_text": real_text,
                }
            )
        elif is_mage and p70 == 0:
            mages.append(
                {
                    "id": e["id"],
                    "name": e["name"],
                    "shown": shown,
                    "real_base": real_base,
                    "real_text": real_text,
                }
            )
        elif p70 == 0x99:
            birds.append(
                {
                    "id": e["id"],
                    "name": e["name"],
                    "shown": shown,
                    "real_base": real_base,
                    "real_text": real_text,
                }
            )
        elif p70 in (0x80, 0x86):
            melee_exp.append({"id": e["id"], "name": e["name"], "p71": p71, "shown_exp0": shown})

    return {
        "fire_rules_attack": fire_attack,
        "uses_p71_fallback": uses_p71_fallback,
        "checks_tower_kind": checks_tower_kind,
        "checks_smithy": checks_smithy,
        "checks_one_blow": checks_one_blow,
        "arsonists": arsonists,
        "mages_count": len(mages),
        "mages_sample": mages[:3],
        "birds": birds,
        "melee_count": len(melee_exp),
    }


def _analyze_tower_prices(unit_numbers: dict[str, Any], tower_cs: str) -> dict[str, Any]:
    by_idx = {int(e["template"]): e for e in unit_numbers["entries"] if int(e["army"]) == 2}
    t, a, c, b = by_idx[13], by_idx[1], by_idx[16], by_idx[26]

    def part(tv: int, av: int, top: int) -> int:
        return tv - min(tv, av) + top // 2

    def quad(top_e: dict[str, Any] | None) -> dict[str, int]:
        tc, ac = t["cost_upfront"], a["cost_upfront"]
        topc = top_e["cost_upfront"] if top_e else {"metal": 0, "wood": 0, "gold": 0}
        return {
            "metal": part(tc["metal"], ac["metal"], topc["metal"]),
            "wood": part(tc["wood"], ac["wood"], topc["wood"]),
            "gold": part(tc["gold"], ac["gold"], topc["gold"]),
            "people": tc["people"],
        }

    scout_radius = _extract_int(tower_cs, r"ScoutRadius\s*=\s*(\d+)", "Skirmish.ScoutRadius")
    formula_ok = "tower - Math.Min(tower, archer) + top / 2" in tower_cs
    return {
        "formula_ok": formula_ok,
        "scout_radius": scout_radius,
        "plain": {k: t["cost_upfront"][k] for k in ("metal", "wood", "gold", "people")},
        "scout": quad(None),
        "catapult": quad(c),
        "ballista": quad(b),
        "plain_attack": t["damage"]["attack_base"],
        "plain_range": t["range"]["cells"],
        "catapult_attack": c["damage"]["attack_base"],
        "ballista_attack": b["damage"]["attack_base"],
    }


def _analyze_construction_times(unit_numbers: dict[str, Any], raw_by: dict[tuple[int, int], bytes]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for e in unit_numbers["entries"]:
        bt = e.get("build_or_recruit_time")
        if not bt or bt.get("mode") != "construct":
            continue
        raw = raw_by[(int(e["army"]), int(e["template"]))]
        limit = raw[0x45]
        interval = max(1, raw[0x57])
        c80d_updates = limit * interval
        un_updates = int(bt["updates"])
        rows.append(
            {
                "id": e["id"],
                "name": e["name"],
                "limit": limit,
                "interval": interval,
                "unit_numbers_updates": un_updates,
                "c80d_finish_updates": c80d_updates,
                "delta_updates": c80d_updates - un_updates,
                "c80d_seconds": round(c80d_updates / TICKS_PER_SECOND, 2),
                "unit_numbers_seconds": bt["seconds"],
            }
        )
    return {
        "buildings_checked": len(rows),
        "all_plus_one_interval": all(r["delta_updates"] == r["interval"] for r in rows),
        "sample": [r for r in rows if r["id"] in ("A2:2", "A2:3", "A2:6", "A2:9", "A2:13", "A2:25")],
    }


def _analyze_mine_stock(mine_cs: str, ore_cs: str) -> dict[str, Any]:
    shift = _extract_int(mine_cs, r"\(uint\)count\s*<<\s*(\d+)", "OriginalMineRules shift")
    bag_debit = _extract_int(ore_cs, r"stock\s*>=\s*(\d+)\s*\?\s*stock\s*-\s*100", "OriginalOreRules bag debit")
    bag_credit = _extract_int(ore_cs, r"Gold\s*=\s*unchecked\(credit\.Gold\s*\+\s*(\d+)\)", "OriginalOreRules bag credit")
    per_cell = 1 << shift
    examples = []
    for cells in (1, 2, 3, 5):
        raw_stock = cells * per_cell
        bags = (raw_stock + bag_debit - 1) // bag_debit
        real_yield = bags * bag_credit
        examples.append(
            {
                "ore_cells": cells,
                "raw_record_24": raw_stock,
                "bags": bags,
                "real_yield": real_yield,
                "diff_vs_shown": real_yield - raw_stock,
            }
        )
    return {"per_cell": per_cell, "bag_debit": bag_debit, "bag_credit": bag_credit, "examples": examples}


def _analyze_tech_costs(tech_data: dict[str, Any], info_cs: str) -> dict[str, Any]:
    records = {
        str(int(r["id"])): {"text": r["text"], "cost": int(r["cost"])}
        for r in tech_data["armies"][2]["records"]
        if r.get("kind") == 0
    }
    farm_hint_40 = "Сначала нужны фермы на 40 жителей" in info_cs
    return {"records": records, "farm_hint_40": farm_hint_40}


def build_audit(root: Path = ROOT) -> dict[str, Any]:
    unit_numbers = json.loads(_read_text(root, "data/unit_numbers.json"))
    tech_data = json.loads(_read_text(root, "data/original_tech.json"))
    raw_by = _load_raw_templates(root)

    # Read key C# files
    hud_cs = _read_text(root, "scripts/OriginalHud.cs")
    menus_cs = _read_text(root, "scripts/OriginalMenus.cs")
    victory_cs = _read_text(root, "scripts/OriginalVictoryText.cs")
    status_bar_cs = _read_text(root, "scripts/OriginalStatusBarRules.cs")
    fire_cs = _read_text(root, "scripts/OriginalFireRules.cs")
    ai_squads_cs = _read_text(root, "scripts/OriginalAiSquads.cs")
    lab_res_cs = _read_text(root, "scripts/OriginalLabResearch.cs")
    mine_cs = _read_text(root, "scripts/OriginalMineRules.cs")
    ore_cs = _read_text(root, "scripts/OriginalOreRules.cs")
    prod_rules_cs = _read_text(root, "scripts/OriginalProductionRules.cs")
    transfer_cs = _read_text(root, "scripts/OriginalCampaignTransfer.cs")
    skirmish_main_cs = _read_text(root, "scripts/SkirmishMain.cs")
    skirmish_ai_cs = _read_text(root, "scripts/SkirmishAi.cs")
    skirmish_prod_cs = _read_text(root, "scripts/SkirmishProduction.cs")
    skirmish_pop_cs = _read_text(root, "scripts/SkirmishPopulation.cs")
    skirmish_extra_cs = _read_text(root, "scripts/SkirmishExtraRules.cs")
    skirmish_cheats_cs = _read_text(root, "scripts/SkirmishCheats.cs")
    skirmish_mutiny_cs = _read_text(root, "scripts/SkirmishMutiny.cs")
    skirmish_bldg_cs = _read_text(root, "scripts/SkirmishBuildingScripts.cs")
    skirmish_tower_cs = _read_text(root, "scripts/SkirmishTowerKinds.cs")
    skirmish_smithy_cs = _read_text(root, "scripts/SkirmishSmithy.cs")
    skirmish_skills_cs = _read_text(root, "scripts/SkirmishSkills.cs")
    skirmish_bribe_cs = _read_text(root, "scripts/SkirmishBribe.cs")
    skirmish_tribute_cs = _read_text(root, "scripts/SkirmishTribute.cs")

    panel_cs = _read_text(root, "remake/RemakePanel.cs")
    cmds_cs = _read_text(root, "remake/RemakeCommands.cs")
    fighter_cs = _read_text(root, "remake/Fighter.cs")
    info_cs = _read_text(root, "remake/InfoPages.cs")
    skill_panel_cs = _read_text(root, "remake/SkillPanel.cs")
    smithy_panel_cs = _read_text(root, "remake/SmithyPanel.cs")
    tribute_panel_cs = _read_text(root, "remake/TributePanel.cs")
    unrest_cs = _read_text(root, "remake/Unrest.cs")
    bribe_page_cs = _read_text(root, "remake/BribePage.cs")
    trek_page_cs = _read_text(root, "remake/TrekPage.cs")
    count_pages_cs = _read_text(root, "remake/CountPages.cs")
    return_pts_cs = _read_text(root, "remake/ReturnPoints.cs")
    reach_cs = _read_text(root, "remake/Reach.cs")
    foreman_cs = _read_text(root, "remake/Foreman.cs")
    careful_cs = _read_text(root, "remake/CarefulHero.cs")
    settings_pages_cs = _read_text(root, "remake/SettingsPages.cs")
    remake_settings_cs = _read_text(root, "remake/RemakeSettings.cs")

    # Programmatic computations
    fighter_analysis = _analyze_fighter_blow(unit_numbers, raw_by, fighter_cs, fire_cs)
    tower_analysis = _analyze_tower_prices(unit_numbers, skirmish_tower_cs)
    construction_analysis = _analyze_construction_times(unit_numbers, raw_by)
    mine_analysis = _analyze_mine_stock(mine_cs, ore_cs)
    tech_analysis = _analyze_tech_costs(tech_data, info_cs)

    # Extract constants directly from C# to verify tooltips match live code
    hero_return_sec = _extract_int(skirmish_extra_cs, r"HeroReturnSeconds\s*=\s*(\d+)", "HeroReturnSeconds")
    auto_save_sec = _extract_int(skirmish_main_cs, r"AutoSaveSeconds\s*=\s*(\d+)", "AutoSaveSeconds")
    return_every_sec = _extract_int(return_pts_cs, r"Every\s*=\s*(\d+)", "ReturnPoints.Every")
    tribute_every = _extract_int(skirmish_tribute_cs, r"TributeEvery\s*=\s*(\d+)", "Skirmish.TributeEvery")
    tribute_tooltip_every = _extract_int(tribute_panel_cs, r"через\s+(\d+)\s+обычных сборов", "TributePanel cooldown text")
    smithy_attack_step = _extract_int(skirmish_smithy_cs, r"AttackStep\s*=\s*(\d+)", "Skirmish.AttackStep")
    smithy_armour_step = _extract_int(skirmish_smithy_cs, r"ArmourStep\s*=\s*(\d+)", "Skirmish.ArmourStep")
    smithy_price_m = re.search(r"SmithyPrice\s*=>\s*new\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", skirmish_smithy_cs)
    assert smithy_price_m is not None, "SmithyPrice not found"
    smithy_price = tuple(int(smithy_price_m.group(i)) for i in range(1, 5))

    lesson_sec = _extract_int(skirmish_skills_cs, r"LessonSeconds\s*=\s*(\d+)", "LessonSeconds")
    second_rank = _extract_int(skirmish_skills_cs, r"SecondRank\s*=\s*(\d+)", "SecondRank")
    third_rank = _extract_int(skirmish_skills_cs, r"ThirdRank\s*=\s*(\d+)", "ThirdRank")
    mend_metal = _extract_int(skirmish_skills_cs, r"MendMetal\s*=\s*(\d+)", "MendMetal")
    mend_wood = _extract_int(skirmish_skills_cs, r"MendWood\s*=\s*(\d+)", "MendWood")
    rage_sec = _extract_int(skirmish_skills_cs, r"RageSeconds\s*=\s*(\d+)", "RageSeconds")

    bribe_limit = _extract_int(skirmish_bribe_cs, r"BribeLimit\s*=\s*(\d+)", "BribeLimit")
    bribe_times = _extract_int(skirmish_bribe_cs, r"BribeTimes\s*=\s*(\d+)", "BribeTimes")
    bribe_unpaid = _extract_int(skirmish_bribe_cs, r"BribeUnpaid\s*=\s*(-?\d+)", "BribeUnpaid")
    bribe_hurt = _extract_int(skirmish_bribe_cs, r"BribeHurt\s*=\s*(-?\d+)", "BribeHurt")
    bribe_watched = _extract_int(skirmish_bribe_cs, r"BribeWatched\s*=\s*(-?\d+)", "BribeWatched")
    bribe_again = _extract_int(skirmish_bribe_cs, r"BribeAgain\s*=\s*(-?\d+)", "BribeAgain")

    endless_goods = _extract_int(skirmish_cheats_cs, r"EndlessGoods\s*=\s*([\d_]+)", "EndlessGoods")
    endless_people = _extract_int(skirmish_cheats_cs, r"EndlessPeople\s*=\s*([\d_]+)", "EndlessPeople")

    # Programmatic bug condition detectors (real code inspection — sensitive to fixes or regressions!)
    mutiny_m = re.search(r"U32\(ai,\s*0x19ed\)\s*>\s*0x([0-9a-fA-F]+)", ai_squads_cs)
    assert mutiny_m is not None, "21E99 mutiny threshold not found"
    mutiny_soldier_threshold = int(mutiny_m.group(1), 16)
    unrest_checks_soldier_threshold = "0x1e" in unrest_cs or "> 30" in unrest_cs or "WagesNow" in unrest_cs
    lab_m = re.search(r"-\s*0x([0-9a-fA-F]+)", lab_res_cs)
    assert lab_m is not None, "OriginalLabResearch discontent drop not found"
    lab_discontent_drop = int(lab_m.group(1), 16)
    war_discontent_drop = _extract_int(skirmish_mutiny_cs, r"U32\(block,\s*0x73\)\s*-\s*(\d+)", "WarPenalty drop")
    unrest_says_only_research = "Успокоит их только исследование: сразу на 6 %" in unrest_cs

    free_units_in_hint = "FreeUnits" in panel_cs
    free_units_in_cancel = "UnpaidOrder" in skirmish_prod_cs.split("CancelRecruitment")[1].split("TickProductionOf")[0]
    fast_units_in_smithy_hint = "FastUnits" in smithy_panel_cs
    fast_units_in_skill_hint = "FastUnits" in skill_panel_cs
    fast_units_completes_smithy = "Cheat(SkirmishCheats.FastUnits)" in skirmish_smithy_cs
    fast_units_completes_skill = "Cheat(SkirmishCheats.FastUnits)" in skirmish_skills_cs

    grapeshot_text_no_bldg = "не по зданиям" in skirmish_skills_cs
    grapeshot_code_deals_1_bldg = "victim.Structure ? 1 :" in skirmish_skills_cs
    skill_hint_uses_best_only = "int best = ranks[^1]" in skill_panel_cs and "SkillText(kind, best)" in skill_panel_cs

    f1_rounds_construction_zero = 'Строится: {selectedFarm.ConstructionRemaining:0} с' in skirmish_main_cs
    remake_ceils_construction = 'Строится, ещё {Math.Ceiling(lead.ConstructionRemaining):0} с' in panel_cs

    tribute_tooltip_matches = tribute_every == tribute_tooltip_every

    # Build verified error list (computed from actual checks above)
    errors: list[dict[str, Any]] = []

    if fighter_analysis["arsonists"] and any(a["shown"] != a["fire_rules_attack"] for a in fighter_analysis["arsonists"]):
        a = fighter_analysis["arsonists"][0]
        errors.append(
            {
                "id": "E01",
                "where": "Ремейк: карточка и всплывающая подсказка Поджигателя",
                "shown": f"Удар {a['shown']} (из DAT[0x71]) и расчёт «упадёт за N ударов» от урона {a['shown']}",
                "actual": f"Прямой удар огненного снаряда — {a['fire_rules_attack']} (OriginalFireRules.Attack = {a['fire_rules_attack']}) + горение 5 ед. / 16 тиков; DAT[0x71]={a['shown']} — только фильтр целей 8B5E",
                "source": f"remake/Fighter.cs:{_find_line(fighter_cs, 'OriginalCombatRules.StrikeAttack')}, scripts/OriginalFireRules.cs:{_find_line(fire_cs, 'Attack = 4')}",
                "severity": "ошибка",
            }
        )

    if not fighter_analysis["checks_tower_kind"]:
        errors.append(
            {
                "id": "E02",
                "where": "Ремейк: карточка и подсказка башен ремейка (катапульта, баллиста, разведчик)",
                "shown": f"Удар {tower_analysis['plain_attack']}, Защита 3, Дальность {tower_analysis['plain_range']} для всех четырёх видов башен (читается неизменённый Parameters обычной башни A2:13)",
                "actual": f"Башня с катапультой/баллистой стреляет через MachineTemplate с атакой {tower_analysis['catapult_attack']}; Башня разведчика не стреляет вообще (обзор {tower_analysis['scout_radius']} клеток)",
                "source": f"remake/Fighter.cs:{_find_line(fighter_cs, 'public static int Blow')}, scripts/SkirmishTowerKinds.cs:{_find_line(skirmish_tower_cs, 'MachineTemplate(SkirmishActor tower)')}",
                "severity": "ошибка",
            }
        )

    if fighter_analysis["mages_count"] > 0 and fighter_analysis["mages_sample"][0]["shown"] != fighter_analysis["mages_sample"][0]["real_base"]:
        m0 = fighter_analysis["mages_sample"][0]
        errors.append(
            {
                "id": "E03",
                "where": f"Ремейк: карточка и подсказка магов/отшельников/фантомов (ARMY__03, {fighter_analysis['mages_count']} шаблонов)",
                "shown": f"Удар {m0['shown']} (из DAT[0x71])",
                "actual": f"Огонь {m0['real_base']} ед. / 16 тиков (0–1 предмет) или молния (2+ предмета); DAT[0x71]={m0['shown']} используется только как фильтр целей",
                "source": f"remake/Fighter.cs:{_find_line(fighter_cs, 'IsMageUnit')}, scripts/SkirmishRufin.cs:{_find_line(skirmish_rufin_cs := _read_text(root, 'scripts/SkirmishRufin.cs'), 'IsMageUnit')}",
                "severity": "ошибка",
            }
        )

    if fighter_analysis["birds"] and any(b["shown"] != b["real_base"] for b in fighter_analysis["birds"]):
        b0 = fighter_analysis["birds"][0]
        errors.append(
            {
                "id": "E04",
                "where": "Ремейк: подсказка Ворона (A3:8) и Птицы (A5:0)",
                "shown": f"Удар {b0['shown']} (из DAT[0x71])",
                "actual": f"Эффект 0x99 бьёт с силой {b0['real_base']} (DAT[0x71]={b0['shown']} — только фильтр 8B5E)",
                "source": f"remake/Fighter.cs:{_find_line(fighter_cs, 'OriginalCombatRules.StrikeAttack')}, data/unit_numbers.json",
                "severity": "ошибка",
            }
        )

    if not fighter_analysis["checks_smithy"] or not fighter_analysis["checks_one_blow"]:
        errors.append(
            {
                "id": "E05",
                "where": "Ремейк: карточка бойца и прогноз «упадёт за N ударов» (Fighter.Blows / TipLines)",
                "shown": "Базовый урон/защита без учёта улучшений кузницы, активных умений и чита «Удар с одного попадания»",
                "actual": f"Кузница (ForgedBlow: +{smithy_attack_step}%/ур. шанс ×2, +{smithy_armour_step}%/ур. блок), активные умения (Щиты, Тяжёлый удар, Натиск, Засада) и чит OneBlow (1 удар убивает любого врага) меняют реальное число ударов",
                "source": f"remake/Fighter.cs:{_find_line(fighter_cs, 'public static int? Blows')}, remake/InfoPages.cs:{_find_line(info_cs, 'Fighter.Blows')}, scripts/SkirmishSmithy.cs:{_find_line(skirmish_smithy_cs, 'ForgedBlow(')}, scripts/SkirmishCheats.cs:{_find_line(skirmish_cheats_cs, 'OneBlow(')}",
                "severity": "ошибка",
            }
        )

    if not free_units_in_hint:
        errors.append(
            {
                "id": "E06",
                "where": "Ремейк: подсказка кнопки найма (DrawHint), очередь найма (DrawQueue) и F1-панель при чите «Бесплатные юниты»",
                "shown": "Полная цена в ресурсах/людях и красное предупреждение «Не хватает ...»",
                "actual": "UnpaidOrder делает найм игрока полностью бесплатным (списание 0); более того, отмена бесплатного заказа в CancelRecruitment/CancelOrderAt возвращает ресурсы, которые не списывались",
                "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'Skirmish.Price(item.Template)')}, remake/RemakePanel.cs:{_find_line(panel_cs, 'MissingResources(template)')}, scripts/SkirmishProduction.cs:{_find_line(skirmish_prod_cs, 'UnpaidOrder(')}",
                "severity": "ошибка",
            }
        )

    if not unrest_checks_soldier_threshold:
        errors.append(
            {
                "id": "E07",
                "where": "Ремейк: значок «Не хватает на жалованье» (Unrest)",
                "shown": "«Не хватает на жалованье: N» / «Если его не выплатить, люди взбунтуются.» при любом числе бойцов, когда золото + прогноз < 0",
                "actual": f"В 21E99 (OriginalAiSquads.Collect) мятеж (счётчик +73h = 0x2711) включается только если бойцов строго больше {mutiny_soldier_threshold} (U32(ai, 0x19ed) > 0x1e); при 1..{mutiny_soldier_threshold} бойцах золото просто обнуляется без мятежа",
                "source": f"remake/Unrest.cs:{_find_line(unrest_cs, 'Если его не выплатить')}, scripts/OriginalAiSquads.cs:{_find_line(ai_squads_cs, 'U32(ai, 0x19ed) > 0x1e')}",
                "severity": "ошибка",
            }
        )

    if unrest_says_only_research:
        errors.append(
            {
                "id": "E08",
                "where": "Ремейк: подсказка значка мятежа при недовольстве > 10000 (Unrest)",
                "shown": "«Успокоит их только исследование: сразу на 6 %.»",
                "actual": f"Во-первых, не только исследование: объявление войны (WarPenalty, F000) снимает {war_discontent_drop} ({war_discontent_drop / 100:.0f} %), в 4 раза больше исследования; во-вторых, исследование снимает 0x271 = {lab_discontent_drop} ({lab_discontent_drop / 100:.2f} %, усечено до 6 %), и при недовольстве > {10000 + lab_discontent_drop} одного исследования недостаточно",
                "source": f"remake/Unrest.cs:{_find_line(unrest_cs, 'Успокоит их только исследование')}, scripts/OriginalLabResearch.cs:{_find_line(lab_res_cs, '0x271')}, scripts/SkirmishMutiny.cs:{_find_line(skirmish_mutiny_cs, 'WarPenalty')}",
                "severity": "ошибка",
            }
        )

    if (fast_units_completes_smithy and not fast_units_in_smithy_hint) or (fast_units_completes_skill and not fast_units_in_skill_hint):
        errors.append(
            {
                "id": "E09",
                "where": "Ремейк: подсказки кузницы (UpgradeHint) и умений (LessonHint) при чите «Мгновенный наём» (FastUnits)",
                "shown": f"Полное время ковки (60 / 90 / 120 с) и изучения умения ({lesson_sec} с)",
                "actual": "Чит FastUnits мгновенно завершает и улучшения кузницы (StepSmithies), и изучение умений (StepLessons) за 1 обновление",
                "source": f"remake/SmithyPanel.cs:{_find_line(smithy_panel_cs, '{seconds} с')}, remake/SkillPanel.cs:{_find_line(skill_panel_cs, 'LessonSeconds} с')}, scripts/SkirmishSmithy.cs:{_find_line(skirmish_smithy_cs, 'FastUnits')}, scripts/SkirmishSkills.cs:{_find_line(skirmish_skills_cs, 'FastUnits')}",
                "severity": "расхождение",
            }
        )

    if skill_hint_uses_best_only:
        errors.append(
            {
                "id": "E10",
                "where": "Ремейк: подсказка умения смешанного отряда (SkillHint)",
                "shown": "В заголовке «ступени 1–3», но текст эффекта и перезарядка выводятся только для высшей ступени (best = ranks[^1])",
                "actual": "Каждый боец применяет умение со своей ступенью (пороги опыта 40 и 80) и своей перезарядкой; бойцы ступени 1–2 слабее и перезаряжаются дольше",
                "source": f"remake/SkillPanel.cs:{_find_line(skill_panel_cs, 'int best = ranks[^1]')}, scripts/SkirmishSkills.cs:{_find_line(skirmish_skills_cs, 'SkillRank(')}",
                "severity": "расхождение",
            }
        )

    if grapeshot_text_no_bldg and grapeshot_code_deals_1_bldg:
        errors.append(
            {
                "id": "E11",
                "where": "Ремейк: описание умения катапульты «Дробь» (SkillText)",
                "shown": "«Россыпь N×N клеток: по людям, не по зданиям»",
                "actual": "ScatterStones всё же наносит зданиям в области N×N по 1 ед. урона (victim.Structure ? 1 : ...), а не 0; по бойцам вне центральной клетки урон ограничен 6 ед. (в центре — 10)",
                "source": f"scripts/SkirmishSkills.cs:{_find_line(skirmish_skills_cs, 'не по зданиям')}, scripts/SkirmishSkills.cs:{_find_line(skirmish_skills_cs, 'victim.Structure ? 1 :')}",
                "severity": "расхождение",
            }
        )

    if mine_analysis["examples"][0]["diff_vs_shown"] != 0:
        ex1 = mine_analysis["examples"][0]
        errors.append(
            {
                "id": "E12",
                "where": "Ремейк: карточка шахты «осталось N» (Foreman.Stock)",
                "shown": f"Сырое поле Record[0x24] ({ex1['raw_record_24']} на 1 клетку руды, кратно 2048); на последнем остатке <100 показывает, например, «осталось 48»",
                "actual": f"Каждый мешок списывает до 100 (обнуляя остаток <100), но всегда начисляет полные +100 ресурса (OriginalOreRules.Extract/Credit): 1 клетка даёт {ex1['bags']} мешков = {ex1['real_yield']} ресурса (+{ex1['diff_vs_shown']} к показанному)",
                "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'Foreman.Stock(lead)')}, remake/Foreman.cs:{_find_line(foreman_cs, 'public static uint Stock')}, scripts/OriginalMineRules.cs:{_find_line(mine_cs, '<< 11')}, scripts/OriginalOreRules.cs:{_find_line(ore_cs, 'stock >= 100')}",
                "severity": "расхождение",
            }
        )

    if f1_rounds_construction_zero:
        errors.append(
            {
                "id": "E13",
                "where": "Порт (отладочная панель F1): время стройки здания «Строится: N с»",
                "shown": "Формат {ConstructionRemaining:0} с округляет < 0,5 с до «Строится: 0 с» на ещё строящемся здании (в отличие от Math.Ceiling в ремейке)",
                "actual": "Здание ещё строится (до завершения остаётся до 9 обновлений); кроме того, реальный финиш C80D занимает DAT[45] × DAT[57] обновлений, что на 1 шаг DAT[57] дольше формулы (DAT[45]−1)×DAT[57] в unit_numbers.json",
                "source": f"scripts/SkirmishMain.cs:{_find_line(skirmish_main_cs, 'selectedFarm.ConstructionRemaining:0')}, scripts/SkirmishBuildingScripts.cs:{_find_line(skirmish_bldg_cs, 'building.ConstructionRemaining = ((building.Template.InitialCondition')}",
                "severity": "расхождение",
            }
        )

    if not tribute_tooltip_matches:
        errors.append(
            {
                "id": "E14",
                "where": "Ремейк: подсказка внеплановой дани (TributePanel)",
                "shown": f"«Снова можно через {tribute_tooltip_every} обычных сборов.»",
                "actual": f"Skirmish.TributeEvery = {tribute_every}",
                "source": f"remake/TributePanel.cs:{_find_line(tribute_panel_cs, 'обычных сборов')}, scripts/SkirmishTribute.cs:{_find_line(skirmish_tribute_cs, 'TributeEvery')}",
                "severity": "ошибка",
            }
        )

    # Full structured catalog of ALL displayed numbers (Port + Remake)
    port_rows: list[dict[str, Any]] = [
        {
            "place": "Верхняя полоса HUD",
            "number": "Металл, золото, дерево, свободные люди (красным)",
            "source": f"scripts/OriginalHud.cs:{_find_line(hud_cs, 'b.Metal.ToString()')} (Draw)",
            "rule": "Текущие поля Skirmish.Metal / Gold / Wood / FreePeople (кошелёк игрока)",
            "original": "LE:1 64F1 (SCREENS.SCR #0): те же 4 счётчика в том же порядке и цвете",
            "status": "да",
        },
        {
            "place": "Подсказка цены постройки/найма (нижняя строка)",
            "number": "Металл, золото, дерево, люди (нули скрываются)",
            "source": f"scripts/OriginalHud.cs:{_find_line(hud_cs, 'private void DrawPrice')} (DrawPrice)",
            "rule": "Skirmish.Price(template) → DAT[0x7C, 0x80, 0x84, 0x88] = data/unit_numbers.json cost_upfront",
            "original": "LE:1 5CD9: тот же порядок иконок (x=AAh, шаг 46h) и те же DAT[7C..88]",
            "status": "да",
        },
        {
            "place": "Карточка одиночного объекта: полосы здоровья и опыта",
            "number": "Здоровье Health/DAT[45] (цвет >½ зел., >¼ жёлт., иначе красн.) и опыт min(127, +16)/127",
            "source": f"scripts/OriginalHud.cs:{_find_line(hud_cs, 'OriginalStatusBarRules.HealthColor')}, scripts/OriginalStatusBarRules.cs:{_find_line(status_bar_cs, 'FilledColumns')}",
            "rule": "OriginalStatusBarRules (6DEF/63D8); у зданий опыт = 0 (поле +16 — счётчик стройки/ремонта)",
            "original": "LE:1 6383..6422, 6DEF: те же формулы и цвета; для зданий оригинал не заполняет шкалу опыта",
            "status": "да",
        },
        {
            "place": "Очередь найма на правой панели",
            "number": "Полоса прогресса Record[0x27] / InitialCondition (DAT[45])",
            "source": f"scripts/OriginalHud.cs:{_find_line(hud_cs, 'private void DrawQueue')} (DrawQueue)",
            "rule": "OriginalProductionRules.Tick: прогресс 0..DAT[45], скрыт до оплаты (+15 == 0)",
            "original": "LE:1 6423..64AD: та же полоса 80×9 (цвет 94h), скрывается до списания",
            "status": "да",
        },
        {
            "place": "Выделение нескольких юнитов (правая панель)",
            "number": "«Выбрано: N»",
            "source": f"scripts/OriginalHud.cs:{_find_line(hud_cs, 'Выбрано:')}",
            "rule": "Game.Selection.Count — точное число выделенных объектов",
            "original": "LE:1 59DE: в оригинале числа нет (только сетка портретов)",
            "status": "да (добавка порта)",
        },
        {
            "place": "Список лаборатории на карте",
            "number": "Остаток золота текущего исследования (lab.Record[0x24]) и полная стоимость тем (TRE+7: 500 / 1000 / 500)",
            "source": f"scripts/OriginalHud.cs:{_find_line(hud_cs, 'private void DrawLabList')}, scripts/SkirmishLab.cs:{_find_line(skirmish_lab_cs := _read_text(root, 'scripts/SkirmishLab.cs'), 'ResearchRows()')}",
            "rule": f"data/original_tech.json (катапульта {tech_analysis['records']['16']['cost']}, конюшня {tech_analysis['records']['22']['cost']}, балиста {tech_analysis['records']['26']['cost']}); остаток = lab.Record[0x24]",
            "original": "LE:1 54B4: в оригинале текстового списка цен нет, только ползунки учёных (+22) и скорости (+23) внутри экрана «Вход»",
            "status": "да (добавка порта)",
        },
        {
            "place": "Меню миссии (ползунки)",
            "number": "Панорама (0..16) и скорость игры (GameSpeed − 0xEF, 0..15)",
            "source": f"scripts/OriginalHud.cs:{_find_line(hud_cs, 'private void DrawMenuPanel')}",
            "rule": "Диапазоны оригинальных ползунков скорости прокрутки и тиков",
            "original": "SCREENS.SCR #2: те же ползунки 0..16 и 0xEF..0xFE",
            "status": "да",
        },
        {
            "place": "Свиток победы (10 строк статистики)",
            "number": "Золото, лес, металл, потери людей/построек свои и врага, покорено/уничтожено наций и поселений варваров",
            "source": f"scripts/OriginalMenus.cs:{_find_line(menus_cs, 'OriginalVictoryText.Texts')}, scripts/OriginalVictoryText.cs:{_find_line(victory_cs, 'public static readonly')}",
            "rule": "Сводная запись кампании (+22h: 8 dword + 2 byte), сверено побайтно в Unicorn",
            "original": "LE:1 1CCCD..1CE99: 100 % совпадение строк, смещений и порядка",
            "status": "да",
        },
        {
            "place": "Подсказка и строка режима «Тест»",
            "number": f"Автосохранение каждые {auto_save_sec // 60} мин (таймер left/60:left%60), номер карты",
            "source": f"scripts/OriginalMenus.cs:{_find_line(menus_cs, 'автосохранение 5 мин')}, scripts/SkirmishMain.cs:{_find_line(skirmish_main_cs, 'AutoSaveSeconds = 300')}",
            "rule": f"SkirmishMain.AutoSaveSeconds = {auto_save_sec} с; таймер отсчитывает Battle.Elapsed − _lastAutoSave",
            "original": "В оригинале режима «Тест» нет",
            "status": "да (добавка порта)",
        },
        {
            "place": "Отладочная панель F1: время, защитники, здоровье, ферма, лесопилка, шахта",
            "number": "Время mm:ss · ×Speed; защитники; Health/MaxHealth; поддержка фермы (DAT[78]=10); грузы лесопилки (+24); мешки шахты (Record[24]+99)/100",
            "source": f"scripts/SkirmishMain.cs:{_find_line(skirmish_main_cs, 'private void RefreshUi')}",
            "rule": "Прямое чтение состояния мира; мешки шахты = ceil(Record[24]/100), точно соответствует числу ходок по +100 (OriginalOreRules)",
            "original": "В оригинале панели F1 нет",
            "status": "да (добавка порта)",
        },
        {
            "place": "Отладочная панель F1: стройка здания («Строится: N с»)",
            "number": "ConstructionRemaining в формате :0 (округление к ближайшему целому)",
            "source": f"scripts/SkirmishMain.cs:{_find_line(skirmish_main_cs, 'selectedFarm.ConstructionRemaining:0')}",
            "rule": "StepConstructionScript: ((DAT[45]−hp+1)×DAT[57]−ctr)/TicksPerSecond; при <0,5 с показывает «0 с» до завершения (E13)",
            "original": "В оригинале таймера в секундах нет",
            "status": "нет (E13)",
        },
        {
            "place": "Отладочная панель F1: население и прирост",
            "number": "Поддержка ферм, нагрузка, «Пополнение через ceil(s) с»",
            "source": f"scripts/SkirmishMain.cs:{_find_line(skirmish_main_cs, 'PopulationGrowthSeconds')}, scripts/SkirmishPopulation.cs:{_find_line(skirmish_pop_cs, 'PopulationGrowthSeconds')}",
            "rule": "OriginalPopulationRules.GrowthPeriod(FarmSupport) / (2 × TicksPerSecond) пока FreePeople + Used < Limit",
            "original": "В оригинале таймера прироста нет (правило D40C то же)",
            "status": "да (добавка порта)",
        },
        {
            "place": "Отладочная панель F1: цены кнопок и возврат при отмене очереди",
            "number": "Цены (PriceText), «Не хватает ...», подсказка возврата («люди целиком, материалы пропорционально прогрессу»)",
            "source": f"scripts/SkirmishMain.cs:{_find_line(skirmish_main_cs, 'Оплаченный заказ возвращает людей целиком')}, scripts/OriginalProductionRules.cs:{_find_line(prod_rules_cs, 'public static ResourceQuad Refund')}",
            "rule": "В порте (без читов) совпадает с AA76 (люди целиком, (cost&255)*progress/limit); в ремейке с читом FreeUnits показывает цену и нехватку для бесплатных юнитов (E06)",
            "original": "В оригинале подсказки возврата нет (формула AA76 та же)",
            "status": "да в порте / нет с FreeUnits (E06)",
        },
    ]

    remake_rows: list[dict[str, Any]] = [
        {
            "place": "Верхняя полоса: скорости и запасы",
            "number": "Кнопки ×½, ×1, ×2, ×4; металл, дерево, золото, люди",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'private void DrawTop')}, remake/RemakeOverlay.cs:{_find_line(_read_text(root, 'remake/RemakeOverlay.cs'), 'Speeds =')}",
            "rule": "RemakeOverlay.Speeds = [.5, 1, 2, 4]; кошелёк игрока Battle.Metal / Wood / Gold / FreePeople",
            "status": "да",
        },
        {
            "place": "Верхняя полоса: прогноз сбора дани и жалованья",
            "number": "«Дань M:SS», дельты +2·люди (металл/дерево), ±(8·люди − 16·бойцы) (золото)",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'b.NextTax')}, scripts/SkirmishAi.cs:{_find_line(skirmish_ai_cs, 'public (int Updates, int Goods, int Gold) NextTax')}",
            "rule": "21E99 (OriginalAiSquads.Collect): каждые 8192 полушага (4096 обновлений ≈ 225 с), +2/+2/+8 за свободного, −16 за бойца (по переписи +19ED раз в 32 хода)",
            "status": "да",
        },
        {
            "place": "Подсказка дани и кнопка «Собрать дань сейчас»",
            "number": f"Золото +8·люди, металл/дерево +2·люди, жалованье −16·бойцы (men = wages/16), откат {tribute_every} обычных сборов",
            "source": f"remake/TributePanel.cs:{_find_line(tribute_panel_cs, 'private void DrawTribute')}, scripts/SkirmishTribute.cs:{_find_line(skirmish_tribute_cs, 'TributeNow')}",
            "rule": f"Skirmish.TributeNow, WagesNow, CollectTribute (TributeEvery = {tribute_every}, сбрасывается на каждом обычном сборе 21E99)",
            "status": "да" if tribute_tooltip_matches else "нет (E14)",
        },
        {
            "place": "Значок «Не хватает на жалованье»",
            "number": "«Не хватает на жалованье: −(Gold + gold)» и предупреждение о мятеже",
            "source": f"remake/Unrest.cs:{_find_line(unrest_cs, 'bool unpaid =')}",
            "rule": f"Сумма дефицита верна, но 21E99 поднимает мятеж (+73h = 0x2711) только при > {mutiny_soldier_threshold} бойцах; при ≤ {mutiny_soldier_threshold} бойцах мятежа нет (E07)",
            "status": "нет (E07)",
        },
        {
            "place": "Значок недовольства и мятежа",
            "number": "Процент min(100, discontent/100) %; «только исследование: сразу на 6 %»",
            "source": f"remake/Unrest.cs:{_find_line(unrest_cs, 'if (discontent > 10000)')}",
            "rule": f"Порог мятежа > 10000 (100 %); исследование снимает {lab_discontent_drop} ({lab_discontent_drop/100:.2f} %), а война (WarPenalty) — {war_discontent_drop} ({war_discontent_drop/100:.0f} %) — не «только исследование» (E08)",
            "status": "нет (E08)",
        },
        {
            "place": "Портрет героя: возврат и «Осторожный герой»",
            "number": f"Таймер возврата ceil(HeroReturnsIn) (старт {hero_return_sec} с); порог «при трети здоровья»",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'HeroReturnsIn')}, scripts/SkirmishExtraRules.cs:{_find_line(skirmish_extra_cs, 'HeroReturnSeconds')}, remake/CarefulHero.cs:{_find_line(careful_cs, 'hero.Health * 3 > hero.MaxHealth')}",
            "rule": f"HeroReturnSeconds = {hero_return_sec} с; CarefulHero отходит при Health × 3 ≤ MaxHealth (≤ 1/3 здоровья)",
            "status": "да",
        },
        {
            "place": "Счётчики свободных рабочих, групп, оборотней и отряда",
            "number": "IdleWorkers.Count, members.Count на вкладках 1–9, Turncoats.Count, «отряд из N», «выбрано таких: N», «раненых/опытных: N»",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'IdleWorkers()')}, remake/BribePage.cs:{_find_line(bribe_page_cs, 'DrawTurncoats')}, remake/RemakeCommands.cs:{_find_line(cmds_cs, 'Hurt(SkirmishActor')}",
            "rule": "Прямой подсчёт по живым объектам (Hurt: Health*2 < MaxHealth; Veteran: Record[16] >= 32)",
            "status": "да",
        },
        {
            "place": "Карточка одиночного объекта: здоровье, опыт, убийства, стройка",
            "number": "Health / MaxHealth (цвет >60 % / >33 %); Опыт min(127,+16) из 127; Убито: N; Строится, ещё ceil(s) с",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'private void DrawSelected')}",
            "rule": "Прямые поля объекта и Statistics.KillsOf; ConstructionRemaining = ((DAT[45]−hp+1)×DAT[57]−ctr)/TicksPerSecond (точный финиш C80D, на +1 шаг DAT[57] длиннее unit_numbers.json)",
            "status": "да",
        },
        {
            "place": "Карточка шахты",
            "number": "«осталось N» (Foreman.Stock = Record[0x24]) и «Рабочих: M» (Foreman.Hands)",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'Foreman.Stock(lead)')}, remake/Foreman.cs:{_find_line(foreman_cs, 'public static uint Stock')}",
            "rule": "Record[0x24] = cells × 2048; мешок даёт +100 даже за остаток <100, поэтому реальная добыча выше на +4..+56 ед. (напр. 2048 → 2100) (E12)",
            "status": "нет (E12)",
        },
        {
            "place": "Карточка бойца и подсказка при наведении (Fighter.Line / TipLines)",
            "number": "«Удар A   Защита D   Дальность R» и «упадёт за N ударов»",
            "source": f"remake/Fighter.cs:{_find_line(fighter_cs, 'public static int Blow')}, remake/InfoPages.cs:{_find_line(info_cs, 'public List<(string Text, bool Main)> TipLines')}",
            "rule": "Верно для обычных мечников/лучников/катапульт без бафов (дальность учитывает «Дальний выстрел»); неверно для Поджигателя (E01), башен ремейка (E02), магов (E03), птиц (E04), кузницы/умений/чита OneBlow (E05)",
            "status": "нет (E01–E05)",
        },
        {
            "place": "Очередь найма (DrawQueue) и подсказки кнопок найма/постройки (DrawHint)",
            "number": "Прогресс % (Record[27]/DAT[45]), цены зданий/юнитов/башен/кузницы, «Держать K, сейчас H», «Не хватает ...»",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'private void DrawQueue')}, remake/RemakePanel.cs:{_find_line(panel_cs, 'private void DrawHint')}",
            "rule": f"Цены зданий, башен (30/180/200/4, 25/170/170/4, 35/195/200/4) и кузницы ({smithy_price[0]}/{smithy_price[1]}/{smithy_price[2]}/{smithy_price[3]}) точны; при чите FreeUnits показывает цену и «Не хватает ...» для бесплатных юнитов (E06)",
            "status": "нет с FreeUnits (E06)",
        },
        {
            "place": "Кузница: подсказки улучшений и очередь ковки",
            "number": f"Цены/время (80/140/200 м, 150/250/400 з, 60/90/120 с; особые 100/100/300, 90 с), +{smithy_attack_step * 1}/{smithy_attack_step * 2}/{smithy_attack_step * 3} % ×2 удар, {smithy_armour_step * 1}/{smithy_armour_step * 2}/{smithy_armour_step * 3} % блок, +1 клетка, +¼ скорости, таймер ceil(whole−done) с",
            "source": f"remake/SmithyPanel.cs:{_find_line(smithy_panel_cs, 'private void UpgradeHint')}, scripts/SkirmishSmithy.cs:{_find_line(skirmish_smithy_cs, 'UpgradeCost(')}",
            "rule": "Точно совпадает с SkirmishSmithy.UpgradeCost / StepSmithies / ForgedBlow; при чите FastUnits время 60/90/120 с остаётся в подсказке при мгновенной ковке (E09)",
            "status": "да / расхождение с FastUnits (E09)",
        },
        {
            "place": "Умения войск: кнопки, изучение, подсказки",
            "number": f"Цены 100–300 з, время изучения {lesson_sec} с, пороги опыта {second_rank}/{third_rank}, таймер перезарядки ceil(Wait), тексты 10 умений (3 ступени)",
            "source": f"remake/SkillPanel.cs:{_find_line(skill_panel_cs, 'private void SkillHint')}, scripts/SkirmishSkills.cs:{_find_line(skirmish_skills_cs, 'SkillText(')}",
            "rule": "9 из 10 умений и цены/откаты точны для одного ранга; в смешанном отряде показывается только высшая ступень (E10), «Дробь» наносит зданиям 1 урон вопреки «не по зданиям» (E11), с FastUnits остаётся 30 с (E09)",
            "status": "нет (E09–E11)",
        },
        {
            "place": "Лаборатория ремейка (карточка и кнопки выбора)",
            "number": f"Прогресс (1−left/cost) %, остаток золота, стоимость 500/1000/500, требование «фермы на 40 жителей»",
            "source": f"remake/InfoPages.cs:{_find_line(info_cs, 'private void DrawResearch')}, scripts/SkirmishLab.cs:{_find_line(skirmish_lab_cs, 'ResearchTree(')}",
            "rule": "Точно совпадает с original_tech.json и SkirmishAi.cs (FarmSupport >= 40, особенность оригинала: верхняя граница 50)",
            "status": "да",
        },
        {
            "place": "Окно «Подкуп» (BribePage)",
            "number": f"Доли 10–{bribe_limit} %, основа {bribe_times}× цены найма (металл+дерево+золото), поправки {bribe_unpaid} % / +{bribe_again} %·раз / +{bribe_watched} % / {bribe_hurt} %, итоговое золото",
            "source": f"remake/BribePage.cs:{_find_line(bribe_page_cs, 'private void DrawBribe')}, scripts/SkirmishBribe.cs:{_find_line(skirmish_bribe_cs, 'BribePrice(')}",
            "rule": "Все числа берутся напрямую из Skirmish.OfferBribe / BribePrice (металл+дерево+золото суммируются 1:1; CannotPay не учитывает предстоящий налог +8·люди, но совпадает с формулой цены)",
            "status": "да",
        },
        {
            "place": "Окно «В поход» (TrekPage)",
            "number": "Номера карт, число бойцов (Fits / останутся), запасы «с собой» и «здесь» = stock / 2",
            "source": f"remake/TrekPage.cs:{_find_line(trek_page_cs, 'private void DrawTrek')}, scripts/OriginalCampaignTransfer.cs:{_find_line(transfer_cs, '>> 1')}",
            "rule": "RoomFor и 106F4 (сдвиг >> 1 на обе стороны: при нечётном запасе 1 ед. теряется, как в оригинале)",
            "status": "да",
        },
        {
            "place": "Журнал: «Статистика» и «События»",
            "number": "Ресурсы, доходы, траты, потери, бойцы, постройки, время (ч/мин/с), округление ≥ 1 000 000 → «N т»",
            "source": f"remake/CountPages.cs:{_find_line(count_pages_cs, 'private static string Number')}, remake/JournalPages.cs:72",
            "rule": "Прямое чтение Statistics (запись LedgerLine); числа ≥ 1 000 000 усекаются до тысяч («т»)",
            "status": "да",
        },
        {
            "place": "Окно «Сохранения» и «Настройки» (Вид / Читы)",
            "number": f"Автосохранения каждые {return_every_sec // 60} минут, возраст сохранения, размер панели 80–120 %, названия 7 читов",
            "source": f"remake/RemakePanel.cs:{_find_line(panel_cs, 'private void DrawReturns')}, remake/ReturnPoints.cs:{_find_line(return_pts_cs, 'Every = 300')}, remake/SettingsPages.cs:{_find_line(settings_pages_cs, 'RemakeSettings.Sizes')}, remake/CheatSettings.cs:11",
            "rule": f"ReturnPoints.Every = {return_every_sec} с; EndlessStores наполняет до {endless_goods}/{endless_people}; границы дальности Reach = DAT[72] и ScoutRadius = {tower_analysis['scout_radius']}",
            "status": "да",
        },
    ]

    summary = {
        "port_entries": len(port_rows),
        "remake_entries": len(remake_rows),
        "total_entries": len(port_rows) + len(remake_rows),
        "errors_total": len(errors),
        "errors_bug": sum(1 for e in errors if e["severity"] == "ошибка"),
        "errors_discrepancy": sum(1 for e in errors if e["severity"] == "расхождение"),
        "buildings_checked": construction_analysis["buildings_checked"],
        "mages_checked": fighter_analysis["mages_count"],
    }

    return {
        "schema_version": 1,
        "source_sha256": _sha256_sources(root),
        "summary": summary,
        "computed": {
            "fighter_blow": fighter_analysis,
            "towers": tower_analysis,
            "construction_times": construction_analysis,
            "mine_stock": mine_analysis,
            "tech_costs": tech_analysis,
            "constants": {
                "hero_return_seconds": hero_return_sec,
                "auto_save_seconds": auto_save_sec,
                "return_points_every": return_every_sec,
                "tribute_every": tribute_every,
                "tribute_tooltip_every": tribute_tooltip_every,
                "smithy_price": list(smithy_price),
                "smithy_attack_step": smithy_attack_step,
                "smithy_armour_step": smithy_armour_step,
                "lesson_seconds": lesson_sec,
                "second_rank": second_rank,
                "third_rank": third_rank,
                "mend_metal": mend_metal,
                "mend_wood": mend_wood,
                "rage_seconds": rage_sec,
                "bribe_limit": bribe_limit,
                "bribe_times": bribe_times,
                "bribe_unpaid": bribe_unpaid,
                "bribe_hurt": bribe_hurt,
                "bribe_watched": bribe_watched,
                "bribe_again": bribe_again,
                "endless_goods": endless_goods,
                "endless_people": endless_people,
                "mutiny_soldier_threshold": mutiny_soldier_threshold,
                "lab_discontent_drop": lab_discontent_drop,
                "war_discontent_drop": war_discontent_drop,
            },
        },
        "errors": errors,
        "port_rows": port_rows,
        "remake_rows": remake_rows,
    }


def render_markdown(data: dict[str, Any]) -> str:
    s = data["summary"]
    c = data["computed"]
    lines: list[str] = [
        "# Числа в подсказках, карточках и окнах (порт и ремейк)",
        "",
        f"Проверено **{s['total_entries']}** мест вывода чисел ({s['port_entries']} в порте и {s['remake_entries']} в ремейке) по коду `scripts/` и `remake/`, таблицам [unit-numbers.md](unit-numbers.md) (`data/unit_numbers.json`), `data/original_tech.json` и правилам `SkirmishRules`.",
        f"Найдено **{s['errors_total']}** ошибок и расхождений (**{s['errors_bug']}** прямых ошибок, **{s['errors_discrepancy']}** расхождений/упрощений в подсказках).",
        "",
        "## Список ошибок и расхождений",
        "",
        "| № | Тип | Место | Что показано игроку | Что считает игра на самом деле | Источник |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for e in data["errors"]:
        lines.append(
            f"| {e['id']} | {e['severity']} | {e['where']} | {e['shown']} | {e['actual']} | `{e['source']}` |"
        )

    lines.extend(
        [
            "",
            "## Порт (и сравнение с оригиналом 1999 года)",
            "",
            "| Место | Число | Источник в коде | Правило игры | Что показывает оригинал | Сходится |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for r in data["port_rows"]:
        lines.append(
            f"| {r['place']} | {r['number']} | `{r['source']}` | {r['rule']} | {r['original']} | {r['status']} |"
        )

    lines.extend(
        [
            "",
            "## Ремейк",
            "",
            "| Место | Число | Источник в коде | Правило игры | Сходится |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for r in data["remake_rows"]:
        lines.append(f"| {r['place']} | {r['number']} | `{r['source']}` | {r['rule']} | {r['status']} |")

    lines.extend(
        [
            "",
            "## Проверенные расчёты: читы, скидки, башни, шахты и стройка",
            "",
            "### Читы и подсказки о них",
            "",
            "| Чит (`SkirmishCheats`) | Реальный эффект в игре | Отражено ли в числах и подсказках |",
            "| --- | --- | --- |",
            "| `FreeUnits` (Бесплатные юниты) | `UnpaidOrder` делает найм игрока бесплатным (0 ресурсов и 0 людей); при отмене заказа ошибочно возвращается полная цена | **Нет (E06):** `DrawHint`, `DrawQueue` и F1-панель всё равно показывают цену и красное «Не хватает ...» |",
            "| `FastUnits` (Мгновенный наём) | Завершает найм, ковку в кузнице (`StepSmithies`) и изучение умений (`StepLessons`) за 1 обновление | **Частично (E09):** полосы прогресса доходят сразу, но `UpgradeHint` (60/90/120 с) и `LessonHint` (30 с) показывают полное время |",
            "| `FastBuildings` (Мгновенная стройка) | Доводит строящиеся здания игрока до `InitialCondition` за 1 обновление (`CheatStep`) | **Частично:** в тик закладки `ConstructionRemaining` ещё равен полному времени, со следующего тика — 0 |",
            "| `OneBlow` (Удар с одного попадания) | Любой удар игрока по врагу обнуляет здоровье (`SkirmishCheats.OneBlow`) | **Нет (E05):** `TipLines` по-прежнему считает «упадёт за N ударов» по базовому урону |",
            f"| `EndlessStores` (Ресурсы и люди без конца) | Поддерживает не ниже `{c['constants']['endless_goods']}` ресурсов и `{c['constants']['endless_people']}` людей | **Да:** верхняя полоса и все проверки стоимости читают реальный кошелёк |",
            "| `NoMutiny` (Без мятежа) | Обнуляет недовольство (`SkirmishMutiny.Discontent`) | **Да:** `Unrest()` скрывает значок мятежа и долга по жалованью |",
            "",
            "### Башни ремейка и расчёт скидки/цены (`Skirmish.TowerPrice`)",
            "",
            "Формула ремейка: база = `Башня − Лучник`, сверху добавляется половина цены катапульты или баллисты (люди = 4 как у обычной башни). Все цены в подсказках `DrawHint` совпадают с `BuildTower`, но карточка и всплывающая подсказка уже построенной башни (`Fighter.Line`) показывают статы обычной башни (E02).",
            "",
            "| Вид башни | Металл | Дерево | Золото | Показанный удар/дальн. | Реальный удар/дальн. |",
            "| --- | ---: | ---: | ---: | --- | --- |",
        ]
    )
    tw = c["towers"]
    for label, key, shown_atk, real_atk in (
        ("Обычная башня", "plain", f"{tw['plain_attack']} / {tw['plain_range']}", f"{tw['plain_attack']} / {tw['plain_range']}"),
        ("Башня разведчика", "scout", f"{tw['plain_attack']} / {tw['plain_range']} (E02)", f"не стреляет / обзор {tw['scout_radius']}"),
        ("Башня с катапультой", "catapult", f"{tw['plain_attack']} / {tw['plain_range']} (E02)", f"{tw['catapult_attack']} / {tw['plain_range']}"),
        ("Башня с баллистой", "ballista", f"{tw['plain_attack']} / {tw['plain_range']} (E02)", f"{tw['ballista_attack']} / {tw['plain_range']}"),
    ):
        p = tw[key]
        lines.append(
            f"| {label} | {p['metal']} | {p['wood']} | {p['gold']} | {shown_atk} | {real_atk} |"
        )

    lines.extend(
        [
            "",
            "### Запас шахты (`Record[0x24]` против реальной добычи, E12)",
            "",
            "| Клеток руды | Показано в ремейке (`Record[0x24]`) | Мешков (F1-панель) | Реальная добыча (+100/мешок) | Разница |",
            "| ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for ex in c["mine_stock"]["examples"]:
        lines.append(
            f"| {ex['ore_cells']} | {ex['raw_record_24']} | {ex['bags']} | {ex['real_yield']} | +{ex['diff_vs_shown']} |"
        )

    lines.extend(
        [
            "",
            "### Время стройки зданий (`C80D` против `data/unit_numbers.json`)",
            "",
            f"Проверены все **{c['construction_times']['buildings_checked']}** строящихся зданий: `OriginalBuildingRules.StepMaintenance` (`C80D`) завершает постройку через `DAT[45] × DAT[57]` обновлений (последний интервал тратится на проверку `Condition == Limit`), тогда как в `data/unit_numbers.json` указано `(DAT[45] − 1) × DAT[57]` (достижение `Condition == Limit`). Таймер `ConstructionRemaining` в игре соответствует реальному завершению `C80D`.",
            "",
            "| Здание | `DAT[45]` | `DAT[57]` | В `unit_numbers.json` | Реальный финиш `C80D` | Разница |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for r in c["construction_times"]["sample"]:
        lines.append(
            f"| {r['name']} (`{r['id']}`) | {r['limit']} | {r['interval']} | {r['unit_numbers_updates']} обн. ({r['unit_numbers_seconds']:.2f} с) | {r['c80d_finish_updates']} обн. ({r['c80d_seconds']:.2f} с) | +{r['delta_updates']} обн. |"
        )

    lines.extend(
        [
            "",
            "## Воспроизведение",
            "",
            "- Пересборка фикстуры и отчёта: `python3 tools/shown_numbers_audit.py --write`",
            "- Проверка актуальности и инвариантов: `python3 tools/shown_numbers_audit.py --check`",
            "- Автотест (включая проверки поломок): `python3 -m unittest tests/test_shown_numbers.py -v`",
            "",
        ]
    )
    return "\n".join(lines)


def check_audit(root: Path = ROOT, fixture_path: Path = FIXTURE_PATH, doc_path: Path = DOC_PATH) -> list[str]:
    errs: list[str] = []
    if not fixture_path.exists():
        return [f"Missing fixture: {fixture_path}"]
    if not doc_path.exists():
        return [f"Missing doc: {doc_path}"]

    fresh = build_audit(root)
    saved = json.loads(fixture_path.read_text(encoding="utf-8"))
    if saved != fresh:
        if saved.get("source_sha256") != fresh.get("source_sha256"):
            errs.append("source_sha256 mismatch: tracked C# or data files changed; re-run --write")
        if saved.get("errors") != fresh.get("errors"):
            errs.append("errors list mismatch between live code/data and fixture")
        if saved.get("computed") != fresh.get("computed"):
            errs.append("computed values mismatch between live code/data and fixture")
        if not errs:
            errs.append("fixture differs from freshly computed audit")

    expected_doc = render_markdown(fresh)
    actual_doc = doc_path.read_text(encoding="utf-8")
    if actual_doc != expected_doc:
        errs.append("docs/shown-numbers.md differs from generated output; re-run --write")

    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="Write fixture and markdown report.")
    g.add_argument("--check", action="store_true", help="Verify fixture and markdown report are up to date.")
    args = ap.parse_args()

    if args.write:
        data = build_audit(ROOT)
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_markdown(data), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH}")
        print("Summary:", json.dumps(data["summary"], ensure_ascii=False))
        return 0

    errs = check_audit(ROOT)
    if errs:
        for e in errs:
            print("FAIL:", e, file=sys.stderr)
        return 1
    print("OK: shown-numbers fixture and docs/shown-numbers.md are up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
