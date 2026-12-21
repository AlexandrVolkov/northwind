#!/usr/bin/env python3
"""C118: per-map special objects, WRK entry points, loader/scheduler gaps and TRE inputs.

Uses G1/G11 read-only and corrects the known separate exit-loader omission by
checking the live source. Wiring is a static call-site audit, not a mission run.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
import scenario_load_audit as load
import wrk_wiring_audit as wiring

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/map-events.json"
DOC = ROOT / "docs/map-events.md"


def category(army, index):
    if army == "ARMY__01.DAT":
        return "пленник/тюрьма/порождение"
    if army == "ARMY__00.DAT":
        return {0: "лагерь/маяк", 1: "переключатель", 23: "переключатель", 24: "выход с уровня"}.get(
            index, "предмет/сценарный объект"
        )
    if 13 <= index <= 21:
        return "диалог/квест отшельника"
    if index in [1, 9, 10, 11, 24, 25, 26, 30, 33]:
        return "контейнер/порождение"
    if index in [2, 4, 5, 7, 12, 27, 29, 34, 36]:
        return "ловушка/дракон"
    if index in [3, 32]:
        return "фантом"
    return "сценарный маг/существо"


def collect():
    templates = json.loads((ROOT / "assets/imported/templates.json").read_text())["armies"]
    annotations = {
        r["id"]: r
        for r in json.loads((ROOT / "data/reverse_engineering/annotations.json").read_text())["regions"]
    }
    wires = {(r.army_dat, r.template_index): r for r in wiring.run_repo_audit()}
    tech = json.loads((ROOT / "data/original_tech.json").read_text())["armies"]
    rockfall = (ROOT / "scripts/SkirmishRockfall.cs").read_text()
    exit_loader = all(
        s in rockfall
        for s in [
            "o.TemplateIndex == ExitTemplate",
            "_trapKinds[record] = ExitKind",
            "OriginalObjectScripts.Exit(world, record, ah)",
        ]
    )
    maps = []
    for ma in load.audit_all_maps():
        path = ROOT / ma.scenario_path
        scenario = json.loads(path.read_text())
        by_object = {
            (o.slot_index, o.template_file, o.template_index, o.raw_x, o.raw_y): o for o in ma.objects
        }
        groups = {}
        instances = []
        for slot in scenario["slots"]:
            for obj in slot["objects"]:
                army, index = obj["template_file"], obj["template_index"]
                if army not in ["ARMY__00.DAT", "ARMY__03.DAT"] and not (
                    army == "ARMY__01.DAT" and index >= 19
                ):
                    continue
                key = (army, index)
                w = wires[key]
                origin = by_object[(slot["slot_index"], army, index, obj["raw_x"], obj["raw_y"])]
                loaders = list(origin.loaders)
                note = origin.reason_detail
                if key == ("ARMY__00.DAT", 24) and slot["slot_index"] in [6, 7] and exit_loader:
                    loaders.append("InitializeRockfalls/Exits")
                    note = "Отдельный загрузчик выхода; G1 не учитывал его."
                if key in [("ARMY__00.DAT", 15), ("ARMY__00.DAT", 28)]:
                    note += " GroundItem/TickGroundItems обслуживают SpawnGroundItem; начального загрузчика этих записей не найдено."
                if key not in groups:
                    ann = annotations.get(w.ann_id, {})
                    raw_template = bytes.fromhex(templates[army]["templates"][index]["raw_record_hex"])
                    entry = struct.unpack_from("<I", raw_template, 0x3B)[0]
                    if entry != w.wrk_offset:
                        raise ValueError("WRK entry disagreement")
                    groups[key] = dict(
                        army=army,
                        template=index,
                        name=w.name,
                        category=category(army, index),
                        entry=entry,
                        annotation=w.ann_id,
                        status=w.ann_status,
                        implementation=list(w.impl_files),
                        evidence=ann.get("evidence", []),
                        wiring=w.wiring_status,
                        wiring_note=w.wiring_note,
                        count=0,
                        loaded=0,
                        slots=set(),
                        cells=[],
                    )
                g = groups[key]
                g["count"] += 1
                g["loaded"] += int(bool(loaders))
                g["slots"].add(slot["slot_index"])
                g["cells"].append([obj["raw_x"] >> 5, obj["raw_y"] >> 5])
                raw = bytes.fromhex(obj["raw_record_hex"])
                instances.append(
                    dict(
                        army=army,
                        template=index,
                        slot=slot["slot_index"],
                        record_index=obj["record_index"],
                        reference=obj["runtime_reference"],
                        cell=[obj["raw_x"] >> 5, obj["raw_y"] >> 5],
                        owner=raw[3],
                        action14=raw[0x14],
                        health19=raw[0x19],
                        parameter22_26=raw[0x22:0x27].hex(),
                        loaders=loaders,
                        loader_note=note,
                        record_sha256=hashlib.sha256(raw).hexdigest(),
                    )
                )
        for g in groups.values():
            g["slots"] = sorted(g["slots"])
        tree_files = {f.replace(".DAT", ".TRE") for f in scenario["army_files"]}
        trees = [
            dict(
                file=a["file"],
                nodes=len(a["records"]),
                initial_unmet=sum(r["unmet"] != 0 for r in a["records"]),
                kinds=dict(sorted(Counter(r["kind"] & 127 for r in a["records"]).items())),
                sha256=a["sha256"],
            )
            for a in tech
            if a["file"] in tree_files
        ]
        maps.append(
            dict(
                map=ma.map_num,
                scenario=ma.scenario_path,
                scenario_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                slot_count=ma.slot_count,
                rival_slot=ma.rival_slot,
                all_objects=ma.total_count,
                special_objects=len(instances),
                groups=sorted(groups.values(), key=lambda g: (g["army"], g["template"])),
                instances=instances,
                trees=trees,
            )
        )
    source_files = sorted((ROOT / "scripts").glob("Skirmish*.cs"))
    return dict(
        format_version=1,
        exit_loader_corrected=exit_loader,
        wiring_source_sha256={
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files
        },
        maps=maps,
    )


def render(data):
    def safe(v):
        return str(v).replace("|", "\\|").replace("\n", " ")

    lines = [
        "# C118. События и специальные объекты карт",
        "",
        "[Аудитор](../tools/map_events_audit.py), [снимок](../tests/fixtures/map-events.json), "
        "[проверки](../tests/test_map_events_audit.py). G1/G11 импортируются только для чтения; их документы и инструменты не правились.",
        "",
        "Это инвентаризация сценарных записей всех карт 1–10, 21, 22 и статический поиск загрузчиков/вызовов. "
        "Она отделяет начальную загрузку от наличия перенесённой функции: ported у WRK не означает, что объект попал в сцену и его тик вызывается. "
        "Успехов диалога/прохождения из регулярного выражения не выводим. Полные тексты разговоров — отдельная задача Gemini G64.",
        "",
        "Координаты таблиц — клетки (raw X/Y >> 5). Все отдельные записи, владельцы, +14/+19 и необъяснённые байты +22..+26 "
        "сохранены в снимке с хешами. Это входы триггеров, а не выдуманные условия: смысл полей определяется конкретным WRK. "
        "Обычные войска/производственные здания других армий не дублируются как события.",
        "",
        "## Исправление ложного пропуска G1",
        "",
        f'Отдельный загрузчик выходов ARMY__00:24 обнаружен в текущем SkirmishRockfall: **{data["exit_loader_corrected"]}**. '
        "Оба выхода карты 10 помещаются в _rockfalls, получают ExitKind и тикаются через OriginalObjectScripts.Exit. "
        "Их невидимость (DAT 80000h) и отсутствие актёра в SceneryTemplates не означают отсутствия триггера. "
        "Нативный 3A9 каждые 64 такта проверяет прямоугольник и вызывает FS:1A3 с AL=3; прежний "
        "[оракул выхода](../tests/fixtures/obj-exit.json) уже существует. Его не переносили повторно.",
        "",
        "## Три приоритетных неподключённых случая",
        "",
        "| Случай | Карты / WRK | Проблема загрузки/тика | Нативный результат |",
        "|---|---|---|---|",
        "| Прикованный воин ARMY__01:20 | 2,22 / F64 | В слоте 6 не грузится как actor; Shackled не вызывается | После смерти и отсчёта до FAh освобождает ARMY__01:19 владельца 4, +31=8 |",
        "| Тюрьма ARMY__01:21 | 6 / FD1 | Нет загрузки слота 6; kind 28 исключён из расписания зданий | После разрушения создаёт тот же шаблон 19, +31=14h |",
        "| Шар прозрения ARMY__00:28 | 5 / 488→218 | Нет начальной загрузки в _groundItems; динамический SpawnGroundItem уже есть | AH=8 отдаёт предмет 10h и обнуляет груз/здоровье; объект гаснет до FAh и удаляется |",
        "",
        "[Три нативных сценария](../tools/verify_map_events.py), [48 случаев / 1536 снимков](../tests/fixtures/map-events-oracle.json), "
        "[C#](../tests/MapEventOracleChecks.cs), [шесть поломок](../tests/test_map_events_oracle.py). "
        "Использованы настоящие OBE-записи из MAP_2_07, MAP_22_07, MAP_6_07, MAP_5_07, проверенные по смещению в оригинальном файле. "
        "Разрушение/подбор в такты 0/7/15 — явный вход стенда, фазы счётчика 0/125, отказ/успех аллокатора и временно занятая клетка предмета. "
        "После удаления объект больше не тикается. Сверены запись, новый +31, AX выдачи и порядок служб.",
        "",
        "Граница: A758, удаление FS:15, D2D1/FS:157 и upkeep FS:8D — записанные службы. "
        "Проверяются аргументы/ответы и логика самих WRK; реальный бой, аллокатор/инициализация освобождённого воина, его дальнейшие действия "
        "и применение предмета 10h не входят. Ни один из этих мостов не получил новый статус ported. "
        "Примечание оригинала: тюрьма при первом флаге перерисовки сбрасывает +14 и ставит здоровье 14h, "
        "поэтому внешнее обнуление здоровья в такт 0 не разрушает её; четыре таких случая в фикстуре остаются живыми.",
        "",
        "## Сводка карт",
        "",
        "| Карта | Всего объектов | Специальных | Типов | Статически найдена загрузка |",
        "|---:|---:|---:|---:|---:|",
    ]
    for m in data["maps"]:
        lines.append(
            f'| {m["map"]} | {m["all_objects"]} | {m["special_objects"]} | {len(m["groups"])} | {sum(g["loaded"] for g in m["groups"])} |'
        )
    for m in data["maps"]:
        lines += [
            "",
            f'## Карта {m["map"]}',
            "",
            f'Сценарий: `{m["scenario"]}`; участников {m["slot_count"]}, выбранный портом соперник {m["rival_slot"]}.',
            "",
            "| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |",
            "|---|---|---|---:|---|---|",
        ]
        for g in m["groups"]:
            impl = ", ".join(f"[{Path(p).name}](../{p})" for p in g["implementation"] if p.endswith(".cs"))
            cells = "; ".join(",".join(str(v) for v in cell) for cell in g["cells"])
            lines.append(
                f'| {safe(g["name"])} / {g["category"]} | {g["army"]}:{g["template"]} | {g["entry"]:X} / {g["status"]} | '
                f'{g["count"]}/{g["loaded"]} | {g["slots"]}; {cells} | {g["wiring"]}: {safe(g["wiring_note"])} {impl} |'
            )
        lines += [
            "",
            "Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): "
            + "; ".join(
                f'{t["file"]}: {t["nodes"]} узлов, {t["initial_unmet"]} исходных ненулевых unmet'
                for t in m["trees"]
            )
            + ".",
            "",
        ]
        missing = [o for o in m["instances"] if not o["loaders"]]
        if missing:
            lines += ["Не найдена начальная загрузка:", ""]
            for o in missing:
                lines.append(
                    f'- `{o["army"]}:{o["template"]}` слот {o["slot"]}, запись {o["record_index"]}, клетка {o["cell"]}: {safe(o["loader_note"])}'
                )
    lines += [
        "",
        "## Что сделать Claude",
        "",
        "1. В SkirmishScenery.InitializeScenery/SceneryTemplates включить ARMY__01:20/21 из нейтрального слота 6; "
        "прикованного воина вести OriginalObjectScripts.Shackled, тюрьму — OriginalBuildingScripts.Run kind 28. "
        "Создание 19-го шаблона после разрушения должно идти через существующий A758/пул с владельцем 4 и точным +31.",
        "2. В загрузчике исходных предметов использовать уже существующий GroundItem/_groundItems для ARMY__00:15/28 "
        "(болезнь карты 4 и шар карты 5). SpawnGroundItem обрабатывает только динамическое появление и не заменяет чтение OBE. "
        "Не повторять AH=0 без проверки: сценарные записи уже инициализированы оригиналом.",
        "3. Проверить отсутствующий начальный фантом ARMY__03:3 карты 1 отдельно от динамического создания через заклинание. "
        "Код FAE3A/OriginalPhantom уже сверен; наличие этого кода само по себе не загружает исходную запись.",
        "4. Деревья: InitializeAi по-прежнему выдаёт большинству слотов TRE армии 2, орде — армии 1. "
        "Список файлов SCN и узлы в этом отчёте — данные оригинала, а не доказательство корректного дерева каждого участника. "
        "Подключать по реальной армии/роли и порядку загрузчика; проверить условия OriginalTechRules.Complete и исследования.",
        "",
        "После подключения повторить map-event-oracle, campaign-walk и проверки соответствующих диалогов/предметов. "
        "Это перечисление сценарных входов и статических связей; прохождение всех событий, сроки/частоты полного кадра "
        "и неизвестные поля не объявляются проверенными. Файлы Claude и Gemini не правились.",
        "",
        "Обновление: `python tools/map_events_audit.py --write`; актуальность: `--check`.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    data = collect()
    raw = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    doc = render(data)
    if a.write:
        FIXTURE.write_text(raw, encoding="utf-8")
        DOC.write_text(doc, encoding="utf-8")
    if a.check and (FIXTURE.read_text() != raw or DOC.read_text() != doc):
        raise SystemExit("C118 map-event report is stale")
    print(f'{len(data["maps"])} maps / {sum(m["special_objects"] for m in data["maps"])} special objects')
