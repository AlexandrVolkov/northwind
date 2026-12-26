#!/usr/bin/env python3
"""G121: Unicorn audit of LE:1 1E740(player, 1) and 1E6C2 on maps 1, 7, 9 (absent player settlement)."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "absent-settlement.json"
DOC_PATH = ROOT / "docs" / "absent-settlement.md"

CODE = 0x100000
DATA = 0x000000
AI_BASE = 0x300000
STACK = 0x3F0000
STOP = 0x3FF000


def run_1e740(le1: bytes, le3: bytes, player: int, char_id: int) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(AI_BASE, 0x100000)
    uc.mem_write(DATA, le3)
    uc.mem_write(CODE, le1)
    uc.mem_write(DATA + 0x06BA, struct.pack("<I", AI_BASE))
    uc.mem_write(DATA + 0x1972, bytes([player]))

    # Snapshot AI block before
    block_off = AI_BASE + 0x1A35 * player
    before_ai = bytes(uc.mem_read(block_off, 0x1A35))
    before_part = bytes(uc.mem_read(DATA + 0x97A + 0xF5 * player, 0xF5))

    # Execute 1E740(al=player, ah=char_id)
    uc.mem_write(STACK, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK)
    uc.reg_write(UC_X86_REG_EAX, player | (char_id << 8))
    uc.emu_start(CODE + 0x1E740, STOP, count=50000)

    after_ai = bytes(uc.mem_read(block_off, 0x1A35))
    after_part = bytes(uc.mem_read(DATA + 0x97A + 0xF5 * player, 0xF5))

    ai_diffs = [
        {"off": f"{i:04X}", "before": f"{before_ai[i]:02x}", "after": f"{after_ai[i]:02x}"}
        for i in range(0x1A35)
        if before_ai[i] != after_ai[i]
    ]
    part_diffs = [
        {"off": f"{i:02X}", "before": f"{before_part[i]:02x}", "after": f"{after_part[i]:02x}"}
        for i in range(0xF5)
        if before_part[i] != after_part[i]
    ]
    char_bytes = bytes(le3[0xED43 + 0x53 * char_id : 0xED43 + 0x53 * (char_id + 1)])
    return {
        "player": player,
        "char_id": char_id,
        "char_table_hex": char_bytes.hex(),
        "thresholds": {
            "19E4_from_2B": after_ai[0x19E4],
            "19FF_from_2C": after_ai[0x19FF],
            "1A14_from_2D": after_ai[0x1A14],
            "1A15_from_2E": after_ai[0x1A15],
            "1A27_from_2F": after_ai[0x1A27],
            "1A34_from_30": after_ai[0x1A34],
        },
        "participant_byte_16_plus_990": after_part[0x16],
        "part_diff_count": len(part_diffs),
        "part_diffs": part_diffs,
        "ai_diff_count": len(ai_diffs),
        "ai_diffs_head": ai_diffs[:24],
    }


def build_fixture(game_dir: Path) -> dict:
    _, _, objs = load_verified_exe(game_dir)
    le1, le3 = objs[0]["payload"], objs[2]["payload"]
    maps = []
    for map_no, player in [(1, 0), (7, 0), (9, 0)]:
        r1 = run_1e740(le1, le3, player=player, char_id=1)
        r0 = run_1e740(le1, le3, player=player, char_id=0)
        maps.append({
            "map": map_no,
            "player_slot": player,
            "enter_char1": r1,
            "restore_char0": {
                "participant_byte_16_plus_990": r0["participant_byte_16_plus_990"],
                "ai_diff_count": r0["ai_diff_count"],
                "thresholds": r0["thresholds"],
            },
        })
    return {
        "source": "LE:1 1E740(player, 1) and 1E740(player, 0) Unicorn execution on LE:2 DS:ED43",
        "maps": maps,
    }


def render_doc(fx: dict) -> str:
    m0 = fx["maps"][0]["enter_char1"]
    th = m0["thresholds"]
    lines = [
        "# Поселение игрока, пока его нет (G121)",
        "",
        "Оракул Unicorn: [`tools/absent_settlement_audit.py`](../tools/absent_settlement_audit.py) → [`tests/fixtures/absent-settlement.json`](../tests/fixtures/absent-settlement.json).",
        "",
        "## 1. Что делают `10E19`, `1E6C2` и `1E740(player, 1)`",
        "",
        "1. **`LE:1 10E19` (`22344..22389`):** при возвращении на карту вычитает `800h` из `[3E83]`, применяет потери `10FDE` по каждой записи региона (`+11h`..), затем зовёт **`1E6C2`** (`10EB2`), **`1E740(al=[1972], ah=1)`** (`10EB7..10EBE`) и прогоняет **`11087(800h)`** (`10EC3..10EC8`).",
        "2. **`LE:1 1E740` (`40484..40525`):** пишет `[0x990 + 0xF5·player] = 1` (в таблице участника это смещение `+16h` от `0x97A`), копирует **83 (`0x53`) байта** характера `1` из `DS:ED43 + 0x53` в `AI_block[player] + 0x05..0x57`, копирует 6 порогов и очищает/инициализирует 5 списков заявок ИИ (`1EB33`: `+1AB`, `+34F`, `+4F3`, `+697`, `+83B`).",
        "3. **`LE:1 1E6C2` (`40447..40482`):** вызывается в начале `10E19` и при возвращении управления игроку (`338E`): если `[0x990 + 0xF5·player] != 0`, читает `SCENA_NN.SCN` (`DS:0190`), возвращает **первому** участнику с характером `0` (`1E70F..1E72E`, после него цикл не продолжается; поправка 26.12) его исходный характер `SCENA[+0x13 + 0x72·i]` и ставит игроку характер `0` (`1E740(player, 0)`).",
        "",
        "## 2. Фикстура Unicorn (карты `1`, `7`, `9`)",
        "",
        "| Карта | Слот игрока | `1E740(p,1)` `[+990]` | Изменено байт ИИ-блока | Изменено байт участника | `19E4/19FF/1A14/1A15/1A27/1A34` | `1E740(p,0)` `[+990]` |",
        "| --- | ---: | ---: | ---: | ---: | --- | ---: |",
    ]
    for m in fx["maps"]:
        e = m["enter_char1"]
        t = e["thresholds"]
        r0 = m["restore_char0"]
        lines.append(
            f"| {m['map']} | {m['player_slot']} | `{e['participant_byte_16_plus_990']}` | {e['ai_diff_count']} | {e['part_diff_count']} | `{t['19E4_from_2B']}/{t['19FF_from_2C']}/{t['1A14_from_2D']}/{t['1A15_from_2E']}/{t['1A27_from_2F']}/{t['1A34_from_30']}` | `{r0['participant_byte_16_plus_990']}` |"
        )
    lines.extend([
        "",
        f"Запись характера `1` (`DS:ED43 + 0x53`, 83 байта): `{m0['char_table_hex']}`.",
        "",
        "Пороги при `char_id = 1`: `19E4={t19e4}`, `19FF={t19ff}`, `1A14={t1a14}`, `1A15={t1a15}`, `1A27={t1a27}`, `1A34={t1a34}`.".format(
            t19e4=th["19E4_from_2B"],
            t19ff=th["19FF_from_2C"],
            t1a14=th["1A14_from_2D"],
            t1a15=th["1A15_from_2E"],
            t1a27=th["1A27_from_2F"],
            t1a34=th["1A34_from_30"],
        ),
        "",
        "## 3. Как сделано в порте (26.12, C131)",
        "",
        "- **Начало.** `Skirmish.BeginAbsence` (`scripts/SkirmishRevisit.cs`, `10EBE`): `1E740(игрок, 1)`, флаг `PlayerLed`. Пока он стоит, `TickAi` исполняет для участника игрока весь ход `1E7EA` (`TurnOf`) вместо счётчика, переписи и отрядов. Участники ИИ и игрок идут по возрастанию номера, как в `1E7F7`.",
        "- **Конец.** `EndAbsence` (`338E`, до прибытия предводителя `10802`): характер `0`, заявки пяти списков пустые. Отряды, начатые стройки и очереди найма остаются такими, какими их оставил ИИ. Вторая половина `1E6C2` (первый участник с характером `0`) ни на что не действует: во всех двенадцати `scenario.json` такого участника, кроме игрока, нет.",
        "- **Адаптеры на это время молчат:** помощь движению (`FlowHelps`; при «улучшенном» ИИ остаётся), возврат рабочих к прежней работе, освобождение выхода замка ([flow.md](flow.md)). Поселением ведает оригинальный характер `1` и при «улучшенном» ИИ в настройках.",
        "- **Цепочка.** Объекты игрока ИИ обходит по адресам пула, как в оригинале. У остальных участников порядок пока по списку порта; он расходится с оригиналом, когда новый объект занял освободившееся место (долг).",
        "- **Доля разведанного `+1A01`** в переписи игрока теперь считается (`1EAC1`): её читает ИИ.",
        "- **Сохранения:** версия 20, правило `OldAbsence`. Карты из более старых сохранений, и уже посещённые тоже, живут по-прежнему, новые карты — по новому правилу. Версию 18 занимает война с отшельниками, 19 — старт карты 1.",
        "",
        "## 4. Проверка",
        "",
        "Режим `absent-player`: 14 миров из [c125-absent-world.md](c125-absent-world.md), по 800h шагов в порте. В начале каждого хода поселения ставятся случайные индексы оригинала (`tools/make_absent_player_random.py` → `tests/fixtures/absent-player-random.json`): скрипты объектов порта берут байты в другом порядке ([start-phantom.md](start-phantom.md)), и без этого ИИ принимает другие решения из тех же возможных.",
        "",
        "- Постройки совпали по шагу, шаблону и месту: ферма (663) на карте 1, ферма (693) и лесопилка (1173) на карте 9. Траты совпали на всех картах.",
        "- Совпали 12 из 13 приказов: шаг, объект, команда, точка или цель.",
        "- Места и состояния живых объектов совпали во всех точках сравнения (каждые 128 шагов), кроме одного случая ниже.",
        "- **Не совпадает:** карта 7 без замка после шага 768. Ополчение бьётся со зверем, удары берут случайные байты в порядке порта, поэтому бой кончается иначе; тринадцатый приказ (шаг 1279) туда и попадает.",
        "",
        "В самой игре индексы не подставляются, поэтому выбор построек и их шаг будут другими, чем в этих прогонах.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=GAME_DIR)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fx = build_fixture(args.game)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fx), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH} ({len(fx['maps'])} maps)")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/absent-settlement.md out of date", file=sys.stderr)
            return 1
        print(f"OK: absent-settlement ({len(fx['maps'])} maps)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
