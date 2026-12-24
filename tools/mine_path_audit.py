#!/usr/bin/env python3
"""Reproducible audit of the worker mine path (command 60h, WRK 7F5/9ED state 4 -> LE:1 86B6) vs C# port (G10)."""

from __future__ import annotations

import argparse
import sys
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
DEFAULT_DOC = ROOT / "docs" / "mine-path-audit.md"


@dataclass(frozen=True)
class MineComponent:
    step: str
    orig_module: str
    orig_addr: str
    orig_name: str
    fields_changed: str
    status: str           # "перенесено и подключено" | "перенесено (под адаптером)" | "адаптер порта" | "не перенесено / ловушка"
    cs_file: str
    cs_symbol_pattern: str
    cs_label: str
    notes: str


MINE_COMPONENTS: tuple[MineComponent, ...] = (
    MineComponent(
        "1. Приказ ИИ `60h`",
        "LE:1",
        "0x1F701..0x1F719",
        "AI ore assignment (1F653): проверка `[mine+24] > 0`, `+1C = mine`, `+14 = (+14 & 7) | 60h`",
        "`+1C` (mine), `+14` (`|= 60h`)",
        "перенесено и подключено",
        "scripts/SkirmishActionWorld.cs",
        r"internal bool RecordLed\(",
        "RecordLed (RecordWorkerStep)",
        "ИИ пишет `+1C` и `+14 |= 60h`, дальше рабочего ведёт `8227` (24.12, с обоими ИИ). `EnemyWorkerCommand` удалён.",
    ),
    MineComponent(
        "2. Приказ игрока",
        "LE:1",
        "0x500D / 0xB6xx",
        "Правый клик по шахте: `+1C = mine`, `+14 = (+14 & 7) | 60h`",
        "`+1C`, `+14`, `+15`, `+30`, `+32`",
        "перенесено (под адаптером)",
        "scripts/SkirmishMining.cs",
        r"public bool WorkMine\(",
        "WorkMine",
        "С 24.12 пишет только `+1C` и `60h`, как `53D3`. Адаптер: берёт лишь свою «Шахту», `53D3` владельца не проверяет.",
    ),
    MineComponent(
        "3. Переключение состояния",
        "LE:1",
        "0x8227..0x8270",
        "Диспетчер состояний юнита (`FS:E1`): при `ZF=1` обработчика `(+14 >> 3) & 7 → +14`, `+15=0`, `+30=0`",
        "`+2E++`, `+14 = 4`, `+15 = 0`, `+30 = 0`",
        "перенесено и подключено",
        "scripts/SkirmishActionWorld.cs",
        r"OriginalUnitActions\.F8227\(",
        "OriginalBrainUpdate → OriginalUnitActions.F8227",
        "Ведёт всех рабочих (`RecordLed`, 24.12).",
    ),
    MineComponent(
        "4. Ловушка `actor.Target` ↔ `+1C`",
        "C# порт",
        "—",
        "В оригинале нет отдельного `actor.Target` поверх `+1C`",
        "`+1C`, `+14 |= 50h`",
        "не перенесено / ловушка",
        "scripts/SkirmishActionWorld.cs",
        r"if \(actor\.Target != 0 && BitConverter\.ToUInt32\(actor\.Record, 0x1c\) != actor\.Target\)",
        "OriginalBrainUpdate (синхронизация Target ↔ +1C)",
        "Опасность для прямого `60h`: строка 131 копирует `+1C` в `actor.Target`; если позже ИИ сменит `+1C` на новую шахту с `60h`, строка 114–115 перетрёт `+1C` обратно и запишет `+14 |= 50h` (атака)!",
    ),
    MineComponent(
        "5. Таблица 7F5 / 9ED (сост. 4)",
        "ARMY__02.WRK",
        "0x7F5 / 0x8C2, 0x9ED / 0xA95",
        "Слот 4 таблицы `7F5` (пустой, `DAT[3B]=7F5`) и `9ED` (носильщик руды, `DAT[3B]=9ED`): `jmp fs:[0x11d]` → `86B6`",
        "`DAT[3B]` выбирает обработчики",
        "перенесено и подключено",
        "scripts/SkirmishActionWorld.cs",
        r"private bool OreScript\(SkirmishActor actor\)",
        "WorkerHandlers[4] / OreCarrierHandlers[4]",
        "Слот 4 указывает на `OreHandler` (`86B6`); флага порта `MineJob` больше нет (24.12).",
    ),
    MineComponent(
        "6. Контроллер фаз рудокопа",
        "LE:1",
        "0x86B6..0x877E",
        "Фазы `+15`: 0 (`+32=+1C`), 1 (к шахте `+32`), 2 (поиск замка `C439` и подход), 3 (`8B0F` + пауза 256 тиков по `+30`)",
        "`+15`, `+1C`, `+30`, `+32`, возврат `ZF`",
        "перенесено и подключено",
        "scripts/OriginalOreRules.cs",
        r"public static bool CarrierStep\(",
        "OriginalOreRules.CarrierStep (вызов в SkirmishActionWorld:OreHandler)",
        "Полностью сверен (`ore-extraction.json`) и вызван напрямую из `SkirmishActionWorld` (`case OreHandler`).",
    ),
    MineComponent(
        "7. Распаковка подсостояний",
        "LE:1",
        "0x8D89..0x8DAF",
        "Распаковка нибблов `+2D`, `+30`, `+15` (`DL/DH`, `CL/CH`, `AL/AH`)",
        "чтение `+15`, `+2D`, `+30`",
        "перенесено и подключено",
        "scripts/OriginalOreRules.cs",
        r"switch \(worker\[0x15\] & 15\)",
        "OriginalOreRules.CarrierStep / OriginalWorkerApproach.Step",
        "Встроено в сверенные ядра `OriginalOreRules` и `OriginalWorkerApproach`.",
    ),
    MineComponent(
        "8. Подход и рукопожатие со зданием",
        "LE:1",
        "0x8F70..0x902E",
        "`8A7F` (проверка `AH=5`), `8DB0` (точка входа), `8CA1` (запрос ходьбы `20h`), `8BEA` (поворот), `+17 |= 40h` на шахте/замке и рабочем, счётчик ожидания `+30` (`F3 → 03`)",
        "`+17` (бит `40h`), `+22/+23`, `+2D`, `+30` (`0x91 → 2 → 0xF3`)",
        "перенесено и подключено",
        "scripts/SkirmishMining.cs",
        r"public OreApproach Approach\(",
        "MiningWorld.Approach → OriginalWorkerApproach.Step",
        "Запрос ходьбы `8CA1` пишет `+2D |= 20h`, маршрут ищет `7FA7`.",
    ),
    MineComponent(
        "9. Проверка допуска `AH=5`",
        "ARMY__02.WRK",
        "0x593..0x5B3 (шахта), 0x13B..0x157 (замок)",
        "Шахта: `DAT[40] & 1000h || (DAT[40] & F00h) == 300h`; замок: свой владелец и `DAT[40] & 20000h`",
        "только чтение",
        "перенесено и подключено",
        "scripts/OriginalOreRules.cs",
        r"public static bool MineAccepts\(",
        "OriginalOreRules.MineAccepts / CastleAccepts",
        "Вызывается из `MiningWorld.Approach`.",
    ),
    MineComponent(
        "10. Поиск замка-приёмника",
        "LE:1",
        "0xC439..0xC4CC",
        "Поиск ближайшего здания владельца с `EAX=0x508`, `EBX=0xF08` (замок)",
        "`+1C = замок` (в `8741`)",
        "перенесено и подключено",
        "scripts/SkirmishMining.cs",
        r"public uint FindReceiver\(",
        "MiningWorld.FindReceiver → OriginalWorkerDelivery.FindReceiver",
        "Также перенесён оригинальный `OriginalUnitActions.FC439` (`SkirmishActionWorld.cs:220`).",
    ),
    MineComponent(
        "11. Шаг в сторону при неудаче",
        "LE:1",
        "0x8B0F..0x8B36",
        "Случайный сдвиг от входа (`A38A`/`9E41`/`7A36`), запрос `20h`, пинок блокирующего `+17 |= 20h`",
        "`+22/+23`, `+2D |= 20h`, `+28 = FFFFFFFFh` (`8120`)",
        "перенесено и подключено",
        "scripts/SkirmishMining.cs",
        r"public void StepAside\(",
        "MiningWorld.StepAside → OriginalUnitActions.F8B0F",
        "Вызывает перенесённый `F8B0F`; запасной перебор 8 соседей удалён 24.12.",
    ),
    MineComponent(
        "12. Выдача мешка руды шахтой",
        "LE:1 + ARMY__02.WRK",
        "0xB47F (`FS:65`) → 0x123D3 → WRK 0x851..0x8FC",
        "Шахта снимает `+17 &= BFh`, выдаёт `+31 = 1|2`, меняет `+0E = 8` (`DAT[3B]=9ED`), `+0F = 13h`, списывает `100` из `[mine+24]`, истощает тайл (`B502`)",
        "`+0E = 8`, `+0F = 13h`, `+17 &= BFh`, `+31 = 1|2`, `[mine+24] -= 100`, `DAT[3B] → 9ED`",
        "перенесено и подключено",
        "scripts/SkirmishMining.cs",
        r"internal void MineExtract\(",
        "MineExtract → OriginalOreRules.Extract + Grant",
        "Вызывается из скрипта шахты (`ARMY__02 k 13`, состояние 0).",
    ),
    MineComponent(
        "13. Сдача руды в замке",
        "LE:1",
        "0xCC7B (`FS:121`) → 0x1243A → 0x11EB0/0x11ECB",
        "Замок снимает `+17 &= BFh`, начисляет `+100` золота (`+20`/`+1A08`) или металла (`+18`/`+1A0C`), обнуляет `+31 = 0`",
        "`+17 &= BFh`, `+31 = 0`, ресурсы +100",
        "перенесено и подключено",
        "scripts/SkirmishMining.cs",
        r"internal void CastleReceive\(",
        "CastleReceive → OriginalOreRules.CastleReceive + Credit",
        "Вызывается из скрипта замка (`FS:121`).",
    ),
    MineComponent(
        "14. Возврат носильщика `9ED → 7F5`",
        "ARMY__02.WRK",
        "0xA37..0xA43, 0xA75..0xAC8",
        "До `8227`: при `+19 <= 0 || +31 == 0` вызывает `A9B` → `+0E = 0Ah` (`DAT[3B]=7F5`), `+0F = 3Fh`, сохраняет `+14/+15`; в состоянии 0 (`A75`) при `+31 != 0 && +2E == 0` ставит `+14 |= 60h`; при гибели с грузом (`+31 != 0`) роняет мешок `26h` (`FS:19`)",
        "`+0E = 0Ah`, `+0F = 3Fh`, `+20 = FFh`, `+2E = rnd`, `DAT[3B] → 7F5`, сохр. `+14/+15`",
        "перенесено (под адаптером)",
        "scripts/SkirmishActionWorld.cs",
        r"OriginalOreRules\.ReturnEmpty\(",
        "RecordWorkerStep / OriginalCarrierRules.Return",
        "`ReturnEmpty` в `RecordWorkerStep` работает для живого пустого носильщика, но в `OriginalOreRules.ReturnEmpty` ветка сброса мешка `+31 != 0` бросает `ArgumentException` (полный сброс `26h` есть только в `OriginalCarrierRules.Return`, вызываемом из `CarrierZero`, но не при смерти носильщика до `8227`).",
    ),
    MineComponent(
        "15. Рабочие орды `ARMY__01`",
        "ARMY__01.WRK",
        "0x896..0x920",
        "Скрипт рабочего орды имеет иные смещения WRK (не `7F5`/`9ED`)",
        "—",
        "не перенесено / ловушка",
        "scripts/SkirmishActionWorld.cs",
        r'ArmyFileName\(actor\.Record\[0\]\) == "ARMY__02\.DAT"',
        "OreScript / WorkerVariant",
        "Рабочих орды ведёт запись по таблицам `A77`, `B4F`, `C1C`; выдача руды (`WorkerVariant`, `MineExtract`) знает только шаблоны `ARMY__02`.",
    ),
)


def find_line_number(rel_path: str, pattern: str, root: Path = ROOT) -> int | None:
    path = root / rel_path
    if not path.is_file():
        return None
    rx = re.compile(pattern)
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if rx.search(line):
            return idx
    return None


def build_rows(root: Path = ROOT) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for comp in MINE_COMPONENTS:
        line_no = find_line_number(comp.cs_file, comp.cs_symbol_pattern, root=root)
        rows.append(
            {
                "step": comp.step,
                "orig_module": comp.orig_module,
                "orig_addr": comp.orig_addr,
                "orig_name": comp.orig_name,
                "fields_changed": comp.fields_changed,
                "status": comp.status,
                "cs_file": comp.cs_file,
                "cs_line": line_no,
                "cs_label": comp.cs_label,
                "notes": comp.notes,
            }
        )
    return rows


def render_markdown(rows: list[dict[str, Any]]) -> str:
    counts = {
        "перенесено и подключено": sum(1 for r in rows if r["status"] == "перенесено и подключено"),
        "перенесено (под адаптером)": sum(1 for r in rows if r["status"] == "перенесено (под адаптером)"),
        "адаптер порта": sum(1 for r in rows if r["status"] == "адаптер порта"),
        "не перенесено / ловушка": sum(1 for r in rows if r["status"] == "не перенесено / ловушка"),
    }

    lines: list[str] = [
        "# G10. Аудит пути рабочего в шахту (команда `60h`, состояние 4 — `7F5` / `86B6`)",
        "",
        "Отчёт сгенерирован инструментом [mine_path_audit.py](../tools/mine_path_audit.py) "
        "по дизассемблеру `ARMY__02.WRK` (`7F5`, `9ED`) и `LE:1` (`8227`, `86B6`, `8D89`, `8F70`, `8A7F`, `8BEA`, `8B0F`, `C439`, `B47F`, `CC7B`, `1F701`) "
        "с автоматической привязкой к строкам `scripts/*.cs`.",
        "",
        "## 1. Сводка",
        "",
        f"- Всего звеньев цепочки `60h → 8227 → 7F5[4] (86B6) → шахта → 9ED → замок → 7F5`: **{len(rows)}**.",
        f"  - `перенесено и подключено`: **{counts['перенесено и подключено']}**",
        f"  - `перенесено (под адаптером)`: **{counts['перенесено (под адаптером)']}**",
        f"  - `адаптер порта`: **{counts['адаптер порта']}**",
        f"  - `не перенесено / ловушка`: **{counts['не перенесено / ловушка']}**",
        "",
        "**Главный вывод:** с 24.12 цепочку целиком ведёт запись юнита (`RecordLed` → `8227` → `86B6`) у рабочих игрока и обоих ИИ. Флаг `MineJob`, `EnemyWorkerCommand` и `TickOreWorker` удалены ([worker-orders.md](worker-orders.md)). Открыты чужая шахта (`53D3`) и руда орды.",
        "",
        "## 2. Полный разбор ветки состояния 4 оригинала (`7F5` / `9ED` → `LE:1 86B6`)",
        "",
        "### 2.1. Вход в состояние 4 (`+14 = (+14 & 7) | 60h`, `+1C = mine`)",
        "- ИИ (`LE:1 1F701..1F719`): проверяет `[mine + 0x24] > 0`, пишет смещение шахты в `[worker + 0x1C]`, затем `and [esi+14], 7; or [esi+14], 0x60` (бит 6 = запрос смены состояния, биты 3..5 = `4`).",
        "- Скрипт пустого рабочего (`ARMY__02.WRK 7F5`, `AH=1` на `873..8C8`): после `FS:DD` вызывает `FS:E1` (`LE:1 8227`) с таблицей 6 обработчиков `[82C3, 8273, 839F, 84AA, 86B6, 877F]`.",
        "- `LE:1 8227` (`8241..826C`): вызывает обработчик текущего состояния `(+14 & 7)` с `BL = +14 & 40h`. Как только обработчик возвращает `ZF = 1`, `825D..826C` переводит запись в состояние **`+14 = 4`**, обнуляя **`+15 = 0`** и **`+30 = 0`**.",
        "",
        "### 2.2. Фазы `LE:1 86B6..877E` (изменения `+14`, `+15`, `+17`, `+1C`, `+30`, `+31`, `+32`, `+0E`, `DAT[3B]`)",
        "- **Фаза `+15 == 0` (`86FB..8718`):** сохраняет шахту `[+32] = [+1C]`. Если `+31 != 0` (уже несёт руду), переходит к поиску замка (`872A`). Если `+31 == 0` (пустой), ставит **`+15 = 1`, `+30 = 0`**, `[+1C] = [+32]` (если `0` — возвращает `ZF = 1`, выход в состояние 0) и проваливается в фазу 1 в том же тике.",
        "- **Проверка сохранённой шахты при `+15 != 0` (`86C5..86E6`):** если `[+32] != 0`, но владелец `[mine+3] != [worker+3]` или `[mine+19] <= 0`, обнуляет **`[+32] = 0`**.",
        "- **Фаза `+15 & 0Fh == 1` — путь в шахту (`8719..8729`):** вызывает `8F70` (подход и рукопожатие со зданием в `[+1C]`).",
        "  - `8F70`: проверяет здание через `8A7F` (`AH=5` шахты `ARMY__02.WRK 593..5B3`), берёт точку входа `8DB0`, посылает запрос ходьбы `8CA1` (`+30 = 91h`, до 10 повторов по старшему нибблу `-10h`), по приходе поворачивает `8BEA` (`+30 = 2`), затем выставляет **`+17 |= 40h`** у шахты и рабочего и ждёт ответа (`+30 = F3h`, декремент `-10h` до 15 тиков).",
        "  - В свой тик шахта (`B47F`, `FS:65`) видит `+17 & 40h`, находит рабочего у входа (`C4CD`), снимает `+17 &= BFh`, вызывает `123D3` → `ARMY__02.WRK 851..8FC` (`AH=7` пустого рабочего): ставит **`+31 = 1` (золото) или `2` (металл)**, меняет шаблон **`+0E = 8`** (тем самым `DAT[3B]` меняется с `7F5` на **`9ED`**), `+0F = 13h`, списывает `100` из `[mine+24]` и при переходе границы `>> 11` вызывает `B502` (истощение тайла).",
        "  - На следующем тике `8F70` видит снятый бит `40h` (`9015`) и завершается с `ZF=1, BL=0`. В `8724`: если `+31 == 0` (шахта отказала), `86B6` возвращает `ZF=1` (выход из состояния 4); если `+31 != 0`, переходит к `872A`.",
        "- **Поиск замка и фаза `+15 & 0Fh == 2` — сдача руды (`872A..8764`):** вызывает `C439` (`EAX=508h, EBX=F08h` — ближайший замок владельца; если нет — `ZF=1`), пишет **`[+1C] = замок`, `+15 = 2`, `+30 = 0`**, затем вызывает `8F70` (проверка `AH=5` замка `13B..157`, подход, `+17 |= 40h`).",
        "  - Замок (`CC7B`, `FS:121`) снимает `+17 &= BFh`, через `1243A` (`11EB0`/`11ECB`) начисляет `+100` золота/металла и статистику, и обнуляет **`+31 = 0`**.",
        "  - На следующем тике скрипт носильщика `ARMY__02.WRK 9ED` (`A37..A43`) **ещё до вызова `8227`** видит `+31 == 0` и вызывает `A9B`: меняет **`+0E = 0Ah`** (`DAT[3B]` возвращается в **`7F5`**), `+0F = 3Fh`, **сохраняя `+14 = 4` и `+15 = 2`**! Затем `86B6` в фазе 2 (`8757`) видит `+31 == 0` и переходит на `8707` (фаза 1, обратно к сохранённой шахте `[+32]`).",
        "- **Фаза `+15 & 0Fh == 3` — отход и пауза при отказе `8F70` (`8765..877E`):** при `BL != 0` от `8F70` (`BL=1` исчерпаны 10 попыток подхода, `BL=2` здание пропало/отказало/таймаут) ставит **`+15 = 3`, `+30 = 0`**, вызывает **`8B0F`** (шаг в сторону от входа + пинок блокирующего `+17 |= 20h`), затем инкрементирует `+30` 255 тиков; при переполнении `0` при `+31 != 0` повторяет поиск замка (`872A`), при `+31 == 0` — возврат к шахте (`8707`).",
        "- **Завершение по внешнему запросу (`875D`):** на каждом «продолжающемся» тике фаз 1/2/3 `86B6` делает `cmp byte ptr [1C9F], 40h; ret` — то есть возвращает `ZF=1` немедленно, если в `+14` появился новый запрос (`bit 6 = 1`), позволяя `8227` переключить рабочего на другой приказ.",
        "",
        "## 3. Сопоставление с C# (`scripts/*.cs`)",
        "",
        "| Звено | Оригинал | Изменяемые поля | Статус в порте | Файл и строка C# | Комментарий |",
        "|---|---|---|---|---|---|",
    ]

    for r in rows:
        loc = f"`{r['cs_file']}:{r['cs_line']}`" if r["cs_line"] is not None else f"`{r['cs_file']}` (строка не найдена)"
        lines.append(
            f"| {r['step']} | `{r['orig_module']} {r['orig_addr']}` | {r['fields_changed']} | "
            f"**{r['status']}** | {loc} (`{r['cs_label']}`) | {r['notes']} |"
        )

    lines.extend([
        "",
        "## 4. Минимальные срезы для Claude (в порядке зависимостей)",
        "",
        "Срезы 1–3 (страховка `Target`, прямой `60h`, снятие `MineJob` и `TickOreWorker`) сделаны, последний 24.12.",
        "",
        "4. **Срез 4 (побочные хвосты):** при необходимости подключить ветку сброса мешка руды `26h` (`ARMY__02.WRK A9B..AC8`, `FS:19`) при гибели носильщика `9ED` до `8227` (сейчас в `OriginalOreRules.ReturnEmpty` стоит заглушка-исключение) и отдельно проверить рабочих орды `ARMY__01.WRK`.",
        "",
        "## 5. Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/mine_path_audit.py --write",
        "python3 -m unittest tests/test_mine_path_audit.py -v",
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

    rows = build_rows(ROOT)
    missing = [r for r in rows if r["cs_line"] is None]
    if missing:
        raise RuntimeError(f"Missing C# anchor(s): {[(m['cs_file'], m['cs_label']) for m in missing]}")
    md = render_markdown(rows)
    if args.check:
        actual = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if actual != md:
            print(f"OUT OF DATE: {args.output} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {args.output} is up to date ({len(rows)} components)")
        return 0
    if args.write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
        print(f"Wrote {args.output} ({len(rows)} components verified against scripts/*.cs)")
    else:
        print(f"Verified {len(rows)} mine-path components against scripts/*.cs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
