#!/usr/bin/env python3
"""G14: Complete field-level audit of original NORWIND.EXE save files (.sav).

Audits all four container record keys (0x11 state, 0x99 campaign slot, 0x22 arrival staging,
0x66 ended-campaign marker) against NORWIND.EXE (LE:1/LE:2/LE:3), docs/save-format.md,
and C# port files (read-only: OriginalStateWriter.cs, OriginalSaveLoad.cs,
OriginalCampaignSlot.cs, OriginalBlockSave.cs, OriginalScenarioLoad.cs,
OriginalCampaignTransfer.cs, OriginalCampaignArrive.cs).

Findings are addressed to Codex (per docs/gemini-tasks.md).

Usage:
    python3 tools/save_field_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/save_field_audit.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from capstone import CS_ARCH_X86, CS_MODE_32, Cs

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "save-field-audit.json"
DOC_PATH = ROOT / "docs" / "save-field-audit.md"

# Exact LE:1 machine-code anchors for save/load instructions verified in NORWIND.EXE
EXPECTED_LE1_ANCHORS = {
    0x032AA: bytes.fromhex("ba66000000"),          # mov edx, 0x66 (record 0x66 key)
    0x032AF: bytes.fromhex("e8c5c70000"),          # call 0xfa79
    0x0FAC1: bytes.fromhex("be99900000"),          # FAB4: mov esi, 0x9099 (rec 0x11 +00..+12)
    0x0FACD: bytes.fromhex("c607ff"),              # FAB4: mov byte ptr [edi], 0xff (rec 0x11 +13)
    0x0FAD3: bytes.fromhex("be80010000"),          # FAB4: mov esi, 0x180 (rec 0x11 +14..+20)
    0x0FAE2: bytes.fromhex("be7a090000"),          # FAB4: mov esi, 0x97a (rec 0x11 +4D..+F9C)
    0x0FB2E: bytes.fromhex("a1a91c0000"),          # FAB4: mov eax, [0x1ca9] (rec 0x11 +2F)
    0x0FB36: bytes.fromhex("a1da3c0000"),          # FAB4: mov eax, [0x3cda] (rec 0x11 +33)
    0x0FB69: bytes.fromhex("be8e1c0000"),          # FAB4: mov esi, 0x1c8e (rec 0x11 +3C..+44)
    0x0FB78: bytes.fromhex("be971c0000"),          # FAB4: mov esi, 0x1c97 (rec 0x11 +45..+4C)
    0x0FBB7: bytes.fromhex("f625de180000"),        # FAB4: mul byte ptr [0x18de] (w*w!)
    0x0FC14: bytes.fromhex("8b15b2060000"),        # FAB4: mov edx, [0x6b2] (effect pool 0x8000)
    0x0FC34: bytes.fromhex("8b15ba060000"),        # FAB4: mov edx, [0x6ba] (AI blocks)
    0x0FC4B: bytes.fromhex("8b5651"),              # FAB4: mov edx, [esi + 0x51] (16x TRE start)
    0x0FC9C: bytes.fromhex("a0661f0000"),          # FC63: mov al, [0x1f66] (first read byte = +21; skips +00..+20!)
    0x0FDBF: bytes.fromhex("83c709"),              # FC63: add edi, 9 (skips 9B per participant!)
    0x0FE0D: bytes.fromhex("f625de180000"),        # FC63: mul byte ptr [0x18de] (w*w!)
    0x0FE79: bytes.fromhex("a3e0190000"),          # FC63: mov [0x19e0], eax (effect pool end - 0x21)
    0x0FEE1: bytes.fromhex("a1ad1c0000"),          # FEC6: mov eax, [0x1cad] (rec 0x99 +01)
    0x0FEE9: bytes.fromhex("a1b11c0000"),          # FEC6: mov eax, [0x1cb1] (rec 0x99 +05)
    0x0FEF4: bytes.fromhex("beb51c0000"),          # FEC6: mov esi, 0x1cb5 (rec 0x99 +09..+18)
    0x0FF78: bytes.fromhex("a3ad1c0000"),          # FF3A: mov [0x1cad], eax
    0x10582: bytes.fromhex("66ba2200"),            # 10582: mov dx, 0x22 (record 0x22 key)
    0x10A55: bytes.fromhex("f66623"),              # 10A55: mul byte ptr [esi + 0x23] (w*h vs FAB4 w*w!)
    0x196A0: bytes.fromhex("ba66000000"),          # 196A0: mov edx, 0x66 (chest checks ended campaign)
}

# Complete field catalog across all 4 container record types
SAVE_FIELDS: list[dict[str, Any]] = [
    # --- Container framing ---
    {
        "record": "container",
        "offset": "file+0x00",
        "length": "4",
        "ds_source": "DS:3D10",
        "writer_le1": "0xFA27 / 0xFA6B",
        "reader_le1": "0xF8FD",
        "meaning": "Количество записей N в контейнере .sav",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalSaveContainer, OriginalBlockSave",
        "issue_category": "ok",
    },
    {
        "record": "container",
        "offset": "entry+0x00..+0x07",
        "length": "8",
        "ds_source": "DS:3D08 (size), DS:3D0C (key)",
        "writer_le1": "0xFA4C / 0xF983",
        "reader_le1": "0xF919",
        "meaning": "Заголовок записи: dword размер данных + dword ключ ((place_y<<24)|(place_x<<16)|type)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalSaveContainer, OriginalBlockSave",
        "issue_category": "ok",
    },
    # --- Record 0x11: State record ---
    {
        "record": "0x11",
        "offset": "+0x00..+0x12",
        "length": "19 (0x13)",
        "ds_source": "LE:3 0x9099..0x90AB (внутри config. 0x908D..0x90CB)",
        "writer_le1": "0xFAC1..0xFACB",
        "reader_le1": "НЕ ЧИТАЕТСЯ (FC63 читает 0x4D в 1F45, но начинает разбор с 1F66 = +0x21)",
        "meaning": "19 байт из блока config. (в LE:3 инициализированы 0xFF×19; в LE:1 единственная ссылка — FAC1)",
        "documented_in_save_format": "partial (указан адрес DS:9099 без смысла и без отметки о нечтении)",
        "ported_in_csharp": "OriginalStateWriter (копирует ds[0x9099..]; если DS не заполнен из LE:3 — пишет нули); OriginalStateReader не читает",
        "issue_category": "unread_and_zero_if_uninit",
    },
    {
        "record": "0x11",
        "offset": "+0x13",
        "length": "1",
        "ds_source": "константа 0xFF",
        "writer_le1": "0xFACD",
        "reader_le1": "НЕ ЧИТАЕТСЯ",
        "meaning": "Терминатор 0xFF строки/буфера +0x00..+0x12",
        "documented_in_save_format": "partial (упомянуто в разделе 0x99, не в таблице 0x11)",
        "ported_in_csharp": "OriginalStateWriter пишет 0xFF; OriginalStateReader не читает",
        "issue_category": "unread",
    },
    {
        "record": "0x11",
        "offset": "+0x14..+0x20",
        "length": "13 (0x0D)",
        "ds_source": "LE:2 0x0180..0x018C (`game   .epi`)",
        "writer_le1": "0xFAD0..0xFADD",
        "reader_le1": "НЕ ЧИТАЕТСЯ (FC63 пропускает)",
        "meaning": "Имя текущего файла эпизода кампании (ASCIIZ, напр. `game   .epi`, пишется в 308D/310F, открывается в 3396)",
        "documented_in_save_format": "no (упомянуто как '13 байт из DS:180' без смысла и без отметки о нечтении)",
        "ported_in_csharp": "OriginalStateWriter (копирует ds[0x180..]; при нулевом ds пишет нули); OriginalStateReader не читает",
        "issue_category": "unread_and_undocumented",
    },
    {
        "record": "0x11",
        "offset": "+0x21",
        "length": "1",
        "ds_source": "DS:1EC5",
        "writer_le1": "0xFAEE..0xFAF3",
        "reader_le1": "0xFC9C..0xFCA1 (→ 0x1EC5, 0x196 имя карты, вызов 2D9E)",
        "meaning": "Номер файла карты/сценария (`map_1_XX.obe`, 0x15 по умолчанию при загрузке 30C2)",
        "documented_in_save_format": "no (в таблице save-format.md пропущено; есть только в state-record.md)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalBlockSave",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "+0x22..+0x23",
        "length": "2",
        "ds_source": "DS:18DE (w), DS:18E2 (h)",
        "writer_le1": "0xFAF6..0xFB03",
        "reader_le1": "0xFD4B..0xFD6E (сверка с загруженной 2D9E картой), 0x104B1, 0x10A51",
        "meaning": "Ширина и высота карты в клетках (младшие байты)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalBlockSave",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "+0x24..+0x2B",
        "length": "8",
        "ds_source": "DS:190E (cam_x), DS:1912 (cam_y)",
        "writer_le1": "0xFB06..0xFB13",
        "reader_le1": "0xFCD6..0xFCF1 (восстанавливает 190E/1912 и тайлы 1906/190A = >>5)",
        "meaning": "Позиция камеры в пикселях (два dword)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalBlockSave",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "+0x2C..+0x2E",
        "length": "3",
        "ds_source": "DS:6C6 (pool segs), DS:6C7 (armies), DS:6C8 (AI blocks)",
        "writer_le1": "0xFB16..0xFB2B",
        "reader_le1": "0xFD70..0xFD96 (сверка с 2D9E), 0x10A5F",
        "meaning": "Число сегментов пула (6C6), модулей армий (6C7) и ИИ-поселений (6C8)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalBlockSave",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "+0x2F..+0x32",
        "length": "4",
        "ds_source": "DS:1CA9",
        "writer_le1": "0xFB2E..0xFB33",
        "reader_le1": "0xFCF1..0xFCF4 (также обнуляется при загрузке слота в 0xFFEE)",
        "meaning": "Глобальный счётчик игровых тактов миссии (растёт на каждом такте мира; сравнивается в дипломатии EE13/EEDD, копируется в 3CDA в F776, накручивается в 10E2E/10F05)",
        "documented_in_save_format": "no (указано только `+0x2F/+0x33` без смысла)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalWorldStep (OriginalParticipantStats.Grow)",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "+0x33..+0x36",
        "length": "4",
        "ds_source": "LE:3 0x3CDA",
        "writer_le1": "0xFB36..0xFB3B",
        "reader_le1": "0xFCF9..0xFCFC",
        "meaning": "Метка времени (значение `[1CA9]`) последней проверки входящих дипломатических сообщений (`F668 cmp eax, [3cda]`, обновляется в `F77B`, иниц. в `2572`)",
        "documented_in_save_format": "no (не описано ни в save-format.md, ни в state-record.md)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalScenarioLoad (мапит 3CDA..3CDD в l3Base)",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "+0x37..+0x3B",
        "length": "5",
        "ds_source": "DS:19E8..19EC",
        "writer_le1": "0xFB3E..0xFB63",
        "reader_le1": "0xFD01..0xFD28",
        "meaning": "Три 8-битных фазовых счётчика + два индекса ГПСЧ: `19E8` (таймер смены ветра 9BF9/9F02), `19E9` (тик анимации/проверок 9C08/9D30/F629), `19EA` (фаза кадра 42DB/4375), `19EB` (индекс 9E41), `19EC` (индекс 9E55)",
        "documented_in_save_format": "inaccurate (все 5 названы «генераторами случайных чисел»)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalBlockSave",
        "issue_category": "inaccurate_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "+0x3C..+0x44",
        "length": "9",
        "ds_source": "DS:1C8E..1C96",
        "writer_le1": "0xFB66..0xFB73",
        "reader_le1": "0xFD29..0xFD37",
        "meaning": "Состояние ветра: `1C8E` (dword wind_x), `1C92` (dword wind_y), `1C96` (byte направление 0..15, компас 6632; адрес 1C8E публикуется в FS:[0Ch] в 29FD)",
        "documented_in_save_format": "inaccurate (опечатка «девять 9-байтовых блоков» без смысла)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalScenarioInitialize (WindState)",
        "issue_category": "inaccurate_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "+0x45..+0x4C",
        "length": "8",
        "ds_source": "DS:1C97..1C9E",
        "writer_le1": "0xFB75..0xFB82",
        "reader_le1": "0xFD38..0xFD46",
        "meaning": "Ускорение ветра `(dvx, dvy)`: два signed dword в `[-3..+3]`, выбираются случайно при `[19E8]==0` (9F0B..9F32) и прибавляются к `1C8E/1C92` (9E86..9EB9)",
        "documented_in_save_format": "no (указано только «8 байт из DS:1C97» без смысла)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalScenarioInitialize (WindState)",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "+0x4D..+0xF9C (внутри каждого из 16 участников: +0x00..+0x08)",
        "length": "144 (16 × 9)",
        "ds_source": "DS:97A + k*0xF5 + 0..8",
        "writer_le1": "0xFADF..0xFAEC (пишет полные 16×0xF5 = 0xF50)",
        "reader_le1": "НЕ ЧИТАЕТСЯ (0xFDBF `add edi,9; add esi,9` пропускает первые 9 байт каждого участника; сохраняются значения из 2D9E)",
        "meaning": "Первые 9 байт записи участника (номер армии +0, цвет/флаги/статические смещения из карты/EPI)",
        "documented_in_save_format": "partial (указано копирование 0xEC, но не отмечено, что 16×9 байт пишутся впустую)",
        "ported_in_csharp": "OriginalStateWriter пишет все 0xF50; OriginalStateReader повторяет пропуск +0..+8",
        "issue_category": "unread",
    },
    {
        "record": "0x11",
        "offset": "+0x4D..+0xF9C (внутри каждого из 16 участников: +0x09..+0xF4)",
        "length": "3776 (16 × 0xEC)",
        "ds_source": "DS:97A + k*0xF5 + 9..0xF4",
        "writer_le1": "0xFADF..0xFAEC",
        "reader_le1": "0xFDBF..0xFDD7 (плюс 0xFDD9..0xFDF3 обновляют 1C62/1C66/1C6A = ресурсы игрока + 1)",
        "meaning": "Динамическое состояние 16 участников: цепочка объектов (+9/+0E), ресурсы (+18..+27), статистика, отношения (+B9..), инвентарь (+CD..)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "block 2 (+0xF9D)",
        "length": "w*w (mul byte [18DE])",
        "ds_source": "[0x18DA]",
        "writer_le1": "0xFBAC..0xFBBF",
        "reader_le1": "0xFDF7..0xFE09",
        "meaning": "Карта тумана войны (1 байт на клетку). Внимание: FAB4 и FC63 считают `w*w`, а 1045D/10A32 — `w*h`!",
        "documented_in_save_format": "yes (w*w указано, но конфликт с w*h в 1045D/10A32 не отмечен)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad (повторяют w*w)",
        "issue_category": "size_formula_conflict",
    },
    {
        "record": "0x11",
        "offset": "block 3",
        "length": "4*w*w",
        "ds_source": "[0x18EE]",
        "writer_le1": "0xFBC4..0xFBD1",
        "reader_le1": "0xFE0E..0xFE1B",
        "meaning": "Таблица клеток карты (4 байта на клетку: тип тайла, руда, модификаторы)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "block 4",
        "length": "12*w*w",
        "ds_source": "[0x18CE]",
        "writer_le1": "0xFBD6..0xFBDF",
        "reader_le1": "0xFE20..0xFE29",
        "meaning": "Три плоскости занятости (3 × 4 байта на клетку)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "block 5",
        "length": "[6C6] * 0x10000",
        "ds_source": "[0x6AA]",
        "writer_le1": "0xFBE4..0xFBF4",
        "reader_le1": "0xFE2E..0xFE3E (также 0x104B1 читает 1 сегмент участника)",
        "meaning": "Пул объектов мира (сегменты по 64 КБ)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "block 6",
        "length": "[6C6] * 0x2000",
        "ds_source": "[0x6B6]",
        "writer_le1": "0xFBF9..0xFC0F",
        "reader_le1": "0xFE43..0xFE65",
        "meaning": "Пул упакованных маршрутов (OriginalRoutePool)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad",
        "issue_category": "ok",
    },
    {
        "record": "0x11",
        "offset": "block 7",
        "length": "0x8000 (32768)",
        "ds_source": "[0x6B2] (при чтении `[0x19E0] = base + 0x8000 - 0x21`)",
        "writer_le1": "0xFC14..0xFC1F",
        "reader_le1": "0xFE6A..0xFE7E",
        "meaning": "Пул активных эффектов (`OriginalEffectPool`, 992 слота по 0x21 = 33 байта; `[19E0]` — указатель на последний слот, используется в 96D6/9727/1D301/1D53F)",
        "documented_in_save_format": "no (указано только `(хранилище)` без смысла; в OriginalSaveLoad названо `extra`)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad (`extra`)",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "block 8",
        "length": "[6C8] * 0x1A35",
        "ds_source": "[0x6BA]",
        "writer_le1": "0xFC24..0xFC3A",
        "reader_le1": "0xFE83..0xFE99 (также 0x10A32 читает при приходе на карту)",
        "meaning": "Блоки состояния ИИ поселений (`OriginalAiRules`/`OriginalAiSquads`, по 0x1A35 = 6709 байт на поселение)",
        "documented_in_save_format": "inaccurate (названо «записи участников (статистика)»)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad (`settlements`)",
        "issue_category": "inaccurate_in_save_format",
    },
    {
        "record": "0x11",
        "offset": "block 9",
        "length": "для каждой из [6C7] армий: `[slot+0] - [slot+0x51]`",
        "ds_source": "[DS:6CA + i*0x56 + 0x51]..[+0x00]",
        "writer_le1": "0xFC3F..0xFC5B",
        "reader_le1": "0xFE9E..0xFEBA",
        "meaning": "**16 изменяемых копий дерева технологий `ARMY__0x.TRE`** (по одной на каждого участника, грузятся циклом 35E3..3604 перед `ARMY__0x.SPR` в `[slot+0]`) — НЕ `.DAT`!",
        "documented_in_save_format": "inaccurate (ошибочно названо «таблицы шаблонов армии (DAT)»)",
        "ported_in_csharp": "OriginalStateWriter, OriginalStateReader, OriginalSaveLoad (`army-i`)",
        "issue_category": "inaccurate_in_save_format",
    },
    # --- Record 0x99: Campaign slot ---
    {
        "record": "0x99",
        "offset": "+0x00",
        "length": "1",
        "ds_source": "DS:1972",
        "writer_le1": "0xFEDB..0xFEDF",
        "reader_le1": "0xFF81..0xFF89 (ТОЛЬКО если `[1CAD] != 0xFFFFFFFF`!)",
        "meaning": "Номер участника игрока; при `[1CAD] == -1` `FF3A` это поле пропускает (не перезаписывает `1972`)",
        "documented_in_save_format": "partial (условный пропуск в FF3A не отмечен в save-format.md)",
        "ported_in_csharp": "OriginalCampaignSlot, OriginalBlockSave",
        "issue_category": "conditional_read",
    },
    {
        "record": "0x99",
        "offset": "+0x01..+0x04",
        "length": "4",
        "ds_source": "DS:1CAD",
        "writer_le1": "0xFEE1..0xFEE6",
        "reader_le1": "0xFF73..0xFF78, 0x196C8 (комод), 0x1BD64",
        "meaning": "Обратный таймер хода/миссии (`-1` = без таймера; декрементируется в 9C94, при `0x400` показывает предупреждение DEE4(0x490) в 9C7E..9C8F, задаётся в 451E/1C0C3)",
        "documented_in_save_format": "no (в save-format.md только `−1 — нет`; в OriginalCampaignSlot.cs ошибочно названо `message counter`)",
        "ported_in_csharp": "OriginalCampaignSlot, OriginalBlockSave, OriginalMissionRules",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x99",
        "offset": "+0x05..+0x08",
        "length": "4",
        "ds_source": "DS:1CB1",
        "writer_le1": "0xFEE9..0xFEEE",
        "reader_le1": "0xFF89..0xFF8C, 0x19728 (комод проверяет `!= -1`), 0x1BD74",
        "meaning": "Исходный/максимальный лимит таймера хода (перезагружает `[1CAD]` в 9CD5, используется ползунком меню 11441 и флагом комода `0xB515` в 19728)",
        "documented_in_save_format": "no (указано только `DS:1CB1` без смысла)",
        "ported_in_csharp": "OriginalCampaignSlot, OriginalBlockSave",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x99",
        "offset": "+0x09..+0x18",
        "length": "16 (0x10)",
        "ds_source": "DS:1CB5..1CC4",
        "writer_le1": "0xFEF1..0xFEFC",
        "reader_le1": "0xFF91..0xFF9F",
        "meaning": "Таблица очереди/активных участников-людей (hot-seat, терминатор `0xFF`, читается в 447C, 9CB8, 1B6F0, 1BDAE)",
        "documented_in_save_format": "no (указано только «16 байт DS:1CB5» без смысла)",
        "ported_in_csharp": "OriginalCampaignSlot, OriginalBlockSave, OriginalScreenPlayers, OriginalMissionRules",
        "issue_category": "undocumented_in_save_format",
    },
    {
        "record": "0x99",
        "offset": "+0x19..+0x218",
        "length": "512 (0x200)",
        "ds_source": "DS:1CC5..1EC4",
        "writer_le1": "0xFF0A..0xFF14",
        "reader_le1": "0xFFA4..0xFFAE (и 196CD в комоде: копирует 0x160 байт с +0x06 = 1CCB)",
        "meaning": "Сетка кампании, текущее место `[1CC7]/[1CC8]`, таблица мест и предводителей",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalCampaignSlot, OriginalBlockSave",
        "issue_category": "ok",
    },
    {
        "record": "0x99",
        "offset": "+0x219..",
        "length": "[6C9] * 0x841",
        "ds_source": "[0x3E87]",
        "writer_le1": "0xFF19..0xFF2F (также частичное обновление 0x9DA5..0x9DC5)",
        "reader_le1": "0xFFBA..0xFFD1",
        "meaning": "Массив регионов кампании (`OriginalCampaignRegions`, по 2113 байт на регион)",
        "documented_in_save_format": "yes",
        "ported_in_csharp": "OriginalCampaignSlot, OriginalCampaignRegions, OriginalBlockSave",
        "issue_category": "ok",
    },
    # --- Record 0x22: Inter-region transfer staging ---
    {
        "record": "0x22",
        "offset": "+0x00..+0xF4F",
        "length": "3920 (0xF50)",
        "ds_source": "[0x696] (нули при создании 1059C; далее ресурсы/инвентарь уходящего героя)",
        "writer_le1": "0x10594..0x105AA (и запись долей в 106A0+)",
        "reader_le1": "0x10820..0x10890",
        "meaning": "Транзитные ресурсы и инвентарь (16×0xF5) участников, перешедших на эту карту",
        "documented_in_save_format": "partial (упомянуто только создание и обнуление 0xF50)",
        "ported_in_csharp": "OriginalCampaignTransfer, OriginalCampaignArrive",
        "issue_category": "partial_in_save_format",
    },
    {
        "record": "0x22",
        "offset": "+0xF50..+0xF8F (и [6C6]×0x2000)",
        "length": "0x40 + [6C6]*0x2000",
        "ds_source": "DS:1F45 (16 dword счётчиков заполнения) + буферы прибывающих объектов по 0x2000",
        "writer_le1": "0x105AF..0x105E2 (обнуление), 0x1061A..0x10780",
        "reader_le1": "0x105EE..0x10602, 0x108B0..0x10A20",
        "meaning": "Очередь прибывающих объектов по участникам (по 8 КБ на сегмент + 16 dword смещений)",
        "documented_in_save_format": "partial (описано в campaign-transition.md, не полностью в save-format.md)",
        "ported_in_csharp": "OriginalCampaignTransfer, OriginalCampaignArrive",
        "issue_category": "partial_in_save_format",
    },
    # --- Record 0x66: Ended campaign marker ---
    {
        "record": "0x66",
        "offset": "(0 байт)",
        "length": "0",
        "ds_source": "(пустая запись-маркер, ключ 0x00000066)",
        "writer_le1": "0x032AA..0x032B4",
        "reader_le1": "0x196A0..0x196AA (ставит слоту комода статус `[ebp+0x21] = 4`)",
        "meaning": "Маркер завершённой/проигранной кампании в слоте сохранения",
        "documented_in_save_format": "no (полностью отсутствует в docs/save-format.md!)",
        "ported_in_csharp": "НЕ ПЕРЕНЕСЕНО (в OriginalSaveLoad/OriginalCampaignSlot не обрабатывается)",
        "issue_category": "missing_record_type",
    },
]

# DS addresses to exhaustively cross-reference in LE:1 for Codex
XREF_TARGETS = {
    "DS:9099 (rec 0x11 +00..+12)": [0x9099],
    "LE:2 0x0180 (rec 0x11 +14..+20)": [0x0180],
    "DS:1EC5 (rec 0x11 +21)": [0x1EC5],
    "DS:1CA9 (rec 0x11 +2F)": [0x1CA9],
    "LE:3 0x3CDA (rec 0x11 +33)": [0x3CDA],
    "DS:19E8..19EC (rec 0x11 +37..+3B)": [0x19E8, 0x19E9, 0x19EA, 0x19EB, 0x19EC],
    "DS:1C8E..1C96 (rec 0x11 +3C..+44)": [0x1C8E, 0x1C92, 0x1C96],
    "DS:1C97..1C9E (rec 0x11 +45..+4C)": [0x1C97, 0x1C9B],
    "DS:06B2 & 0x19E0 (rec 0x11 block 7)": [0x06B2, 0x19E0],
    "DS:1CAD (rec 0x99 +01)": [0x1CAD],
    "DS:1CB1 (rec 0x99 +05)": [0x1CB1],
    "DS:1CB5..1CB6 (rec 0x99 +09..+18)": [0x1CB5, 0x1CB6],
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_le1_anchors(le1: bytes) -> dict[str, str]:
    out = {}
    for off, expected in EXPECTED_LE1_ANCHORS.items():
        actual = le1[off : off + len(expected)]
        if actual != expected:
            raise AssertionError(
                f"LE:1 anchor mismatch at 0x{off:05X}: expected {expected.hex()}, got {actual.hex()}"
            )
        out[f"0x{off:05X}"] = actual.hex()
    return out


def find_imm32_mem_refs(le1: bytes, addresses: list[int]) -> list[dict[str, str]]:
    """Find every Capstone-verified LE:1 instruction referencing any 32-bit address in `addresses`."""
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    needles = {struct.pack("<I", a): a for a in addresses}
    seen_insns: dict[int, dict[str, str]] = {}
    for needle, target in needles.items():
        start = 0
        while True:
            pos = le1.find(needle, start)
            if pos == -1:
                break
            start = pos + 1
            # Walk back 1..6 bytes to find the instruction start whose encoding covers pos..pos+4
            for back in range(1, 7):
                ip = pos - back
                if ip < 0:
                    continue
                insns = list(md.disasm(le1[ip : ip + 15], ip, count=1))
                if not insns:
                    continue
                ins = insns[0]
                if ins.address + ins.size < pos + 4:
                    continue
                hex_target = f"0x{target:x}"
                if hex_target in ins.op_str.lower() and ins.address not in seen_insns:
                    seen_insns[ins.address] = {
                        "le1": f"0x{ins.address:05X}",
                        "disasm": f"{ins.mnemonic} {ins.op_str}".strip(),
                    }
                    break
    return [seen_insns[k] for k in sorted(seen_insns)]


def collect(game: Path) -> dict[str, Any]:
    exe_path = game / "NORWIND.EXE"
    exe = exe_path.read_bytes()
    le1, le2, le3 = [o["payload"] for o in read_le_objects(exe, INNER_MZ)[1]]

    anchors = verify_le1_anchors(le1)

    # Verify initial LE:3 0x9099..0x90AB (19 bytes of 0xFF) and LE:2 0x0180..0x018C (`game   .epi\0\0`)
    le3_9099 = le3[0x9099 : 0x9099 + 19]
    le2_0180 = le2[0x0180 : 0x0180 + 13]
    assert le3_9099 == b"\xff" * 19, f"Unexpected LE:3 0x9099: {le3_9099.hex()}"
    assert le2_0180 == b"game    .epi\x00", f"Unexpected LE:2 0x0180: {le2_0180!r}"

    xrefs = {label: find_imm32_mem_refs(le1, addrs) for label, addrs in XREF_TARGETS.items()}

    # Categorize findings
    unread_fields = [f for f in SAVE_FIELDS if f["issue_category"] in ("unread", "unread_and_zero_if_uninit", "unread_and_undocumented", "conditional_read")]
    undoc_or_inaccurate = [f for f in SAVE_FIELDS if f["issue_category"] in ("undocumented_in_save_format", "inaccurate_in_save_format", "unread_and_undocumented", "missing_record_type")]

    return {
        "format_version": 1,
        "task": "G14",
        "addressed_to": "Codex",
        "source_sha256": {"NORWIND.EXE": sha256_file(exe_path)},
        "le1_verified_anchors": anchors,
        "initial_exe_values": {
            "le3_9099_19b_hex": le3_9099.hex(),
            "le2_0180_13b_ascii": le2_0180.decode("ascii", errors="replace").rstrip("\x00"),
            "le2_0180_13b_hex": le2_0180.hex(),
        },
        "fields": SAVE_FIELDS,
        "le1_xrefs_for_audited_fields": xrefs,
        "summary": {
            "total_fields_cataloged": len(SAVE_FIELDS),
            "record_types_cataloged": ["container", "0x11", "0x99", "0x22", "0x66"],
            "unread_or_conditional_fields": len(unread_fields),
            "undocumented_or_inaccurate_in_save_format": len(undoc_or_inaccurate),
            "rec11_unreferenced_header_bytes": 33,     # +0x00..+0x20
            "rec11_skipped_participant_prefix_bytes": 144,  # 16 * 9
            "w_times_w_vs_w_times_h_conflict_confirmed": True,
        },
    }


def render_doc(data: dict[str, Any]) -> str:
    s = data["summary"]
    init = data["initial_exe_values"]
    lines = [
        "# G14. Формат сохранения: полный аудит полей и поля без смысла (отчёт для Codex)",
        "",
        "Исходные: [save-format.md](save-format.md), [state-record.md](state-record.md), переводы [`scripts/OriginalStateWriter.cs`](../scripts/OriginalStateWriter.cs), [`scripts/OriginalSaveLoad.cs`](../scripts/OriginalSaveLoad.cs), [`scripts/OriginalCampaignSlot.cs`](../scripts/OriginalCampaignSlot.cs), [`scripts/OriginalBlockSave.cs`](../scripts/OriginalBlockSave.cs), [`scripts/OriginalScenarioLoad.cs`](../scripts/OriginalScenarioLoad.cs), [`scripts/OriginalCampaignTransfer.cs`](../scripts/OriginalCampaignTransfer.cs), [`scripts/OriginalCampaignArrive.cs`](../scripts/OriginalCampaignArrive.cs) (только чтение). Инструмент: [`tools/save_field_audit.py`](../tools/save_field_audit.py), фикстура: [`tests/fixtures/save-field-audit.json`](../tests/fixtures/save-field-audit.json), тест: [`tests/test_save_field_audit.py`](../tests/test_save_field_audit.py).",
        "",
        "Выводы адресованы **Codex** (тема C100 / формат `.sav`). Ни один файл C# или файл задач Codex не изменялся.",
        "",
        "## Сводка находок",
        "",
        f"- Проверено записей и полей формата `.sav`: **{s['total_fields_cataloged']}** по всем **4** типам записей контейнера (`0x11`, `0x99`, `0x22` и не упомянутый в `save-format.md` тип **`0x66`**).",
        f"- **Поля, которые оригинал пишет, но `FC63`/`FF3A` не читают:** `{s['rec11_unreferenced_header_bytes']}` байт заголовка `0x11` (`+0x00..+0x20`: `DS:9099` `19×0xFF`, `0xFF`, `LE:2 0x180` `game   .epi`), **`{s['rec11_skipped_participant_prefix_bytes']}` байт** префиксов участников (`16 × 9` байт `+0..+8`, пропускаемых циклом `FDBF`), а также условный пропуск `DS:1972` в `FF3A` при `[1CAD] == -1`.",
        f"- **Неописанные или неточно описанные поля в [save-format.md](save-format.md): {s['undocumented_or_inaccurate_in_save_format']}** (включая ключевые поправки: блок 9 `[+0]-[+51h]` — это **16 копий деревьев технологий `.TRE`**, а не `.DAT`; блок 7 `[0x6B2]` — **пул активных эффектов**; блок 8 `[0x6BA]` — **блоки ИИ поселений**; `+0x33` `DS:3CDA` — метка последней проверки дипломатии; `+0x3C..+0x4C` — **ветер**; `DS:1CAD`/`1CB1`/`1CB5` — **таймер хода и очередь игроков hot-seat**; запись **`0x66`** — маркер завершённой кампании).",
        "- **Внутренний конфликт оригинала `w×w` vs `w×h`:** `FAB4` (`0xFBB7`) и `FC63` (`0xFE0D`) умножают `mul byte [0x18DE]` (`w×w`), тогда как `1045D` и `10A32` (`0x10A55 mul byte [esi+0x23]`) ищут смещение в записи `0x11` через `w×h×17`!",
        "",
        "## Полная таблица полей файла сохранения",
        "",
        "| Запись | Смещение | Длина | Источник (DS/LE) | Запись LE:1 | Чтение LE:1 | Смысл | В `save-format.md` | Перенесено в C# |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for f in data["fields"]:
        lines.append(
            f"| `{f['record']}` | `{f['offset']}` | `{f['length']}` | {f['ds_source']} | `{f['writer_le1']}` | {f['reader_le1']} | {f['meaning']} | {f['documented_in_save_format']} | {f['ported_in_csharp']} |"
        )

    lines.extend([
        "",
        "## Отдельный список: поля, которые порт пишет нулём/не читает, и поля без описания (с адресами LE:1)",
        "",
        "### 1. Поля, которые пишутся в файл, но не читаются загрузчиком (и где порт может писать нули)",
        "",
        f"- **`0x11 +0x00..+0x12` (`LE:3 0x9099`, 19 Б) и `+0x13` (`0xFF`, 1 Б):** в подлинном `NORWIND.EXE` область `LE:3 0x9099..0x90AB` внутри `config.` (`0x908D..0x90CB`) заполнена `{init['le3_9099_19b_hex'][:12]}…` (`19 × 0xFF`). Единственная прямая ссылка в `LE:1` — `0x0FAC1` (`FAB4`). `FC63` читает `0x4D` байт в `1F45`, но начинает разбор с `1F66` (`+0x21`), полностью игнорируя `+0x00..+0x20`. Если вызывающий код `OriginalStateWriter` не предзагрузил `LE:3 0x9099` в `ds[]`, порт пишет туда 19 нулей.",
        f"- **`0x11 +0x14..+0x20` (`LE:2 0x0180`, 13 Б):** в `NORWIND.EXE` это имя файла эпизода (`{init['le2_0180_13b_ascii']}`, hex `{init['le2_0180_13b_hex']}`), копируемое `0x0FAD3` (`FAB4`) и никогда не читаемое `FC63`. Если вызывающий код `OriginalStateWriter` не предзагрузил `LE:2 0x180`, порт пишет 13 нулей.",
        "- **`0x11 +0x4D..+0xF9C` (`16 × 9 = 144` Б, байты `+0x00..+0x08` каждого участника):** `FAB4` (`0xFADF`) пишет полные `0xF5` байт на каждого из 16 участников, а `FC63` (`0xFDBF add edi, 9; add esi, 9`) копирует только `0xEC` байт (`+0x09..+0xF4`), оставляя `+0x00..+0x08` из `2D9E`.",
        "- **`0x99 +0x00` (`DS:1972`, 1 Б):** `FF3A` (`0xFF81..0xFF89`) пропускает запись в `DS:1972`, когда `[0x1CAD] == 0xFFFFFFFF` (игра без таймера).",
        "- **Запись `0x66` (`0` байт):** создаётся при окончании кампании (`0x032AA..0x032B4`) и проверяется в комоде (`0x196A0..0x196AA`), но в `OriginalSaveLoad`/`OriginalCampaignSlot` пока не представлена.",
        "",
        "### 2. Все адреса `LE:1`, трогающие ранее неописанные или неточно описанные поля",
        "",
    ])
    for label, refs in data["le1_xrefs_for_audited_fields"].items():
        addrs = ", ".join(f"`{r['le1']}` (`{r['disasm']}`)" for r in refs[:12])
        if len(refs) > 12:
            addrs += f" … *(всего {len(refs)} ссылок в фикстуре)*"
        lines.append(f"- **{label}** ({len(refs)} ссылок в `LE:1`): {addrs}")

    lines.extend([
        "",
        "### 3. Конкретные поправки для Codex (документация и комментарии C#)",
        "",
        "1. **[save-format.md](save-format.md), блок 9 (`[+0] − [+0x51]`):** заменить «таблицы шаблонов армии (DAT)» на «16 копий изменяемых деревьев технологий `ARMY__0x.TRE` (по одной на участника, загружаются в `35E3..3604` перед `ARMY__0x.SPR`)».",
        "2. **[save-format.md](save-format.md), блоки 7–8:** уточнить блок 7 (`[0x6B2]`, `0x8000` Б) как пул активных эффектов (`OriginalEffectPool`, `992 × 33` Б), блок 8 (`[0x6BA]`) как блоки ИИ поселений (`0x1A35` Б).",
        "3. **[save-format.md](save-format.md), заголовок `0x11`:** исправить `+0x37..+0x3B` (3 таймера `19E8..19EA` + 2 ГПСЧ `19EB..19EC`), опечатку «девять 9-байтовых» на `+0x3C..+0x4C` (ветер `1C8E..1C96` + ускорение `1C97..1C9E`), добавить смысл `+0x2F` (`1CA9` такты миссии) и `+0x33` (`3CDA` метка последней проверки дипломатии `F668/F77B`), а также описать 4-й ключ контейнера **`0x66`** (`32AA`/`196A0`).",
        "4. **[`scripts/OriginalCampaignSlot.cs`](../scripts/OriginalCampaignSlot.cs) (строка 13):** исправить комментарий `the message counter [1CAD]` на «обратный таймер хода/миссии (`-1` = выкл., `0x1CB1` = лимит, `0x1CB5..1CC4` = очередь игроков hot-seat)».",
        "5. **Прямоугольные карты (`w ≠ h`):** иметь в виду внутреннее расхождение оригинала между `FAB4`/`FC63` (`w×w` на `FBB7`/`FE0D`) и `1045D`/`10A32` (`w×h` на `10A55`) при переносе переходов между картами кампании (C100/M7).",
        "",
        "## Воспроизведение",
        "",
        "```bash",
        'NORTHWIND_GAME=/path/to/Program_Executable_Files python3 tools/save_field_audit.py --game "$NORTHWIND_GAME" --check',
        'NORTHWIND_GAME=/path/to/Program_Executable_Files python3 -m unittest tests/test_save_field_audit.py',
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="G14 save format field audit for Codex")
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--write-fixture", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    data = collect(args.game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    doc_text = render_doc(data)

    if args.write_fixture and not args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        print(f"Wrote {args.fixture}")
        return 0

    if args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.fixture} and {args.doc}")
        return 0

    if args.check:
        if json.loads(args.fixture.read_text(encoding="utf-8")) != data:
            print("ERROR: fixture out of date", file=sys.stderr)
            return 1
        if args.doc.read_text(encoding="utf-8") != doc_text:
            print("ERROR: doc out of date", file=sys.stderr)
            return 1
        print("OK: fixture and doc match live binary audit")
        return 0

    print(fixture_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
