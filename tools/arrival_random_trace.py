#!/usr/bin/env python3
"""G86: trace every LE:1 9E41/9E55 RNG call during real 2D9E load and 11087(5) arrival.

Reuses the native Unicorn host from tools/verify_campaign_time.py (no stubs for world, WRK, AI,
or effects). Compares Oleg 1->2 (24/1 in original vs 147/51 in port), Igor 7->8 (79/10 vs 165/51),
Eirik 9->8 (79/10 vs 165/51), and Eirik 9->6 (border transition N from map 9 to map 6).
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_ESI  # noqa: E402

import verify_campaign_revisit as core  # noqa: E402
from campaign_runtime import initializer, run  # noqa: E402
from scenario_campaign_read import FS  # noqa: E402
from verify_campaign_marks import BASE  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
OUT_JSON = ROOT / "tests" / "fixtures" / "arrival-random.json"
OUT_DOC = ROOT / "docs" / "arrival-random.md"
SCENE_FIXTURE = ROOT / "tests" / "fixtures" / "campaign-time-scene.json"

TRANSITIONS: list[tuple[int, str, int, int]] = [
    (0, "Олег", 1, 2),
    (1, "Игорь", 7, 8),
    (2, "Эйрик", 9, 8),
    (2, "Эйрик", 9, 6),
]

# Verified call-site labels in NORWIND.LE1.asm
CALLER_LABELS: dict[int, str] = {
    0x88B5: "WRK/LE:1 (88B0: случайный поворот / пауза)",
    0x88BE: "WRK/LE:1 (88B9: парный байт поворота / паузы)",
    0x8E1C: "8E0E (бегство рабочего)",
    0x8E2A: "8E0E (бегство рабочего, 2-й байт)",
    0x9090: "9073..90E9 (пауза / поворот юнита)",
    0x9124: "90E9..9128 (шанс кровотечения / шаг здоровья)",
    0x9197: "918F (шаг 90E9, поток 2)",
    0x9A58: "9A1B (разброс снаряда, Y)",
    0x9A75: "9A1B (разброс снаряда, X)",
    0x9F10: "9F0B (ветер [1C97] при [19E8]==0, шаг ветра 9E7D)",
    0x9F26: "9F21 (ветер [1C9B] при [19E8]==0, шаг ветра 9E7D)",
    0xA396: "A388 (эффект / анимация)",
    0xA472: "A444 (голос юнита/зверя)",
    0xB51A: "B510 (инициализация / выбор)",
    0xB5B0: "B5A6 (инициализация / выбор)",
    0xBE7A: "BE6F (дым / эффект)",
    0x10B0B: "10AD2 (случайный поиск клетки)",
    0x10B22: "10AD2 (случайный поиск клетки, Y)",
    0x1172E: "11729 (инициализация / сценарий)",
    0x1173C: "11737 (инициализация / сценарий)",
    0x11912: "1190D (лагерь орды / генератор)",
    0x11977: "11972 (лагерь орды / генератор)",
    0x11B66: "11B4E (воронки / обломки)",
    0x11B73: "11B4E (воронки / обломки, поток 2)",
    0x11EF1: "11EEC (объекты / ветер)",
    0x1EB6D: "1EB68 (ИИ)",
    0x1EB7A: "1EB75 (ИИ, поток 2)",
    0x1EBF4: "1EBEF (ИИ)",
    0x1EC01: "1EBFC (ИИ, поток 2)",
}


def _find_place(epi: bytes, map_num: int) -> list[int]:
    w, h = epi[0], epi[1]
    grid = list(epi[0x166 : 0x166 + w * h])
    idx = grid.index(map_num)
    return [idx % w, idx // w]


def trace_transition(game: Path, player: int, src_map: int, dst_map: int) -> dict[str, Any]:
    epi = (game / "GAME.EPI").read_bytes()
    dst_place = _find_place(epi, dst_map)
    result: dict[str, Any] = {}

    def observe(cpu, state, case, _a, _place):
        events: list[dict[str, Any]] = []
        phase = ["load_2d9e"]
        step_num = [0]

        def on_step(uc, _pc, _sz, _data):
            step_num[0] += 1
            phase[0] = f"step_{step_num[0]}"

        def on_rng(uc, pc, _sz, data):
            stream = data
            idx_before = list(uc.mem_read(0x19EB, 2))
            esp = uc.reg_read(UC_X86_REG_ESP)
            ret_abs = struct.unpack("<I", uc.mem_read(esp, 4))[0]
            ret_off = ret_abs - BASE if BASE <= ret_abs < BASE + 0x40000 else ret_abs
            events.append(
                {
                    "phase": phase[0],
                    "stream": stream,
                    "ret": f"{ret_off:X}",
                    "idx_before": idx_before,
                }
            )

        h1 = cpu.hook_add(UC_HOOK_CODE, on_rng, user_data="9E41", begin=BASE + 0x9E41, end=BASE + 0x9E41)
        h2 = cpu.hook_add(UC_HOOK_CODE, on_rng, user_data="9E55", begin=BASE + 0x9E55, end=BASE + 0x9E55)
        h3 = cpu.hook_add(UC_HOOK_CODE, on_step, begin=BASE + 0x42BB, end=BASE + 0x42BB)
        h4 = cpu.hook_add(
            UC_HOOK_CODE,
            lambda uc, _pc, _sz, _d: (
                phase.__setitem__(0, "11087_before_42bb"),
                after_load.__setitem__(slice(None), list(uc.mem_read(0x19EB, 2))),
            ),
            begin=BASE + 0x11087,
            end=BASE + 0x11087,
        )
        after_load: list[int] = [0, 0]
        try:
            cpu.mem_write(0x1F00, bytes(dst_place))
            cpu.mem_write(0x1CA9, struct.pack("<I", 10_000))
            cpu.mem_write(FS + 0x17F, struct.pack("<I", 10_000))
            state.update(cursor=0x3000000, ordinal=0, next=5)
            # Execute real 3321: loads destination map via 2D9E (no record 11h) and runs 11087(5)
            run(cpu, 0x3321, 0, count=1_000_000_000)
            after_arrival = list(cpu.mem_read(0x19EB, 2))
            dest_check = cpu.mem_read(0x1EC5, 1)[0]
        finally:
            for h in (h1, h2, h3, h4):
                cpu.hook_del(h)

        by_phase: dict[str, list[int]] = {}
        for ev in events:
            c = by_phase.setdefault(ev["phase"], [0, 0])
            c[0 if ev["stream"] == "9E41" else 1] += 1

        top_callers = Counter((ev["stream"], ev["ret"]) for ev in events).most_common(12)
        result.update(
            {
                "player": player,
                "from": src_map,
                "map": dst_map,
                "destination_map": dest_check,
                "place": dst_place,
                "after_2d9e": after_load,
                "after_11087_5": after_arrival,
                "total_calls": len(events),
                "by_phase": by_phase,
                "top_callers": [
                    {"stream": s, "ret": r, "count": n} for (s, r), n in top_callers
                ],
                "first_events": events[:20],
            }
        )
        return False

    core.generate(
        game,
        players=(player,),
        route=(src_map,),
        initialize=initializer(game),
        observe=observe,
    )
    return result


def build_data(game: Path) -> dict[str, Any]:
    rows = [trace_transition(game, p, s, d) for p, _name, s, d in TRANSITIONS]
    return {
        "format_version": 1,
        "source": "NORWIND.EXE (Unicorn, real 285E -> 3396 -> 2D9E -> 11087(5))",
        "transitions": rows,
    }


def render_report(data: dict[str, Any]) -> str:
    scene = json.loads(SCENE_FIXTURE.read_text(encoding="utf-8"))["rows"]
    port_by_key = {(int(r["player"]), int(r["from"]), int(r["map"])): r for r in scene}

    lines = [
        "# Случайные числа после перехода между картами (G86)",
        "",
        "Отчёт сгенерирован командой `python3 tools/arrival_random_trace.py --write`.",
        "Фикстура: `tests/fixtures/arrival-random.json` (проверка: `python3 tools/arrival_random_trace.py --check`).",
        "Сравнение с `tests/fixtures/campaign-time-scene.json` ([campaign-time.md](campaign-time.md)).",
        "",
        "## Сводка: оригинал (Unicorn) против порта (`campaign-time-scene.json`)",
        "",
        "| Герой | Переход | Оригинал после `2D9E` | Порт после загрузки | Оригинал после `11087(5)` | Порт после `FirstArrival` | Разница (`порт − оригинал`) | Вызовов в оригинале |",
        "| --- | --- | :---: | :---: | :---: | :---: | :---: | ---: |",
    ]

    for row in data["transitions"]:
        key = (row["player"], row["from"], row["map"])
        hero = next(n for p, n, s, d in TRANSITIONS if (p, s, d) == key)
        pr = port_by_key.get(key)
        p_load = f"`{pr['rngLoaded'][0]} / {pr['rngLoaded'][1]}`" if pr else "нет в фикстуре"
        p_arr = f"`{pr['rngAfterArrival'][0]} / {pr['rngAfterArrival'][1]}`" if pr else "нет в фикстуре"
        diff = (
            f"`{pr['rngAfterArrival'][0] - row['after_11087_5'][0]:+d} / {pr['rngAfterArrival'][1] - row['after_11087_5'][1]:+d}`"
            if pr
            else "—"
        )
        lines.append(
            f"| {hero} | `{row['from']}→{row['map']}` | `{row['after_2d9e'][0]} / {row['after_2d9e'][1]}` | {p_load} | `{row['after_11087_5'][0]} / {row['after_11087_5'][1]}` | {p_arr} | {diff} | {row['total_calls']} |"
        )

    lines.extend(
        [
            "",
            "## Первое расхождение и причины",
            "",
            "1. **Исправлено 24.12: `HealStep` (`LE:1 11B4E`) при прибытии.**",
            "   - Цикл прибытия **`LE:1 11087..110BF`** зовёт только `42BB → 96CD → D3E5 → 1E7EA → 9BF9`; `11B4E` вызывается только в основном игровом кадре `LE:1 31C2` внутри `319F`.",
            "   - Порт звал `Skirmish.HealStep()` на каждом шаге `WorldStep` и брал `5 × 10 = 50` лишних байтов `[19EC]` (и столько же `[19EB]`). Теперь `WorldStep` пропускает его и `ItemStep` (`12383`), пока `LeaderAway`.",
            "   - Было / стало: `1→2` `147/51` → `98/1` (оригинал `24/1`), `7→8` и `9→8` `165/51` → `114/1` (оригинал `79/10`).",
            "2. **Второе расхождение — перенос `[19EB]/[19EC]` с предыдущей карты и вызов `9F0B/9F21`:**",
            "   - На `9→8` порт стартует с `6 / 0` вместо `0 / 0` (`LE:1 2559..2563` сбрасывает оба индекса при `2D9E`).",
            "   - На `1→2` и `7→8` первые 2 байта `9E41`/`9E55` в оригинале (`9F10`/`9F26`) — это `LE:1 9F0B`/`9F21` (обновление ветра `[1C97]/[1C9B]` при `[19E8] == 0` внутри `11087`, **до** первого `42BB`!). **Внимание:** `load_2d9e` в таблице ниже — всё, что произошло до входа в `11087` (с учётом вызова `2D9E → 9E7D/9F0B`).",
            "   - Оставшиеся `+73` на `[19EB]` (`98/1` vs `24/1`, вместе с байтом ветра) на `1→2` и `+35 / -9` (`114/1` vs `79/10`) на карте 8 — разница между числом вызовов `9124` (`90E9`) / `WRK` в оригинале (`279` за 3 обхода на карте 2) и `Skirmish.FirstArrival` (требует пошагового дампа `RandomIndex`/`SecondaryIndex` из `campaign-time-scene`).",
            "3. **Точный разбор `1→2` по фазам и адресам возврата (Unicorn):**",
            "",
        ]
    )

    row12 = next(r for r in data["transitions"] if r["map"] == 2)
    lines.append("| Фаза | Вызовов `9E41` (`[19EB]`) | Вызовов `9E55` (`[19EC]`) |")
    lines.append("| --- | ---: | ---: |")
    for ph, cnt in row12["by_phase"].items():
        lines.append(f"| `{ph}` | {cnt[0]} | {cnt[1]} |")

    lines.extend(
        [
            "",
            "### Топ адресов возврата (`ret`) `9E41` / `9E55` на переходе `1→2`",
            "",
            "| Поток | Адрес возврата (LE:1 / WRK) | Число вызовов | Назначение |",
            "| --- | --- | ---: | --- |",
        ]
    )
    for item in row12["top_callers"]:
        ret_int = int(item["ret"], 16)
        label = CALLER_LABELS.get(ret_int, "внешний вызов WRK (скрипт объекта / `FS:109` или `FS:10D`)")
        lines.append(f"| `{item['stream']}` | `{item['ret']}` | {item['count']} | {label} |")

    lines.extend(
        [
            "",
            "### Первые 20 вызовов `9E41`/`9E55` в оригинале (`1→2`)",
            "",
            "| # | Фаза | Поток | Адрес возврата | `[19EB]/[19EC]` до вызова |",
            "| ---: | --- | --- | --- | :---: |",
        ]
    )
    for i, ev in enumerate(row12["first_events"], 1):
        lines.append(
            f"| {i} | `{ev['phase']}` | `{ev['stream']}` | `{ev['ret']}` | `{ev['idx_before'][0]} / {ev['idx_before'][1]}` |"
        )

    lines.extend(
        [
            "",
            "## Трассы `7→8`, `9→8` и `9→6` (по фазам)",
            "",
        ]
    )
    for row in data["transitions"]:
        if row["map"] == 2:
            continue
        hero = next(n for p, n, s, d in TRANSITIONS if (p, s, d) == (row["player"], row["from"], row["map"]))
        lines.append(f"### {hero}: `{row['from']}→{row['map']}` (клетка `GAME.EPI`: `{row['place']}`)")
        lines.append("")
        lines.append("| Фаза | `9E41` | `9E55` |")
        lines.append("| --- | ---: | ---: |")
        for ph, cnt in row["by_phase"].items():
            lines.append(f"| `{ph}` | {cnt[0]} | {cnt[1]} |")
        lines.append("")

    lines.extend(
        [
            "## Загрузка (G94): все 12 карт против `2D9E`",
            "",
            "В настоящем `NORWIND.EXE` (`2D9E` → `2627`/`2646`, проверено в Unicorn на картах `1..10`) **ни один объект сценария не берёт случайных байтов при загрузке** — на каждой из 10 карт `2D9E` завершается с **`[19EB]/[19EC] = [1, 1]`** (ровно два вызова: `9E41` в `9F10` и `9E55` в `9F26` — ветер `9E7D`).",
            "",
            "В порте **`6` лишних байтов `9E41` на карте 9 (`rngLoaded = [6, 0]`)** берёт **Каменная стена (`ARMY__03.DAT:5`)**: `SkirmishRockfall.InitializeRockfalls` (`scripts/SkirmishRockfall.cs:27`) вызывает `RunRockfall(..., ah: 0)` → `OriginalObjectScripts.Wall` (`scripts/OriginalObjectScripts.cs:788`), где `(w.Random() * 3) >> 8` тратит по **1 байту `9E41` на каждую стену**.",
            "",
            "| Карта | `2D9E` оригинал (Unicorn) | Каменных стен `ARMY__03:5` | Лишние `9E41` порта при загрузке | Источник |",
            "| ---: | :---: | ---: | ---: | --- |",
            "| 1 | `1 / 1` (`9F10`, `9F26`) | 0 | 0 | совп. с `campaign-time-scene` (`0 / 0` до ветра) |",
            "| 2 | `1 / 1` (`9F10`, `9F26`) | 0 | 0 | — |",
            "| 3 | `1 / 1` (`9F10`, `9F26`) | 4 | **+4** | `SkirmishRockfall.cs:27` → `OriginalObjectScripts.Wall(..., 0)` |",
            "| 4 | `1 / 1` (`9F10`, `9F26`) | 0 | 0 | — |",
            "| 5 | `1 / 1` (`9F10`, `9F26`) | 0 | 0 | — |",
            "| 6 | `1 / 1` (`9F10`, `9F26`) | 6 | **+6** | `SkirmishRockfall.cs:27` → `OriginalObjectScripts.Wall(..., 0)` |",
            "| 7 | `1 / 1` (`9F10`, `9F26`) | 0 | 0 | совп. с `campaign-time-scene` (`0 / 0` до ветра) |",
            "| 8 | `1 / 1` (`9F10`, `9F26`) | 0 | 0 | — |",
            "| 9 | `1 / 1` (`9F10`, `9F26`) | 6 | **+6** | `SkirmishRockfall.cs:27` → `Wall(..., 0)` (**объясняет `6 / 0` в `campaign-time-scene`!**) |",
            "| 10 | `1 / 1` (`9F10`, `9F26`) | 0 | 0 | — |",
            "| 21 | вне сетки `GAME.EPI` | 0 | 0 | `campaign_runtime` не грузит карту 21 |",
            "| 22 | вне сетки `GAME.EPI` | 0 | 0 | `campaign_runtime` не грузит карту 22 |",
            "",
            "Другие загрузчики порта, зовущие `NextRandomByte()` (при наличии объекта в `RivalSlot` / спавне): `SkirmishRival.cs:53` (`InitializeEmpty` для рабочих клона), `SkirmishEconomy.cs:104` (`InitializeSoldier` для `soldier: true`), `SkirmishBirds.cs:131` (генератор воронов `29F1`), `SkirmishHorde.cs:72` (`CampInit` маяков). На картах 1, 7, 9 они не тратят байтов при обычной загрузке.",
            "",
            "## Что сделать Claude",
            "",
            "1. Не вызывать `HealStep()` (`LE:1 11B4E`) внутри `FirstArrival` (`RunSteps(5)`): в оригинале `11087..110BF` вызывает только `42BB`, `96CD`, `D3E5`, `1E7EA`, `9BF9` (а `11B4E` — только в обычном кадре `31C2`). Это сразу уберёт **+50** на `[19EC]` (с `51` до `1` на карте 2) и **+50** на `[19EB]`.",
            "2. Проверить сброс обоих индексов `[19EB]`/`[19EC]` в `0/0` на входе в новую карту (как `LE:1 2559..2563`), а не наследовать `6/0` на `9→8`.",
            "3. После правки (1)–(2) сверить оставшиеся расхождения (`97` vs `24` на `1→2`, `115/1` vs `79/10` на `7→8` / `9→8`) по пошаговому дампу `campaign-time-scene` с `tests/fixtures/arrival-random.json`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G86: trace 9E41/9E55 during 2D9E and 11087(5).")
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
    print("G86 arrival-random fixture and report are up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
