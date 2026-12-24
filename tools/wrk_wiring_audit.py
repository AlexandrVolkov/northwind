#!/usr/bin/env python3
"""Audit WRK script wiring for all 123 templates across ARMY__00..05 against scripts/Skirmish*.cs (G11)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import scenario_load_audit as sla

ROOT = TOOLS_DIR.parent
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
SCRIPTS_DIR = ROOT / "scripts"
DEFAULT_DOC = ROOT / "docs" / "wrk-wiring-audit.md"

# Ground-item WRK offsets handled by OriginalObjectScripts.IsGroundItemScript (ARMY__00.WRK 86..499, excluding 371/3A9)
GROUND_ITEM_OFFSETS: set[int] = {
    0x0086, 0x00F1, 0x00FB, 0x0105, 0x010F, 0x0120, 0x0131, 0x0142, 0x0153, 0x0164,
    0x01F2, 0x0203, 0x0214, 0x029B, 0x0311, 0x03F0, 0x046A, 0x0477, 0x0488, 0x0499,
}

# Exact WRK handler bindings: (army_dat, wrk_offset) -> (expected_call_regex, partial_fallback_regex_or_None, detail_note)
# Each regex is verified dynamically against the live concatenation of scripts/Skirmish*.cs!
WIRING_RULES: dict[tuple[str, int], tuple[str, str | None, str]] = {
    # ARMY__00
    ("ARMY__00.DAT", 0x0000): (r"OriginalObjectScripts\.Camp\(", r"OriginalObjectScripts\.CampInit\(", "CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён"),
    ("ARMY__00.DAT", 0x0052): (r"OriginalObjectScripts\.RunSwitch\(", None, "SkirmishCampaign.StepArrivedSwitch → RunSwitch"),
    ("ARMY__00.DAT", 0x0371): (r"OriginalObjectScripts\.Switch2\(", None, "SkirmishCampaign.StepStandingSwitch → Switch2 (посох Кочета, B11)"),
    ("ARMY__00.DAT", 0x03A9): (r"OriginalObjectScripts\.Exit\(", None, "SkirmishRockfall → Exit (#927)"),
    # ARMY__01 units / workers / special
    ("ARMY__01.DAT", 0x0000): (r"OriginalObjectScripts\.Run\(", r"StandardUnitHandlers", "Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается"),
    ("ARMY__01.DAT", 0x007F): (r"OriginalObjectScripts\.Run\(", r"StandardUnitHandlers", "Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается"),
    ("ARMY__01.DAT", 0x04F0): (r"OriginalObjectScripts\.Run\(", r"CavalryUnitHandlers", "Через BrainHandlers (CavalryUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается"),
    ("ARMY__01.DAT", 0x0569): (r"OriginalObjectScripts\.Fence\(", None, "SkirmishBuildingScripts.LineScripts → Fence"),
    ("ARMY__01.DAT", 0x061E): (r"OriginalObjectScripts\.Fence\(", None, "SkirmishBuildingScripts.LineScripts → Fence"),
    ("ARMY__01.DAT", 0x0A77): (r"OreLed\([^)]*ARMY__01", r"HordeWorkerHandlers", "Дерево подключено (21.12: HordeWorkerHandlers, 123D3 → OriginalUnitScript.Worker, лесопилка 896); руда орды C1C/86B6 открыта (OreLed, SkirmishMining.WorkerVariant, Skirmish.cs A9B — только ARMY__02)"),
    ("ARMY__01.DAT", 0x0B4F): (r"HordeCarrierHandlers", None, "SkirmishActionWorld (21.12: HordeCarrierHandlers, HordeCarrierZero=0xf0000bd1 → OriginalCarrierRules, 123D3 → OriginalUnitScript.Worker)"),
    ("ARMY__01.DAT", 0x0C1C): (r"OreLed\([^)]*ARMY__01", r"HordeOreCarrierHandlers", "Таблица HordeOreCarrierHandlers + HordeCarrierZero (0x0C9E/0xCB0) и AiMinerLed (OreScript) подключены; руда игрока/шахты (OreLed, SkirmishMining.WorkerVariant, Skirmish.cs A9B) — только ARMY__02"),
    ("ARMY__01.DAT", 0x0DEF): (r"OriginalBuildingScripts\.Run\(new StoryWorld\(this, actor\), actor\.Record, 1, 0, 26", r"0xdef.*CavalryUnitHandlers|CavalryUnitHandlers", "Скрипт DEF (k=26) шагает SkirmishCaptives.StepBewitched, действия — BrainHandlers (CavalryUnitHandlers)"),
    ("ARMY__01.DAT", 0x0F64): (r"OriginalBuildingScripts\.Run\(world, captive\.Record, 1, 0, captive\.Source\.TemplateIndex == 20 \? 27 : 28", None, "Закованный воин (F64, k=27): SkirmishCaptives.StepCaptive"),
    ("ARMY__01.DAT", 0x0FD1): (r"OriginalBuildingScripts\.Run\(world, captive\.Record, 1, 0, captive\.Source\.TemplateIndex == 20 \? 27 : 28", None, "Тюрьма (FD1, k=28): SkirmishCaptives.StepCaptive"),
    # ARMY__02 units / workers / special
    ("ARMY__02.DAT", 0x0000): (r"OriginalObjectScripts\.Run\(", r"StandardUnitHandlers", "Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается"),
    ("ARMY__02.DAT", 0x007F): (r"OriginalObjectScripts\.Run\(", r"StandardUnitHandlers", "Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается"),
    ("ARMY__02.DAT", 0x0454): (r"OriginalObjectScripts\.Fence\(", None, "SkirmishBuildingScripts.LineScripts → Fence"),
    ("ARMY__02.DAT", 0x06A1): (r"OriginalObjectScripts\.Fence\(", None, "SkirmishBuildingScripts.LineScripts → Fence"),
    ("ARMY__02.DAT", 0x13D6): (r"OriginalObjectScripts\.Fence\(", None, "SkirmishBuildingScripts.LineScripts → Fence"),
    ("ARMY__02.DAT", 0x07F5): (r"OriginalUnitScript\.Worker2\(", None, "SkirmishActionWorld (WorkerHandlers + Worker2 AH=0)"),
    ("ARMY__02.DAT", 0x08FE): (r"CarrierHandlers", None, "SkirmishActionWorld (CarrierHandlers + OriginalCarrierRules)"),
    ("ARMY__02.DAT", 0x09ED): (r"OreCarrierHandlers", None, "SkirmishActionWorld (OreCarrierHandlers + OriginalOreRules)"),
    ("ARMY__02.DAT", 0x0F86): (r"SiegeCrew\(", r"0xf86.*CavalryUnitHandlers|CavalryUnitHandlers", "SkirmishActionWorld (21.12: SiegeScript + SiegeCrew 8917 + SiegeDebris + AH=5 + CavalryUnitHandlers)"),
    ("ARMY__02.DAT", 0x1078): (r"OriginalBuildingScripts\.Run\([^)]*22", None, "Шаблон ARMY__02 1078 (k=22): не подключён"),
    ("ARMY__02.DAT", 0x10F1): (r"LeaderHandlers", r"0x10f1.*StandardUnitHandlers", "SkirmishActionWorld (21.12: LeaderHandlers, LeaderBuildHandler=0xf0001197, Leader89F1, F8A54)"),
    ("ARMY__02.DAT", 0x11B4): (r"OriginalObjectScripts\.Run\(", r"CavalryUnitHandlers", "Через BrainHandlers (CavalryUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается"),
    ("ARMY__02.DAT", 0x1462): (r"SiegeCrew\(", r"0x1462.*CavalryUnitHandlers|CavalryUnitHandlers", "SkirmishActionWorld (21.12: SiegeScript + SiegeCrew 8917 + SiegeDebris + AH=5 + CavalryUnitHandlers)"),
    ("ARMY__02.DAT", 0x154E): (r"OriginalBuildingScripts\.Run\(new StoryWorld\(this, actor\), actor\.Record, 1, 0, 23", r"0x154e.*CavalryUnitHandlers|CavalryUnitHandlers", "Скрипт 154E (k=23) шагает SkirmishCaptives.StepInvincible, бой ведёт мозг (CavalryUnitHandlers)"),
    # ARMY__03
    ("ARMY__03.DAT", 0x0000): (r"OriginalMage0\.Step\(", None, "SkirmishRufin / SkirmishScenery → OriginalMage0.Step"),
    ("ARMY__03.DAT", 0x00E4): (r"OriginalContainer\.Step\(", None, "SkirmishContainers → OriginalContainer.Step"),
    ("ARMY__03.DAT", 0x0189): (r"OriginalObjectScripts\.Rockfall\(", None, "SkirmishRockfall → Rockfall"),
    ("ARMY__03.DAT", 0x0212): (r"OriginalPhantom\.(Initialize|Continuation)\(", None, "SkirmishRufin → OriginalPhantom (но слот 0 карты 1 не грузится по G1)"),
    ("ARMY__03.DAT", 0x02B9): (r"OriginalObjectScripts\.Face\(", None, "SkirmishRockfall → Face"),
    ("ARMY__03.DAT", 0x03F8): (r"OriginalObjectScripts\.Wall\(", None, "SkirmishRockfall → Wall"),
    ("ARMY__03.DAT", 0x0522): (r"OriginalObjectScripts\.Head\(", None, "Голова рыцаря (522): OriginalObjectScripts.Head не вызывается"),
    ("ARMY__03.DAT", 0x0624): (r"OriginalObjectScripts\.Tree\(", None, "SkirmishRockfall → Tree"),
    ("ARMY__03.DAT", 0x06BA): (r"OriginalObjectScripts\.Raven\(", r"IsRaven\(", "SkirmishBirds / BirdHandlers ведёт ворона (12B29/12AE1/12BA3); WRK-обёртка OriginalObjectScripts.Raven не вызывается"),
    ("ARMY__03.DAT", 0x071A): (r"OriginalContainer\.Step\(", None, "SkirmishContainers → OriginalContainer.Step"),
    ("ARMY__03.DAT", 0x07CE): (r"OriginalContainer\.Step\(", None, "SkirmishContainers → OriginalContainer.Step"),
    ("ARMY__03.DAT", 0x07DF): (r"OriginalContainer\.Step\(", None, "SkirmishContainers → OriginalContainer.Step"),
    ("ARMY__03.DAT", 0x07F0): (r"OriginalPit\.Step\(", None, "SkirmishPits → OriginalPit.Step"),
    ("ARMY__03.DAT", 0x08EC): (r"OriginalRufin\.Step\(", None, "SkirmishRufin → OriginalRufin.Step"),
    ("ARMY__03.DAT", 0x0DBF): (r"OriginalOnis\.Step\(", None, "SkirmishRufin → OriginalOnis.Step"),
    ("ARMY__03.DAT", 0x1297): (r"OriginalIrvil\.Step\(", None, "SkirmishRufin → OriginalIrvil.Step"),
    ("ARMY__03.DAT", 0x16C8): (r"OriginalMiron\.Step\(", None, "SkirmishRufin → OriginalMiron.Step"),
    ("ARMY__03.DAT", 0x1A6E): (r"OriginalMagus\.Step\(", None, "SkirmishRufin → OriginalMagus.Step"),
    ("ARMY__03.DAT", 0x1D72): (r"OriginalKevin\.Step\(", None, "SkirmishRufin → OriginalKevin.Step"),
    ("ARMY__03.DAT", 0x1F39): (r"OriginalGarik\.Step\(", None, "SkirmishRufin → OriginalGarik.Step"),
    ("ARMY__03.DAT", 0x2111): (r"OriginalEfil\.Step\(", None, "SkirmishRufin → OriginalEfil.Step"),
    ("ARMY__03.DAT", 0x2499): (r"OriginalKochet\.Step\(", None, "SkirmishRufin → OriginalKochet.Step"),
    ("ARMY__03.DAT", 0x2710): (r"OriginalObjectScripts\.Manuscript\(", None, "SkirmishActionWorld → Manuscript"),
    ("ARMY__03.DAT", 0x2780): (r"OriginalObjectScripts\.Manuscript\(", None, "SkirmishActionWorld → Manuscript"),
    ("ARMY__03.DAT", 0x278D): (r"OriginalObjectScripts\.Manuscript\(", None, "SkirmishActionWorld → Manuscript"),
    ("ARMY__03.DAT", 0x279A): (r"OriginalObjectScripts\.Dragon\(", None, "SkirmishRockfall → Dragon"),
    ("ARMY__03.DAT", 0x29F1): (r"OriginalObjectScripts\.Generator\(", None, "SkirmishBirds → Generator"),
    ("ARMY__03.DAT", 0x2A6B): (r"OriginalObjectScripts\.Chest\(", None, "SkirmishRockfall → Chest"),
    ("ARMY__03.DAT", 0x2B63): (r"OriginalArmy03Effects\.Run\(", None, "SkirmishContainers / SkirmishPits → OriginalArmy03Effects"),
    ("ARMY__03.DAT", 0x2B74): (r"OriginalArmy03Effects\.Run\(", None, "SkirmishPits → OriginalArmy03Effects"),
    ("ARMY__03.DAT", 0x2BA7): (r"Phantom32Handlers|OriginalObjectScripts\.Phantom32Idle\(", None, "SkirmishActionWorld (21.12: Phantom32Handlers, Phantom32Handler=0xf0002c1d → OriginalObjectScripts.Phantom32Idle)"),
    ("ARMY__03.DAT", 0x2C6D): (r"OriginalObjectScripts\.JugPhantom\(", r"TemplateIndex is 1 or 9 or 10 or 11 or 30 or 33", "SkirmishContainers (21.12: OriginalObjectScripts.JugPhantom; спавнит ARMY__03:32 через Phantom32Handlers)"),
    ("ARMY__03.DAT", 0x2D08): (r"OriginalObjectScripts\.Talking\(", None, "SkirmishRockfall → Talking"),
    ("ARMY__03.DAT", 0x2D52): (r"OriginalObjectScripts\.FaceB\(", None, "Говорящее лицо (2D52): FaceB не вызывается"),
    ("ARMY__03.DAT", 0x2E19): (r"OriginalObjectScripts\.RockfallQuest\(", r"TemplateIndex is 2 or 36", "SkirmishRockfall грузит 36, но по default вызывает Rockfall вместо RockfallQuest"),
    # ARMY__04
    ("ARMY__04.DAT", 0x0000): (r"OriginalVolcano(?:Script)?\.(Script|Run)\(", None, "Вулкан (ARMY__04:0): OriginalVolcano / OriginalVolcanoScript не вызывается"),
    # ARMY__05
    ("ARMY__05.DAT", 0x0000): (r"BirdHandlers", None, "SkirmishActionWorld.BirdHandlers (12B29/12AE1/12BA3)"),
    ("ARMY__05.DAT", 0x0070): (r"OriginalFauna\.Generator\(", None, "SkirmishBirds → OriginalFauna.Generator (WRK 70 AH=1)"),
    ("ARMY__05.DAT", 0x00EA): (r"OriginalFauna\.Hunt\(", None, "SkirmishActionWorld.WolfHandlers → OriginalFauna.Hunt"),
    ("ARMY__05.DAT", 0x01A8): (r"OriginalFauna\.Hunt\(", None, "SkirmishActionWorld.WolfHandlers → OriginalFauna.Hunt"),
    ("ARMY__05.DAT", 0x02A2): (r"OriginalFauna\.Hunt\(", None, "SkirmishActionWorld.SecondWolfHandlers → OriginalFauna.Hunt"),
}

# Building scripts wired via OriginalBuildingScripts.KindOf / Run (k in 0..19, 29)
WIRED_BUILDING_ENTRIES: set[tuple[str, int]] = {
    ("ARMY__01.DAT", 0x00FE), ("ARMY__01.DAT", 0x024D), ("ARMY__01.DAT", 0x0354), ("ARMY__01.DAT", 0x03ED),
    ("ARMY__01.DAT", 0x06D4), ("ARMY__01.DAT", 0x07A0), ("ARMY__01.DAT", 0x0896), ("ARMY__01.DAT", 0x0986),
    ("ARMY__01.DAT", 0x0CE3),
    ("ARMY__02.DAT", 0x00FE), ("ARMY__02.DAT", 0x0263), ("ARMY__02.DAT", 0x0354), ("ARMY__02.DAT", 0x0524),
    ("ARMY__02.DAT", 0x0756), ("ARMY__02.DAT", 0x0ACE), ("ARMY__02.DAT", 0x0CB9), ("ARMY__02.DAT", 0x0D85),
    ("ARMY__02.DAT", 0x0E7B), ("ARMY__02.DAT", 0x122D), ("ARMY__02.DAT", 0x131E), ("ARMY__02.DAT", 0x137A),
}


@dataclass(frozen=True)
class TemplateWiringRow:
    army_dat: str
    template_index: int
    name: str
    wrk_offset: int
    ann_id: str
    ann_status: str
    impl_files: tuple[str, ...]
    wiring_status: str   # "подключён" | "частично" | "не подключён"
    wiring_note: str
    map_objects: int
    map_loaded: int
    maps: tuple[int, ...]


def evaluate_wiring(
    army_dat: str,
    wrk_offset: int,
    skirmish_source: str,
) -> tuple[str, str]:
    """Determine wiring status ('подключён' / 'частично' / 'не подключён') from live Skirmish*.cs text."""
    # Ground items in ARMY__00
    if army_dat == "ARMY__00.DAT" and wrk_offset in GROUND_ITEM_OFFSETS:
        if re.search(r"OriginalObjectScripts\.GroundItem\(", skirmish_source):
            return ("подключён", "SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem")
        return ("не подключён", "OriginalObjectScripts.GroundItem не вызывается")

    # Standard building scripts (k 0..19, 29)
    if (army_dat, wrk_offset) in WIRED_BUILDING_ENTRIES:
        if re.search(r"OriginalBuildingScripts\.Run\(", skirmish_source):
            if wrk_offset in (0x07A0, 0x0D85):
                return ("частично", "Ворота: SkirmishGates / SkirmishBuildingScripts (k=5/15 исключены из общего цикла стройки)")
            return ("подключён", "SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf)")
        return ("не подключён", "OriginalBuildingScripts.Run не вызывается")

    rule = WIRING_RULES.get((army_dat, wrk_offset))
    if rule is not None:
        direct_rx, partial_rx, note = rule
        if re.search(direct_rx, skirmish_source, re.DOTALL):
            return ("подключён", note)
        if partial_rx and re.search(partial_rx, skirmish_source, re.DOTALL):
            return ("частично", note)
        return ("не подключён", note)

    return ("не подключён", f"Нет привязки WRK 0x{wrk_offset:04X} в Skirmish*.cs")


def audit_templates(
    templates_data: dict[str, Any],
    annotations_data: dict[str, Any],
    skirmish_source: str,
    map_counts: Counter[tuple[str, int]],
    map_loaded: Counter[tuple[str, int]],
    map_ids: dict[tuple[str, int], set[int]],
) -> list[TemplateWiringRow]:
    by_mod: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for reg in annotations_data.get("regions", []):
        by_mod[reg["module"]].append(reg)

    rows: list[TemplateWiringRow] = []
    for dat_name in sorted(templates_data.get("armies", {}).keys()):
        wrk_mod = dat_name.replace(".DAT", ".WRK")
        for t in templates_data["armies"][dat_name]["templates"]:
            idx = t["template_index"]
            off = t["wrk_entry_offset"]
            name = t["name"]
            matches = [a for a in by_mod[wrk_mod] if a["start"] <= off < a["end"]]
            best = min(matches, key=lambda a: a["end"] - a["start"]) if matches else None
            ann_id = best["id"] if best else "—"
            ann_status = best["status"] if best else "unreviewed"
            impls = tuple(best.get("implementation") or []) if best else ()

            w_status, w_note = evaluate_wiring(dat_name, off, skirmish_source)
            key = (dat_name, idx)
            rows.append(
                TemplateWiringRow(
                    army_dat=dat_name,
                    template_index=idx,
                    name=name,
                    wrk_offset=off,
                    ann_id=ann_id,
                    ann_status=ann_status,
                    impl_files=impls,
                    wiring_status=w_status,
                    wiring_note=w_note,
                    map_objects=map_counts.get(key, 0),
                    map_loaded=map_loaded.get(key, 0),
                    maps=tuple(sorted(map_ids.get(key, set()))),
                )
            )
    return rows


def run_repo_audit(root: Path = ROOT) -> list[TemplateWiringRow]:
    templates_data = json.loads((root / "assets" / "imported" / "templates.json").read_text(encoding="utf-8"))
    annotations_data = json.loads((root / "data" / "reverse_engineering" / "annotations.json").read_text(encoding="utf-8"))
    sk_files = sorted((root / "scripts").glob("Skirmish*.cs"))
    skirmish_source = "\n".join(p.read_text(encoding="utf-8") for p in sk_files)

    map_counts: Counter[tuple[str, int]] = Counter()
    map_loaded: Counter[tuple[str, int]] = Counter()
    map_ids: dict[tuple[str, int], set[int]] = defaultdict(set)
    for ma in sla.audit_all_maps():
        for o in ma.objects:
            key = (o.template_file, o.template_index)
            map_counts[key] += 1
            map_ids[key].add(ma.map_num)
            if o.loaders:
                map_loaded[key] += 1

    return audit_templates(templates_data, annotations_data, skirmish_source, map_counts, map_loaded, map_ids)


def render_markdown(rows: list[TemplateWiringRow]) -> str:
    total = len(rows)
    wired = [r for r in rows if r.wiring_status == "подключён"]
    partial = [r for r in rows if r.wiring_status == "частично"]
    unwired = [r for r in rows if r.wiring_status == "не подключён"]

    on_maps_unwired = [r for r in rows if r.map_objects > 0 and r.wiring_status == "не подключён"]
    on_maps_partial = [r for r in rows if r.map_objects > 0 and r.wiring_status == "частично"]
    not_on_maps_unwired = [r for r in rows if r.map_objects == 0 and r.wiring_status == "не подключён"]

    lines: list[str] = [
        "# G11. Шаблоны WRK: перенесено, но не подключено к схватке",
        "",
        "Отчёт сгенерирован автоматически инструментом [wrk_wiring_audit.py](../tools/wrk_wiring_audit.py) "
        "по [templates.json](../assets/imported/templates.json), [annotations.json](../data/reverse_engineering/annotations.json), "
        "12 импортированным картам (логика G1 [scenario_load_audit.py](../tools/scenario_load_audit.py)) "
        "и сканированию вызовов в `scripts/Skirmish*.cs` (кроме тестов).",
        "",
        "## 1. Сводка",
        "",
        f"- Всего шаблонов в `ARMY__00..05.DAT`: **{total}** (все {sum(1 for r in rows if r.ann_status == 'ported')} имеют пометку `ported` в `annotations.json`).",
        f"  - `подключён` (прямой вызов WRK-перевода в `scripts/Skirmish*.cs`): **{len(wired)}**",
        f"  - `частично` (ведётся через `BrainHandlers` / обёртку / иной скрипт без полного WRK): **{len(partial)}**",
        f"  - `не подключён` (перевод есть в `Original*.cs`, но в `scripts/Skirmish*.cs` не вызывается): **{len(unwired)}**",
        f"- **Кандидаты на ближайшие срезы (встречаются на 12 импортированных картах):**",
        f"  - Полностью не подключены на картах: **{len(on_maps_unwired)}** шаблонов.",
        f"  - Подключены частично (без WRK-обёртки или с подменой скрипта) на картах: **{len(on_maps_partial)}** шаблонов.",
        f"  - Не подключены и отсутствуют на 12 картах: **{len(not_on_maps_unwired)}** шаблонов.",
        "",
        "## 2. Кандидаты на ближайшие срезы (встречаются на импортированных картах)",
        "",
        "### 2.1. Полностью не подключённые шаблоны на картах",
        "",
        "| Армия:шаблон | Имя | Вход WRK | Пометка `annotations.json` | Объектов на картах (загр. G1) | Карты | Пояснение |",
        "|---|---|---|---|---:|---|---|",
    ]

    def fmt_maps(m: tuple[int, ...]) -> str:
        return ", ".join(str(x) for x in m) if m else "—"

    for r in on_maps_unwired:
        lines.append(
            f"| `{r.army_dat}:{r.template_index}` | {r.name} | `0x{r.wrk_offset:04X}` | "
            f"`{r.ann_id}` (`{r.ann_status}`) | {r.map_objects} ({r.map_loaded}) | {fmt_maps(r.maps)} | {r.wiring_note} |"
        )

    lines.extend([
        "",
        "### 2.2. Частично подключённые шаблоны на картах (подмена скрипта / без WRK-обёртки)",
        "",
        "| Армия:шаблон | Имя | Вход WRK | Пометка `annotations.json` | Объектов на картах (загр. G1) | Карты | Пояснение |",
        "|---|---|---|---|---:|---|---|",
    ])

    for r in on_maps_partial:
        lines.append(
            f"| `{r.army_dat}:{r.template_index}` | {r.name} | `0x{r.wrk_offset:04X}` | "
            f"`{r.ann_id}` (`{r.ann_status}`) | {r.map_objects} ({r.map_loaded}) | {fmt_maps(r.maps)} | {r.wiring_note} |"
        )

    lines.extend([
        "",
        "### 2.3. Не подключённые шаблоны, отсутствующие на 12 импортированных картах",
        "",
        "| Армия:шаблон | Имя | Вход WRK | Пометка `annotations.json` | Пояснение |",
        "|---|---|---|---|---|",
    ])

    for r in not_on_maps_unwired:
        lines.append(
            f"| `{r.army_dat}:{r.template_index}` | {r.name} | `0x{r.wrk_offset:04X}` | "
            f"`{r.ann_id}` (`{r.ann_status}`) | {r.wiring_note} |"
        )

    lines.extend([
        "",
        "## 3. Полный реестр всех 123 шаблонов `ARMY__00..05.DAT`",
        "",
        "| Армия:шаблон | Имя | Вход WRK | Пометка (`status`) | Статус в схватке | На картах | Пояснение |",
        "|---|---|---|---|---|---:|---|",
    ])

    for r in rows:
        lines.append(
            f"| `{r.army_dat}:{r.template_index}` | {r.name} | `0x{r.wrk_offset:04X}` | "
            f"`{r.ann_id}` (`{r.ann_status}`) | **{r.wiring_status}** | {r.map_objects} | {r.wiring_note} |"
        )

    lines.extend([
        "",
        "## 4. Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/wrk_wiring_audit.py --write",
        "python3 -m unittest tests/test_wrk_wiring_audit.py -v",
        "```",
        "",
    ])

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true", help="Verify --output matches byte-for-byte")
    args = parser.parse_args()

    rows = run_repo_audit(ROOT)
    md = render_markdown(rows)
    if args.check:
        actual = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if actual != md:
            print(f"OUT OF DATE: {args.output} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {args.output} is up to date ({len(rows)} templates)")
        return 0
    if args.write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
        print(f"Wrote {args.output} ({len(rows)} templates audited)")
    else:
        print(f"Audited {len(rows)} templates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
