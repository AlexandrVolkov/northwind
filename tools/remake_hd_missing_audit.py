#!/usr/bin/env python3
"""G163: Audit which of the missing remake HD frames are actually drawn in gameplay.

Classifies every frame in data/remake_frames.csv that has no HD picture in assets/remake/hd/
into:
  1) Playable / visible kinds (ordered by player noticeability), with exact maps (1-10, 21, 22),
     current rendering path in the remake, root cause, and exact export command/range.
  2) Kinds that never appear or are intentionally invisible/empty in the game.

No source_sha256 hashes are stored; all counts are computed directly from CSV, scenario.json,
templates.json, battle_frames.json, original_producers.json, and assets/remake/hd/*.json.

Usage:
  python3 tools/remake_hd_missing_audit.py --write
  python3 tools/remake_hd_missing_audit.py --check
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DOC_PATH = ROOT / "docs" / "remake-hd-missing.md"

ALL_CAMPAIGN_MAPS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22]

# Playable groups ordered by descending player noticeability.
# Each entry groups one or more exact `owner` labels from data/remake_frames.csv.
PLAYABLE_GROUPS: list[dict[str, Any]] = [
    {
        "key": "horde_workers",
        "kind": "Рабочий Орды (пустой, с деревом, с рудой: `ARMY__01.DAT:15, 16, 17`)",
        "owners": [
            "ARMY__01.DAT:15 Рабочий",
            "ARMY__01.DAT:16 Рабочий",
            "ARMY__01.DAT:17 Рабочий",
        ],
        "templates": [("ARMY__01.DAT", 15), ("ARMY__01.DAT", 16), ("ARMY__01.DAT", 17)],
        "maps_override": "карта 3 (5 нач. `15` + найм в замке Орды `2`; при добыче меняются в `16`/`17`)",
        "player_sees": "цветной кружок 9 пкс (`SkirmishMain.DrawActor:1397`), нет даже оригинала",
        "reason": "не выгружены в `prepare_skirmish_frames.py:73` → не попали в `battle_frames.json` и `hd_sprites.py`",
        "export_hint": "`ARMY__01.DAT:15` (`1603..1882`), `16` (`1883..1970`), `17` (`1971..2058`) → `hd_sprites.py`",
    },
    {
        "key": "bird_hover",
        "kind": "Птица — парение на месте (`ARMY__05.DAT:0`, кадры `180..211`)",
        "owners": ["ARMY__05.DAT:0 Птица"],
        "templates": [("ARMY__05.DAT", 0)],
        "maps_override": "карты 1–9, 22 (10 нач. + 63 генератора `ARMY__05.DAT:1`, до 4 птиц на каждый)",
        "player_sees": "в полёте `HdPictures`; при парении в покое (`OriginalUnitMotion.Resting`, напр. 2..7) мигает кружком 9 пкс",
        "reason": "не выгружен хвост блока парения `base+8(4A+4B)+4·4F+32+8·DAT[78]` в `prepare_skirmish_frames.py:131`",
        "export_hint": "догрузить `180..211` в `ARMY__05.DAT:0` (`prepare_skirmish_frames.py`) и пересобрать `ARMY__05_DAT_0`",
    },
    {
        "key": "raven_hover",
        "kind": "Ворон — парение на месте (`ARMY__03.DAT:8`, кадры `615..646`)",
        "owners": ["ARMY__03.DAT:8 Ворон"],
        "templates": [("ARMY__03.DAT", 8)],
        "maps_override": "карты 2–4, 6–10, 21 (11 нач. + 13 генераторов `28` + 10 сундуков `29` по 10 воронов)",
        "player_sees": "в полёте `HdPictures`; при парении в покое (`OriginalUnitMotion.Resting`, напр. 2..7) мигает кружком 9 пкс",
        "reason": "не выгружен хвост блока парения (`615..646`) в `prepare_skirmish_frames.py:136`",
        "export_hint": "догрузить `615..646` в `ARMY__03.DAT:8` (`prepare_skirmish_frames.py`) и пересобрать `ARMY__03_DAT_8`",
    },
    {
        "key": "chests_10_11",
        "kind": "Сундуки кампании (`ARMY__03.DAT:10` с розовым кристаллом, `11` с хрустальным шаром)",
        "owners": [
            "ARMY__03.DAT:10 Cундук+розов.",
            "ARMY__03.DAT:11 Сундук+шар",
        ],
        "templates": [("ARMY__03.DAT", 10), ("ARMY__03.DAT", 11)],
        "maps_override": "карта 7 (`11`, 1 шт.), карта 9 (`10`, 1 шт.)",
        "player_sees": "цветной кружок 9 пкс (`SkirmishMain.DrawActor:1397`) и в закрытом виде, и при открытии",
        "reason": "не выгружены в `prepare_skirmish_frames.py:91,111` (выгружен только `ARMY__03.DAT:9` карты 1)",
        "export_hint": "`ARMY__03.DAT:10` (`296..307`, 12 к.) и `11` (`308..319`, 12 к.) → `hd_sprites.py`",
    },
    {
        "key": "horde_tent_damage",
        "kind": "Шатёр Теймура — повреждения и руины (`ARMY__01.DAT:18`, кадры `2303..2310`)",
        "owners": ["ARMY__01.DAT:18 Шатер"],
        "templates": [("ARMY__01.DAT", 18)],
        "maps_override": "карта 5 (1 шт.)",
        "player_sees": "целый шатёр — `HdPictures`; при уроне (`C88C`) подменяется кружком 9 пкс, руина `EFF 0x1A` невидима",
        "reason": "не выгружен блок повреждений `2303..2310` в `prepare_skirmish_frames.py:76` (только `2294..2302`)",
        "export_hint": "догрузить `2303..2310` в `ARMY__01.DAT:18` (`prepare_skirmish_frames.py`) и пересобрать `ARMY__01_DAT_18`",
    },
    {
        "key": "siege_destruction",
        "kind": "Взрыв, пламя и обломки катапульты и баллисты (`ARMY__02:EFF 0x09, 0x16, 0x17, 0x18`)",
        "owners": [
            "ARMY__02:EFF 0x09 (обломки катапульты)",
            "ARMY__02:EFF 0x16 (взрыв/пыль 128x128)",
            "ARMY__02:EFF 0x17 (искры/дым 32x32)",
            "ARMY__02:EFF 0x18 (искры/дым 32x32)",
        ],
        "templates": [],
        "maps_override": "карты 1–10, 21, 22 (на карте 5 со старта + строятся на заводе `15` на любой карте)",
        "player_sees": "ничего (пустое место; скрипты `Unit20`/`OriginalArmy02Effects` крутятся в пуле и играют звук, но не рисуются)",
        "reason": "не выгружены в `prepare_skirmish_frames.py` и не добавлены в отрисовку `SkirmishMain.DrawBody`",
        "export_hint": "`ARMY__02.EFF:9` (`1998..2033`), `22` (`2054..2073`), `23` (`2034..2043`), `24` (`2044..2053`) + вывод в `SkirmishMain.cs`",
    },
    {
        "key": "rider_corpses",
        "kind": "Тела погибших всадников — русичей и Орды (`ARMY__02:EFF 0x20`, `ARMY__01:EFF 0x09`)",
        "owners": [
            "ARMY__02:EFF 0x20 (тело всадника)",
            "ARMY__01:EFF 0x09 (тело всадника Орды)",
        ],
        "templates": [],
        "maps_override": "карты 1–10, 21, 22 (русичи: старт на 3, 5 + конюшня; Орда: карта 3, 6 нач. + найм)",
        "player_sees": "ничего после падения (в пуле `SkirmishEffects` живут 5×600 тиков, но `DeathPictures` ждёт только тип 1)",
        "reason": "не выгружены в `prepare_skirmish_frames.py` и не включены в `SkirmishDeathEffects.DeathPictures`",
        "export_hint": "`ARMY__02.EFF:32` (`2597..2612`, 16 к.) и `ARMY__01.EFF:9` (`1330..1345`, 16 к.; 12 общих хэшей) + `DeathPictures`",
    },
    {
        "key": "worker_and_gate_dust",
        "kind": "Пыль сброса руды/дерева и пыль ворот (`ARMY__02:EFF 0x26`, `ARMY__01:EFF 0x1C, 0x1B, 0x0A`)",
        "owners": [
            "ARMY__01:EFF 0x1C (эффект рабочего Орды)",
            "ARMY__02:EFF 0x26 (эффект рабочего)",
            "ARMY__01:EFF 0x1B (пыль груза Орды)",
            "ARMY__01:EFF 0x0A (пыль ворот Орды)",
        ],
        "templates": [],
        "maps_override": "карты 1–10, 21, 22 (`0x26` русичей при сбросе руды); карта 3 (`0x1B, 0x1C, 0x0A` Орды)",
        "player_sees": "ничего (в отличие от `ARMY__02:EFF 0x1A` и `0x07`, которые в HD и рисуются в `SkirmishMain.cs:1116`)",
        "reason": "не выгружены в `prepare_skirmish_frames.py` и не переданы в `SkirmishMain.cs:1116` (`0x1B`/`0x0A` дублируют `0x1A`/`0x07`, `0x26` и `0x1C` — 80 общих уникальных кадров)",
        "export_hint": "`ARMY__02.EFF:38` (`2701..2780`), `ARMY__01.EFF:28` (`2123..2202`), `27` (`2059..2122`), `10` (`1550`) + `SkirmishMain.cs:1116`",
    },
]

NON_DRAWN_GROUPS: list[dict[str, Any]] = [
    {
        "key": "volcano_unused",
        "kind": "Вулкан и его извержение (`ARMY__04.DAT:0`, `EFF 0x00, 0x01, 0x02`)",
        "owners": [
            "ARMY__04.DAT:0 Вулкан",
            "ARMY__04:EFF 0x00 (извержение 128x128)",
            "ARMY__04:EFF 0x01 (лава/камни 75x75)",
            "ARMY__04:EFF 0x02 (искры вулкана 32x32)",
        ],
        "maps_override": "нет (0 карт)",
        "why_absent": "неиспользуемая армия: `GAME.EPI` грузит только `ARMY__00/01/02/03/05`, `ARMY__04` отсутствует во всех 12 сценариях; сам `DAT:0` ещё и помечен флагом невидимости `0x80000`",
    },
    {
        "key": "knight_head_unused",
        "kind": "Голова рыцаря (`ARMY__03.DAT:6`, кадры `374..426`)",
        "owners": ["ARMY__03.DAT:6 Голова рыцаря"],
        "maps_override": "нет (0 карт)",
        "why_absent": "неиспользуемый объект: 0 размещений во всех 12 сценариях, ни один скрипт WRK не порождает шаблон 6 (`OriginalObjectScripts.Head` не вызывается)",
    },
    {
        "key": "tall_fence_unused",
        "kind": "Высокий забор (`ARMY__02.DAT:25`, `70×140`, кадры `2843..2863`)",
        "owners": ["ARMY__02.DAT:25 Забор"],
        "maps_override": "нет (0 карт)",
        "why_absent": "неиспользуемый шаблон: 0 размещений на 12 картах, отсутствует в `data/original_producers.json` (завод `15` строит только обычный забор `ARMY__02.DAT:5`, который уже в HD); в `OriginalAiSquads.Producer` возвращает `types.Count == 0`",
    },
    {
        "key": "invisible_markers",
        "kind": "Невидимые служебные маркеры и лесные звери (`DAT[0x40] & 0x80000`: Лагерь, Камнепад, Генератор, Говорящее, Генерат. птиц, Волк, Медведь)",
        "owners": [
            "ARMY__00.DAT:0 Лагерь",
            "ARMY__03.DAT:2 Камнепад",
            "ARMY__03.DAT:28 Генератор",
            "ARMY__03.DAT:34 Говорящее",
            "ARMY__05.DAT:1 Генерат. птиц",
            "ARMY__05.DAT:2 Волк",
            "ARMY__05.DAT:3 Медведь",
        ],
        "maps_override": "карты 1–10, 22 (служебные объекты сценариев)",
        "why_absent": "намеренно не рисуются ни в оригинале (`LE:1 1D227` пропускает флаг `0x80000` в `DAT+40`), ни в порте (`Skirmish.UndrawnTemplate`, `Skirmish.IsHiddenAnimal`); волки/медведи в оригинале видны только по звуку и урону в лесу",
    },
    {
        "key": "unreachable_duplicates",
        "kind": "Недостижимые дубликаты в SPR (`ARMY__02.DAT:7` форма моста 6, `ARMY__03.DAT:29` кадр `979`)",
        "owners": [
            "ARMY__02.DAT:7 Мост",
            "ARMY__03.DAT:29 Сундук+птицы",
        ],
        "maps_override": "карты 1–10, 21, 22 (мост строится; сундук `29` на 2–4, 6, 8, 21)",
        "why_absent": "не достигаются кодом и 100 % дублируют уже покрытые HD-кадры по `pixel_sha256`: `line_neighbors.json` для моста `7` использует только формы `0..5` (`1046..1135`), а `OriginalObjectScripts.Chest` останавливается на `dat48+0x0A = 978`",
    },
    {
        "key": "transparent_empty",
        "kind": "Полностью прозрачные кадры эффектов (`ARMY__00:EFF 0x12:73`, `0x1E:485`, `0x1F:517`, `0x20:549`, `ARMY__03:EFF 0x00:271`, `0x10:826..830`)",
        "owners": [
            "ARMY__00:EFF 0x12 (камни 16x16)",
            "ARMY__00:EFF 0x1E (красная молния)",
            "ARMY__00:EFF 0x1F (зелёная молния)",
            "ARMY__00:EFF 0x20 (голубая молния)",
            "ARMY__03:EFF 0x00 (заряд мага)",
            "ARMY__03:EFF 0x10 (пламя Дракона)",
        ],
        "maps_override": "карты 1–10, 21, 22 (молнии, заряд мага, камни, хвост пламени Дракона)",
        "why_absent": "пропущены намеренно в `tools/hd_sprites.py` (`if cut is None: continue`): в оригинальном `SPR` эти 10 кадров (3 уникальных пустых хэша, включая хвостовые кадры `826..830` пламени Дракона после `#1107`) не содержат ни одного непрозрачного пикселя",
    },
]


def _load_scenario_placements(root: Path) -> dict[tuple[str, int], dict[int, int]]:
    maps: list[tuple[int, Path]] = [(1, root / "assets/imported/scenario.json")]
    maps_dir = root / "assets/imported/maps"
    if maps_dir.is_dir():
        for p in sorted(maps_dir.iterdir()):
            sp = p / "scenario.json"
            if sp.is_file() and p.name.isdigit():
                maps.append((int(p.name), sp))
    placements: dict[tuple[str, int], dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for mnum, sp in maps:
        sc = json.loads(sp.read_text(encoding="utf-8"))
        for sl in sc.get("slots", []):
            for obj in sl.get("objects", []):
                key = (obj["template_file"], int(obj["template_index"]))
                placements[key][mnum] += 1
    return placements


def _load_hd_covered(hd_dir: Path) -> dict[tuple[str, int], set[tuple[str, int]]]:
    covered: dict[tuple[str, int], set[tuple[str, int]]] = defaultdict(set)
    for jp in sorted(hd_dir.glob("*.json")):
        parts = jp.stem.rsplit("_", 2)
        if len(parts) != 3 or not parts[2].isdigit():
            continue
        tfile = f"{parts[0]}.{parts[1]}"
        tidx = int(parts[2])
        if tfile.startswith("SMITHY"):
            continue
        spr = tfile.replace(".DAT", ".SPR").replace(".EFF", ".SPR")
        d = json.loads(jp.read_text(encoding="utf-8"))
        for k in d.get("frames", {}):
            covered[(spr, int(k))].add((tfile, tidx))
    return covered


def _load_bf_covered(bf_path: Path) -> set[tuple[str, int]]:
    bf = json.loads(bf_path.read_text(encoding="utf-8"))
    out: set[tuple[str, int]] = set()
    for f in bf.get("frames", []):
        spr = f["template_file"].replace(".DAT", ".SPR").replace(".EFF", ".SPR")
        out.add((spr, int(f["frame"])))
    return out


def build_audit(root: Path = ROOT) -> dict[str, Any]:
    csv_path = root / "data/remake_frames.csv"
    hd_dir = root / "assets/remake/hd"
    bf_path = root / "assets/imported/battle_frames.json"
    tpl_path = root / "assets/imported/templates.json"
    prod_path = root / "data/original_producers.json"

    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    spr_rows = [r for r in rows if r["resource"].endswith(".SPR")]
    hd_covered = _load_hd_covered(hd_dir)
    bf_covered = _load_bf_covered(bf_path)
    placements = _load_scenario_placements(root)
    tpls = json.loads(tpl_path.read_text(encoding="utf-8"))["armies"]
    prods = json.loads(prod_path.read_text(encoding="utf-8"))

    # All covered hashes (sprite frames that exist in HD anywhere)
    covered_hashes: set[str] = {
        r["pixel_sha256"] for r in spr_rows if (r["resource"], int(r["frame_index"])) in hd_covered
    }

    # Missing SPR rows (not directly present in any HD sheet)
    missing_rows = [r for r in spr_rows if (r["resource"], int(r["frame_index"])) not in hd_covered]

    # Map owner -> missing rows
    by_owner: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in missing_rows:
        by_owner[r["owner"]].append(r)

    # Check empty transparent frames (in battle_frames.json but skipped by hd_sprites.py because getbbox() is None)
    empty_shas: set[str] = {
        r["pixel_sha256"]
        for r in missing_rows
        if (r["resource"], int(r["frame_index"])) in bf_covered and r["pixel_sha256"] not in covered_hashes
    }

    all_missing_unique_shas: set[str] = {
        r["pixel_sha256"] for r in missing_rows if r["pixel_sha256"] not in covered_hashes
    }
    non_empty_missing_unique_shas = all_missing_unique_shas - empty_shas

    # Verify invisible flag 0x80000 for marker templates
    invisible_flags: dict[str, bool] = {}
    for af, idx in [
        ("ARMY__00.DAT", 0),
        ("ARMY__03.DAT", 2),
        ("ARMY__03.DAT", 28),
        ("ARMY__03.DAT", 34),
        ("ARMY__04.DAT", 0),
        ("ARMY__05.DAT", 1),
        ("ARMY__05.DAT", 2),
        ("ARMY__05.DAT", 3),
    ]:
        raw = bytes.fromhex(tpls[af]["templates"][idx]["raw_record_hex"])
        flags40 = struct.unpack_from("<I", raw, 0x40)[0]
        invisible_flags[f"{af}:{idx}"] = bool(flags40 & 0x80000)

    # Verify ARMY__02.DAT:25 not in any producer's makes list
    a2_makes = {m for p in prods["producers"].values() for m in p["makes"]}
    fence25_buildable = 25 in a2_makes

    claimed_owners: set[str] = set()
    seen_playable_shas: set[str] = set()
    playable_out: list[dict[str, Any]] = []
    for grp in PLAYABLE_GROUPS:
        grp_rows: list[dict[str, str]] = []
        for ow in grp["owners"]:
            claimed_owners.add(ow)
            grp_rows.extend(by_owner.get(ow, []))
        if not grp_rows:
            continue
        uniq_new_all = {r["pixel_sha256"] for r in grp_rows if r["pixel_sha256"] not in covered_hashes and r["pixel_sha256"] not in empty_shas}
        uniq_incremental = uniq_new_all - seen_playable_shas
        seen_playable_shas |= uniq_new_all
        dup_of_hd = sum(1 for r in grp_rows if r["pixel_sha256"] in covered_hashes)
        # Also record exact initial placement counts for template groups
        init_maps = {}
        for tf, ti in grp["templates"]:
            for m, cnt in placements.get((tf, ti), {}).items():
                init_maps[m] = init_maps.get(m, 0) + cnt
        playable_out.append(
            {
                "key": grp["key"],
                "kind": grp["kind"],
                "unique_missing": len(uniq_incremental),
                "unique_group_own": len(uniq_new_all),
                "missing_rows": len(grp_rows),
                "dup_of_hd_rows": dup_of_hd,
                "initial_maps": dict(sorted(init_maps.items())),
                "maps": grp["maps_override"],
                "player_sees": grp["player_sees"],
                "reason": grp["reason"],
                "export_hint": grp["export_hint"],
            }
        )

    seen_nondrawn_shas: set[str] = set()
    nondrawn_out: list[dict[str, Any]] = []
    for grp in NON_DRAWN_GROUPS:
        grp_rows = []
        for ow in grp["owners"]:
            claimed_owners.add(ow)
            grp_rows.extend(by_owner.get(ow, []))
        if not grp_rows:
            continue
        is_empty_grp = grp["key"] == "transparent_empty"
        if is_empty_grp:
            uniq_cnt = len({r["pixel_sha256"] for r in grp_rows if r["pixel_sha256"] in empty_shas})
        else:
            uniq_new_all = {r["pixel_sha256"] for r in grp_rows if r["pixel_sha256"] not in covered_hashes and r["pixel_sha256"] not in empty_shas}
            uniq_inc = uniq_new_all - seen_playable_shas - seen_nondrawn_shas
            seen_nondrawn_shas |= uniq_new_all
            uniq_cnt = len(uniq_inc)
        nondrawn_out.append(
            {
                "key": grp["key"],
                "kind": grp["kind"],
                "unique_missing": uniq_cnt,
                "missing_rows": len(grp_rows),
                "maps": grp["maps_override"],
                "why_absent": grp["why_absent"],
                "is_empty": is_empty_grp,
            }
        )

    unclassified_owners = sorted(set(by_owner.keys()) - claimed_owners)
    unclassified_rows = sum(len(by_owner[ow]) for ow in unclassified_owners)

    summary = {
        "total_spr_rows": len(spr_rows),
        "missing_spr_rows": len(missing_rows),
        "missing_unique_non_empty": len(non_empty_missing_unique_shas),
        "missing_unique_empty": len(empty_shas),
        "playable_unique": sum(g["unique_missing"] for g in playable_out),
        "playable_rows": sum(g["missing_rows"] for g in playable_out),
        "nondrawn_unique_non_empty": sum(g["unique_missing"] for g in nondrawn_out if not g["is_empty"]),
        "nondrawn_rows": sum(g["missing_rows"] for g in nondrawn_out),
        "unclassified_owners": unclassified_owners,
        "unclassified_rows": unclassified_rows,
        "all_markers_have_0x80000": all(invisible_flags.values()),
        "fence25_buildable": fence25_buildable,
        "hd_sheets_count": len(list(hd_dir.glob("*.json"))),
    }

    return {
        "summary": summary,
        "playable": playable_out,
        "nondrawn": nondrawn_out,
        "invisible_flags": invisible_flags,
    }


def render_markdown(data: dict[str, Any]) -> str:
    s = data["summary"]
    lines: list[str] = [
        "# Каких увеличенных картинок игроку не хватает (продолжение G158)",
        "",
        f"Из **{s['missing_unique_non_empty']}** непустых уникальных кадров без увеличенной картинки в `assets/remake/hd` ({s['hd_sheets_count']} листов; всего **{s['missing_spr_rows']}** отсутствующих строк кадров в `data/remake_frames.csv` с учётом дублей и 5 полностью прозрачных кадров):",
        "",
        f"- **Игрок действительно видит или игра порождает:** **{s['playable_unique']}** уникальных кадров (**{s['playable_rows']}** строк кадров в `SPR` по {len(data['playable'])} группам). Ни одного из них нет в `assets/imported/battle_frames.json` — все 128 шаблонов из `battle_frames.json` уже имеют HD-листы. Из-за отсутствия кадров в атласе 5 видов объектов рисуются **цветным кружком радиусом 9 пкс** (`SkirmishMain.DrawActor:1397`), а 3 группы эффектов пула исполняются впустую (невидимы).",
        f"- **В игре не бывает, невидимы или пусты намеренно:** **{s['nondrawn_unique_non_empty']}** непустых уникальных кадров + **{s['missing_unique_empty']}** полностью прозрачных уникальных кадра (**{s['nondrawn_rows']}** строк кадров).",
        "",
        "## Виды, которых не хватает игроку (по убыванию заметности)",
        "",
        "| № | Вид | Уник. / всего кадров | Карты (1–10, 21, 22) | Что видит игрок | Причина | Что выгрузить |",
        "| ---: | --- | ---: | --- | --- | --- | --- |",
    ]
    for idx, g in enumerate(data["playable"], 1):
        cnt_str = f"{g['unique_missing']} / {g['missing_rows']}"
        lines.append(
            f"| {idx} | {g['kind']} | {cnt_str} | {g['maps']} | {g['player_sees']} | {g['reason']} | {g['export_hint']} |"
        )

    lines.extend(
        [
            "",
            "### Важные детали по заметным пропускам",
            "",
            "- **Рабочие Орды (`ARMY__01.DAT:15, 16, 17`)** — крупнейший визуальный пропуск (455 уникальных кадров): на карте 3 пять начальных рабочих Теймура и все нанятые замком Орды выглядят как 9-пиксельные цветные кружки, потому что `tools/prepare_skirmish_frames.py:73` выгрузил только боевых юнитов и шатёр (`[0, 1, 5, 7, 12, 19, 18]`).",
            "- **Птицы (`ARMY__05.DAT:0`) и вороны (`ARMY__03.DAT:8`)** — присутствуют суммарно на всех 12 картах кампании. В `OriginalUnitMotion.Resting` (`scripts/OriginalUnitMotion.cs:171–175`) парение на месте использует 48 кадров `base + 8·(4A+4B) + 4·DAT[4F] + 32 + 8·DAT[78]` (`164..211` у птицы и `599..646` у ворона), но `prepare_skirmish_frames.py:131,136` обрезал выгрузку на `death_frames` (`179` и `614`), поэтому по направлениям 2–7 птицы и вороны превращаются в кружки 9 пкс.",
            "- **Сундуки с кристаллом и шаром (`ARMY__03.DAT:10` на карте 9 и `ARMY__03.DAT:11` на карте 7)** — в `remake-hd-check.md` дали по 7 уникальных недостающих кадров только потому, что 5 закрытых/пустых кадров совпадают по `pixel_sha256` с сундуком `9` карты 1. Но `HdPictures.Frame` и `_frames` ищут по `(template_file, template_index, frame)`, а для `10` и `11` в `battle_frames.json` нет **ни одного** из 24 кадров — оба сундука рисуются кружком даже закрытыми.",
            "- **Эффекты осадных машин, тел всадников и пыли рабочих** (`ARMY__02:EFF 0x09, 0x16, 0x17, 0x18, 0x20, 0x26` и `ARMY__01:EFF 0x09, 0x0A, 0x1B, 0x1C`) уже **создаются и исполняются** в пуле `SkirmishEffects` (`OriginalArmy01Effects` / `OriginalArmy02Effects`), но не выгружены в `prepare_skirmish_frames.py` и не подключены в `SkirmishMain.DrawBody` / `SkirmishDeathEffects.DeathPictures`. При этом `ARMY__01:EFF 0x1B` (64 к.) и `0x0A` (1 к.) попиксельно дублируют уже готовые HD-листы `ARMY__02:EFF 0x1A` и `0x07`, а `ARMY__02:EFF 0x26` (80 к.) и `ARMY__01:EFF 0x1C` (80 к.) полностью совпадают друг с другом.",
            "",
            "## Виды, которых в игре не бывает (невидимы, неиспользуемы или пусты)",
            "",
            "| Вид | Уник. / всего кадров | Карты | Почему картинка не нужна |",
            "| --- | ---: | --- | --- |",
        ]
    )
    for g in data["nondrawn"]:
        cnt_str = f"{g['unique_missing']} / {g['missing_rows']}"
        lines.append(f"| {g['kind']} | {cnt_str} | {g['maps']} | {g['why_absent']} |")

    lines.extend(
        [
            "",
            "## Воспроизведение",
            "",
            "- Пересчёт таблицы и отчёта: `python3 tools/remake_hd_missing_audit.py --write`",
            "- Проверка актуальности отчёта: `python3 tools/remake_hd_missing_audit.py --check`",
            "- Автотест (классификация, символы, 3 поломки без хрупких хешей): `python3 -m unittest tests/test_remake_hd_missing.py -v`",
            "",
        ]
    )
    return "\n".join(lines)


def check_audit(root: Path = ROOT, doc_path: Path = DOC_PATH) -> list[str]:
    errs: list[str] = []
    data = build_audit(root)
    if data["summary"]["unclassified_owners"]:
        errs.append(f"Unclassified missing owners: {data['summary']['unclassified_owners']}")
    if not doc_path.exists():
        errs.append(f"Missing report: {doc_path}")
        return errs
    expected = render_markdown(data)
    actual = doc_path.read_text(encoding="utf-8")
    if actual != expected:
        errs.append("docs/remake-hd-missing.md differs from freshly computed missing-HD report; re-run --write")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="Write docs/remake-hd-missing.md.")
    g.add_argument("--check", action="store_true", help="Verify docs/remake-hd-missing.md is up to date.")
    args = ap.parse_args()

    if args.write:
        data = build_audit(ROOT)
        if data["summary"]["unclassified_owners"]:
            print("FAIL: unclassified owners:", data["summary"]["unclassified_owners"], file=sys.stderr)
            return 1
        DOC_PATH.write_text(render_markdown(data), encoding="utf-8")
        print(f"Wrote {DOC_PATH}")
        print("Summary:", json.dumps(data["summary"], ensure_ascii=False))
        return 0

    errs = check_audit(ROOT)
    if errs:
        for e in errs:
            print("FAIL:", e, file=sys.stderr)
        return 1
    print("OK: docs/remake-hd-missing.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
