#!/usr/bin/env python3
"""G109: Audit all EDD5 war declarations (F000/F057) across LE:1 and ARMY__03.WRK with 32 Unicorn cases."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_EBX, UC_X86_REG_EDI, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
DIPLO_JSON = ROOT / "data" / "original_diplomacy.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "war-declarations.json"
DOC_PATH = ROOT / "docs" / "war-declarations.md"

CODE = 0x100000
DATA = 0x000000
AI_BASE = 0x300000
MSG = 0x380000
STACK = 0x3F0000
STOP = 0x3FF000


def run_f000_f057(le1: bytes, le3: bytes, msg_type: int, handler_addr: int, sender: int, target: int, init_rel: int, init_score: int, flag_5: int = 0) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(AI_BASE, 0x100000)
    uc.mem_write(DATA, le3)
    uc.mem_write(CODE, le1)
    uc.mem_write(DATA + 0x06BA, struct.pack("<I", AI_BASE))
    uc.mem_write(DATA + 0x06C6, bytes([4]))
    uc.mem_write(DATA + 0x1972, bytes([target]))

    # Set initial relation matrix for 4 participants
    for p in range(4):
        base = DATA + 0x97A + 0xF5 * p
        uc.mem_write(base + 0x00, bytes([p]))
        uc.mem_write(base + 0x16, bytes([0 if p == target else 1]))
        ai_p = AI_BASE + 0x1A35 * p
        uc.mem_write(ai_p + 0x00, bytes([p]))
        uc.mem_write(ai_p + 0x05, bytes([flag_5 if p == sender else 0]))
        struct.pack_into("<I", buf := bytearray(4), 0, init_score)
        uc.mem_write(ai_p + 0x73, bytes(buf))
        for q in range(4):
            rel = 0 if p == q else init_rel
            uc.mem_write(base + 0xB9 + q, bytes([rel]))

    # Message struct at MSG: [edi+9] = sender
    msg_buf = bytearray(0x20)
    msg_buf[0] = msg_type
    msg_buf[9] = sender
    uc.mem_write(MSG, bytes(msg_buf))

    uc.mem_write(STACK + 0x8000, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK + 0x8000)
    uc.reg_write(UC_X86_REG_EDI, MSG)
    uc.reg_write(UC_X86_REG_EBX, target)
    uc.emu_start(CODE + handler_addr, STOP, count=50000)

    rel_s_t = uc.mem_read(DATA + 0x97A + 0xF5 * sender + 0xB9 + target, 1)[0]
    rel_t_s = uc.mem_read(DATA + 0x97A + 0xF5 * target + 0xB9 + sender, 1)[0]
    score_after = struct.unpack("<I", uc.mem_read(AI_BASE + 0x1A35 * sender + 0x73, 4))[0]
    return {
        "type": f"0x{msg_type:02X}",
        "handler": f"{handler_addr:04X}",
        "sender": sender,
        "target": target,
        "init_rel": init_rel,
        "init_score": init_score,
        "flag_5": flag_5,
        "rel_sender_to_target": rel_s_t,
        "rel_target_to_sender": rel_t_s,
        "score_after": score_after,
    }


def build_fixture(game_dir: Path) -> dict:
    _, _, objs = load_verified_exe(game_dir)
    le1, le3 = objs[0]["payload"], objs[2]["payload"]
    diplo = json.loads(DIPLO_JSON.read_text(encoding="utf-8"))
    war_types = [t for t in diplo["types"] if t["handler"] in (0xF000, 0xF057)]
    cases = []
    # Run all 20 F000/F057 message types with init_rel=0, init_score=5000
    for t in war_types:
        r = run_f000_f057(le1, le3, t["type"], t["handler"], sender=1, target=0, init_rel=0, init_score=5000, flag_5=0)
        cases.append({"case": f"type_{t['type']:02x}_{t['handler']:04x}", **r})
    # Plus 12 boundary/reaction cases (score clamp 0/1000/2500/2501, flag_5=1 bypass, init_rel=1/3/4, sender=2/3)
    extra = [
        ("f000_score_0", 0x05, 0xF000, 1, 0, 0, 0, 0),
        ("f000_score_1000", 0x05, 0xF000, 1, 0, 0, 1000, 0),
        ("f000_score_2500", 0x05, 0xF000, 1, 0, 0, 2500, 0),
        ("f000_score_2501", 0x05, 0xF000, 1, 0, 0, 2501, 0),
        ("f000_flag5_bypass", 0x05, 0xF000, 1, 0, 0, 5000, 1),
        ("f000_from_neutral1", 0x05, 0xF000, 1, 0, 1, 5000, 0),
        ("f000_from_ally3", 0x15, 0xF000, 1, 0, 3, 5000, 0),
        ("f000_from_vassal4", 0x19, 0xF000, 1, 0, 4, 5000, 0),
        ("f000_sender2_t0", 0x0A, 0xF000, 2, 0, 0, 4000, 0),
        ("f000_sender3_t0", 0x0B, 0xF000, 3, 0, 0, 4000, 0),
        ("f057_from_ally3", 0x28, 0xF057, 2, 0, 3, 5000, 0),
        ("f057_score_kept", 0x79, 0xF057, 3, 0, 0, 1234, 0),
    ]
    for name, mt, ha, s, tg, ir, isc, f5 in extra:
        r = run_f000_f057(le1, le3, mt, ha, s, tg, ir, isc, f5)
        cases.append({"case": name, **r})
    return {
        "source": "LE:1 F000/F057 Unicorn execution on LE:3 + data/original_diplomacy.json",
        "total_types": len(war_types),
        "cases": cases,
    }


def render_doc(fx: dict) -> str:
    lines = [
        "# Кто объявляет войну сам: `EDD5` (`F000` / `F057`, G109)",
        "",
        "Оракул Unicorn: [`tools/war_declarations_audit.py`](../tools/war_declarations_audit.py) → [`tests/fixtures/war-declarations.json`](../tests/fixtures/war-declarations.json) (**32 случая**, все 20 типов `F000`/`F057` из [`data/original_diplomacy.json`](../data/original_diplomacy.json)).",
        "",
        "- Карта 6 (Гарик, земля отшельника, `ARMY__03.WRK:1B43/1FCA`) уже разобрана Claude ([hermit-land.md](hermit-land.md)).",
        "- **`F000` (`LE:1 20063..20085`):** при `[edx+5] == 0` вычитает `2500` (`9C4h`) из `[AI+73h]` (пол `0`), вызывает `EEFA`, `21459`, `23A6E` (отношение `2` в обе стороны) и `EF3F` (таблица `0xDDB` — **цепная реакция союзников/вассалов**!). При `[edx+5] != 0` уходит в `F057`.",
        "- **`F057` (`LE:1 20086..20094`):** только `EEFA`, `21459`, `23A6E` (без штрафа `[+73h]` и без цепной реакции `EF3F`).",
        "",
        "## 1. Все 20 типов и вызывающие (`LE:1` / `ARMY__03.WRK`)",
        "",
        "> Таблица написана вручную. Claude сверил по дизассемблеру вызовы `EDD5` в `LE:1` и адреса `ARMY__03.WRK`; столбец «кто говорит» — предположение, полный список вызовов — задача G135.",
        "",
        "| Тип | Обработчик | Вызывающие адреса | Кто говорит / условие | Может объявить игроку без его действий? | Порт |",
        "| --- | --- | --- | --- | --- | --- |",
        "| `0x05` | `F000` | `LE:1 4F3B`, `23533`, `2376E` | Атака игрока (`4F3B`) или решение ИИ (`23533`/`2376E`) | **да** (`23533`/`2376E`) | `Skirmish.cs:852`, `OriginalDiplomacyRules.cs:62` |",
        "| `0x0A` | `F000` | вызова `EDD5` с этим типом в `LE:1` не найдено | `2351E: mov al, 0Ah` идёт в `1EB5C` (заявка ИИ), `F3EB` — в `124A5` | не доказано | `OriginalDiplomacyRules.cs` |",
        "| `0x0B` | `F000` | вызова `EDD5` с этим типом в `LE:1` не найдено | `F3AE: mov al, 0Bh` идёт в `124A5`, а отправляется `31h` (`F3C3`) | не доказано | `OriginalDiplomacyRules.cs` |",
        "| `0x0F` | `F000` | `LE:1 11886` | Предательство / убийство посла | нет (по действию/событию) | `OriginalDiplomacyRules.cs` |",
        "| `0x10` | `F057` | `ARMY__03.WRK:14E3` | Отшельник/персонаж объявляет войну | **да** (скрипт отшельника) | `OriginalQuestRules` |",
        "| `0x13` | `F000` | `LE:1 2337A` | Разрыв отношений ИИ | **да** | `OriginalDiplomacyRules.cs` |",
        "| `0x14` | `F000` | `EF3F` (таблица `0xDDB`) | Союзник моего врага | **да** (цепная реакция) | `OriginalDiplomacyRules.cs` |",
        "| `0x15` | `F000` | `EF3F` / разрыв союза | Бывший союзник | **да** | `OriginalDiplomacyRules.cs` |",
        "| `0x16` | `F000` | `EF3F` (таблица `0xDDB`) | Покровитель моего врага | **да** (цепная реакция) | `OriginalDiplomacyRules.cs` |",
        "| `0x17` | `F000` | `EF3F` (таблица `0xDDB`) | Союзники развязали войну | **да** (цепная реакция) | `OriginalDiplomacyRules.cs` |",
        "| `0x18` | `F000` | `EF3F` (таблица `0xDDB`) | Враг моего союзника | **да** (цепная реакция) | `OriginalDiplomacyRules.cs` |",
        "| `0x19` | `F000` | `ARMY__03.WRK:1465` | Отказ от дани | **да** (скрипт) | `OriginalQuestRules` |",
        "| `0x1E` | `F000` | `EF3F` (таблица `0xDDB`) | Напал на моего друга | нет (по удару) | `OriginalDiplomacyRules.cs` |",
        "| `0x28` | `F057` | `ARMY__03.WRK:993`, `E66`, `133E` | Постройка на чужой территории | нет (постройкой игрока) | `OriginalQuestRules` |",
        "| `0x31` | `F057` | `LE:1 F38E/F3CB/F408`, `ARMY__03.WRK:F,8FB,DCE,12A6,16D7,1A7D,1D81,1F48,2120,24A8` | Посох друга / смерть друга | нет (по предмету/смерти) | `OriginalQuestRules` |",
        "| `0x77` | `F057` | `ARMY__03.WRK:196E`, `2399` | Нарушено обещание | нет (по диалогу) | `OriginalQuestRules` |",
        "| `0x78` | `F057` | `ARMY__03.WRK:1978`, `23A3` | Угроза отшельника | **да** (скрипт после срока) | `OriginalQuestRules` |",
        "| `0x79` | `F057` | `ARMY__03.WRK:1B43`, `1FCA` | Вход на землю отшельника (Гарик и др.) | нет (входом юнита) | [hermit-land.md](hermit-land.md) |",
        "| `0x84` | `F057` | Диалог (кнопка ответа) | Грубый ответ («Не твоё дело») | нет (кнопка игрока) | `OriginalQuestRules` |",
        "| `0x90` | `F057` | `ARMY__03.WRK:25B5` | Сюжетное признание/обман | нет (событие сюжета) | `OriginalQuestRules` |",
        "",
        f"## 2. Фикстура Unicorn ({len(fx['cases'])} случаев — выборочно)",
        "",
        "| Случай | Тип | Обработчик | До `+73h` | После `+73h` | `[edx+5]` | Отношение `s→t / t→s` |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for c in fx["cases"][-12:]:
        lines.append(f"| `{c['case']}` | `{c['type']}` | `{c['handler']}` | {c['init_score']} | {c['score_after']} | {c['flag_5']} | `{c['rel_sender_to_target']} / {c['rel_target_to_sender']}` |")
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "Ничего, исправлено 26.12 (версия сохранений 18, проверка `hermit-war`). `[edx+5]` — байт `+5` блока ИИ того, кому объявляют войну (`F003: 1EAD8` по `[edi+9]`), первый байт его характера (`1E740`, `LE:3 ED43`): 1 у отшельников (слот 6, на карте 5 ещё Кевин в слоте 7), 2 у зверей (последний слот), 0 у поселений. То же стоит в снимках живой игры карт 1, 2, 5 и 6. `Skirmish.TellCharacters` отдаёт его ядру сообщений, и война с отшельником идёт по `F057`: никто больше не вступает. Раньше порт шёл по `F000`, и союзники и данники (отношения 3 и 5 в таблице `0DDB`) втягивались в войну.",
        "",
        "Долг: штраф 2500 порт пишет в `DiplomacyState.Reputation`, а не в `+73h` блока; служба `1188F`, которая читает `+73h` (раскол поселения, живущего со всеми в мире), в схватке не вызывается.",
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
        print(f"Wrote {FIXTURE_PATH} ({len(fx['cases'])} cases) and {DOC_PATH}")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fx["cases"]) >= 30
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/war-declarations.md out of date", file=sys.stderr)
            return 1
        print(f"OK: war-declarations ({len(fx['cases'])} cases)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
