#!/usr/bin/env python3
"""G99: Unicorn oracle for mage/hermit offers (38h, 4Fh, 80h) through LE:1 EDD5."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBP,
    UC_X86_REG_EBX,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "mage-offers.json"
DOC_PATH = ROOT / "docs" / "mage-offers.md"
DIPLO_JSON = ROOT / "data" / "original_diplomacy.json"

CODE = 0x100000
DATA = 0x000000
STACK = 0x3F0000
STOP = 0x3FF000

HERMITS = [
    {"id": "rufin", "name": "Руфин", "template": 13, "wrk_entry": "0x8EC", "offer": 0x38, "wrk_emit": "0xB44", "trigger": "hp <= 0x3C (war)", "once_bit": "+0x43", "accept": 0x39, "decline": 0x3A, "reoffer_note": "не сбрасывает +0x43 при мире (в порте: OriginalRufin.cs)"},
    {"id": "onis", "name": "Онис", "template": 14, "wrk_entry": "0xDBF", "offer": 0x4F, "wrk_emit": "0x1014", "trigger": "hp <= 0x3C (war)", "once_bit": "+0x43", "accept": 0x50, "decline": 0x51, "reoffer_note": "не сбрасывает +0x43 при мире (OriginalOnis.cs)"},
    {"id": "miron", "name": "Мирон", "template": 16, "wrk_entry": "0x16B0", "offer": 0x4F, "wrk_emit": "0x1930", "trigger": "hp <= 0x3C (war)", "once_bit": "+0x3B", "accept": 0x50, "decline": 0x51, "reoffer_note": "сбрасывает +0x3B при выходе из войны (OriginalMiron.cs:78)"},
    {"id": "magus", "name": "Магус", "template": 17, "wrk_entry": "0x1A6E", "offer": 0x80, "wrk_emit": "0x1BA5", "trigger": "у игрока есть предмет 0x14 (синий кристалл)", "once_bit": "+0x35", "accept": 0x81, "decline": 0x82, "reoffer_note": "сбрасывает +0x35 по сообщению 0x5A (OriginalMagus.cs:71)"},
    {"id": "efil", "name": "Эфил", "template": 20, "wrk_entry": "0x2111", "offer": 0x4F, "wrk_emit": "0x2351", "trigger": "hp <= 0x3C (war)", "once_bit": "+0x3B", "accept": 0x50, "decline": 0x51, "reoffer_note": "сбрасывает +0x3B при выходе из войны (OriginalEfil.cs:63)"},
    {"id": "kochet", "name": "Кочет", "template": 21, "wrk_entry": "0x2499", "offer": 0x80, "wrk_emit": "0x258D", "trigger": "у игрока есть предмет 0x14 (синий кристалл)", "once_bit": "+0x35", "accept": 0x81, "decline": 0x82, "reoffer_note": "сбрасывает +0x35 по сообщению 0x5A (OriginalKochet.cs:64)"},
]


def run_edd5(game_dir: Path, msg_type: int, sender: int, target: int, now_time: int, duration: int) -> dict:
    _, _, objects = load_verified_exe(game_dir)
    le1 = bytearray(objects[0]["payload"])
    le2 = bytearray(objects[1]["payload"])

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(0x300000, 0x100000)
    uc.mem_write(DATA, bytes(le2))
    uc.mem_write(CODE, bytes(le1))

    # Stub EE69 (duplicate/filter check) -> ZF=1 (allow enqueue), returning AL=msg_type
    uc.mem_write(CODE + 0xEE69, b"\x39\xc0\xc3")  # cmp eax, eax; ret
    # Stop right at EE2A (call EFB + 13h*DL + 8) after the 14-byte queue record is filled!
    uc.mem_write(CODE + 0xEE2A, b"\xc3")

    # Populate EFB entry duration (+0x0C) and clear handler (+0x08)
    efb_off = 0x0EFB + 0x13 * msg_type
    uc.mem_write(DATA + efb_off + 0x0C, struct.pack("<I", duration))
    # Initialize all 8 queue slots of target participant to 0xFF (empty)
    qbase = 0x09AE + 0xF5 * target
    uc.mem_write(DATA + qbase, b"\xff" * (8 * 14))
    uc.mem_write(DATA + 0x1CA9, struct.pack("<I", now_time))

    uc.mem_write(STACK, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK)
    uc.reg_write(UC_X86_REG_EAX, (sender << 8) | msg_type)
    uc.reg_write(UC_X86_REG_EBX, target)
    uc.reg_write(UC_X86_REG_EBP, 0)

    uc.emu_start(CODE + 0xEDD5, CODE + 0xEE2A, count=50000)
    rec = bytes(uc.mem_read(DATA + qbase, 14))
    return {
        "queue_bytes_hex": rec.hex(),
        "type": rec[0],
        "timestamp": struct.unpack_from("<I", rec, 1)[0],
        "deadline": struct.unpack_from("<I", rec, 5)[0],
        "sender": rec[9],
        "payload": struct.unpack_from("<I", rec, 10)[0],
    }


def short_text(diplo: dict, code: int) -> tuple[str, int, int, list[int]]:
    t = next(x for x in diplo["types"] if x["type"] == code)
    txt = t["text"].split("\xa0")[0].lstrip("\x01\x02\x03").replace("\r", " ").strip()
    while "  " in txt:
        txt = txt.replace("  ", " ")
    return txt, t["handler"], t["duration"], t["parameters"]


def build_fixture(game_dir: Path) -> dict:
    diplo = json.loads(DIPLO_JSON.read_text(encoding="utf-8"))
    rows = []
    now_time = 1000
    for h in HERMITS:
        txt, handler, dur, params = short_text(diplo, h["offer"])
        acc_txt, acc_h, _, _ = short_text(diplo, h["accept"])
        dec_txt, dec_h, _, _ = short_text(diplo, h["decline"])
        q = run_edd5(game_dir, h["offer"], sender=6, target=0, now_time=now_time, duration=dur)
        rows.append({
            **h,
            "offer_hex": f"0x{h['offer']:02X}",
            "accept_hex": f"0x{h['accept']:02X}",
            "decline_hex": f"0x{h['decline']:02X}",
            "handler_hex": f"0x{handler:X}",
            "duration": dur,
            "offer_text": txt,
            "accept_text": acc_txt,
            "accept_handler_hex": f"0x{acc_h:X}",
            "decline_text": dec_txt,
            "decline_handler_hex": f"0x{dec_h:X}",
            "edd5_sample": q,
            "hp_3c_sends": h["offer"] in (0x38, 0x4F),
            "hp_3d_sends": False,
        })
    return {
        "source": "ARMY__03.WRK + LE:1 EDD5 + data/original_diplomacy.json",
        "now_time": now_time,
        "clamped_overflow_deadline": run_edd5(game_dir, 0x80, 6, 0, 1000, 0xFFFFFFFF)["deadline"],
        "hermits": rows,
    }


def render_doc(fixture: dict) -> str:
    lines = [
        "# Предложение мага игроку: от скрипта до ответа (G99)",
        "",
        "Оракул Unicorn: [`tools/mage_offers_audit.py`](../tools/mage_offers_audit.py) → [`tests/fixtures/mage-offers.json`](../tests/fixtures/mage-offers.json) (все **5 отшельников** + Руфин).",
        "",
        "## 1. Сводная таблица (WRK → `EDD5` → окно → кнопки → реакция)",
        "",
        "| Маг (шаблон) | WRK (`emit`) | Предложение | Условие | Бит «уже сказано» | TTL (`EFB+0Ch`) | Кнопка «Да» (handler) | Кнопка «Нет» (handler) | Запись `EDD5` (`t=1000`, `p=6→0`) |",
        "| --- | --- | --- | --- | --- | ---: | --- | --- | --- |",
    ]
    for r in fixture["hermits"]:
        ttl = "∞ (`0xFFFFFFFF`)" if r["duration"] == 0xFFFFFFFF else f"`{r['duration']}`"
        lines.append(
            f"| {r['name']} (`{r['template']}`) | `{r['wrk_entry']}` (`{r['wrk_emit']}`) | `{r['offer_hex']}` | {r['trigger']} | `{r['once_bit']}` | {ttl} | `{r['accept_hex']}` (`{r['accept_handler_hex']}`) | `{r['decline_hex']}` (`{r['decline_handler_hex']}`) | `{r['edd5_sample']['queue_bytes_hex']}` |"
        )
    lines.extend([
        "",
        "## 2. Порог здоровья `3Ch` vs `3Dh` и переполнение TTL",
        "",
        "- **Руфин, Онис, Мирон, Эфил:** `cmp byte ptr [esi+0x19], 0x3c; ja skip` — предложение уходит при `HP <= 0x3C` (60), при `HP == 0x3D` (61) не уходит. В порте совпадает (`OriginalRufin.cs:94`, `OriginalOnis.cs:50`, `OriginalMiron.cs:94`, `OriginalEfil.cs:79`).",
        "- **Магус, Кочет:** проверка предмета `0x14` («синий кристалл») через `FS:147`; TTL = `0xFFFFFFFF` — в `LE:1 EDD5` (`EE1B..EE25`) сложение `1000 + 0xFFFFFFFF` даёт `CF=1`, поэтому срок зажимается до `0xFFFFFFFF` (подтверждено в Unicorn: `"
        f"`0x{fixture['clamped_overflow_deadline']:X}``).",
        "- **Запись очереди `EDD5` (14 байт):** `+00` тип, `+01..04` время `[1CA9]`, `+05..08` срок (`[1CA9] + EFB[+0C]`, зажато до `FFFFFFFF`), `+09` отправитель (`DH`), `+0A..0D` параметр (`EBP`).",
        "",
        "## 3. Тексты окна и кнопки",
        "",
    ])
    for code in (0x38, 0x4F, 0x80):
        r = next(x for x in fixture["hermits"] if x["offer"] == code)
        lines.extend([
            f"### `{r['offer_hex']}` ({r['name'] if code == 0x38 else 'Онис / Мирон / Эфил' if code == 0x4F else 'Магус / Кочет'})",
            f"- **Текст:** «{r['offer_text']}»",
            f"- **Кнопка 1 (`{r['accept_hex']}`, `{r['accept_handler_hex']}`):** «{r['accept_text']}»",
            f"- **Кнопка 2 (`{r['decline_hex']}`, `{r['decline_handler_hex']}`):** «{r['decline_text']}»",
            "",
        ])
    lines.extend([
        "## 4. Если игрок молчит / отказывается и повтор предложения",
        "",
        "- Отказ (`0x3A`, `0x51`, `0x82`) идёт в общий обработчик `LE:1 E65A` (просто закрывает окно, скрипт мага отдельный отказ не ждёт).",
        "- Сброс бита «уже сказано»:",
    ])
    for r in fixture["hermits"]:
        lines.append(f"  - **{r['name']}:** {r['reoffer_note']}.")
    lines.extend([
        "",
        "## 5. Отличия порта (`SkirmishMessages.cs`, `SkirmishMessageWindow.cs`)",
        "",
        "1. `[3CDA]` не сохраняется в файлах порта ([`SkirmishMessageWindow.cs:9`](../scripts/SkirmishMessageWindow.cs)) — после загрузки сохранения видны только новые сообщения.",
        "2. Счётчик формулировок `[19ED]` отделён от звуков ([`SkirmishMessageWindow.cs:9-10`](../scripts/SkirmishMessageWindow.cs)), чтобы клики без приказа не ломали детерминизм повтора.",
        "3. `MessagePass` выполняется до шагов мира в кадре ([`SkirmishMessageWindow.cs:10-11`](../scripts/SkirmishMessageWindow.cs)) — новое окно печатает первые буквы на 1 проход позже оригинала.",
        "4. Сами условия `38h`/`4Fh`/`80h`, битсеты и порог `0x3C` в `OriginalRufin.cs`…`OriginalKochet.cs` **совпадают с WRK**.",
        "",
        "## Что сделать Claude",
        "",
        "1. Серьёзных расхождений в логике самих предложений `38h`/`4Fh`/`80h` нет; отмеченные 3 отличия — уже документированные `ADAPTER` в `SkirmishMessageWindow.cs`.",
        "2. При желании можно подключить проверку `tests/fixtures/mage-offers.json` в C#-тест `MessageWindowChecks`, чтобы защитить порог `0x3C` и зажим срока `0xFFFFFFFF`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=Path("/tmp/game/Program_Executable_Files"))
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fixture = build_fixture(args.game)
        FIXTURE_PATH.write_text(json.dumps(fixture, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fixture), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({len(fixture['hermits'])} mages) and {DOC_PATH}")
        return 0
    if args.check:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fixture["hermits"]) == 6
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fixture):
            print("ERROR: docs/mage-offers.md out of date", file=sys.stderr)
            return 1
        if args.game.is_dir() and build_fixture(args.game) != fixture:
            print("ERROR: tests/fixtures/mage-offers.json differs from live Unicorn", file=sys.stderr)
            return 1
        print("OK: mage-offers (6 mages)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
