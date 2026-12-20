# G32. Реестр оставшегося кода `LE:1` и `*.WRK`

Инструмент: [`tools/remaining_code_audit.py`](../tools/remaining_code_audit.py), фикстура: [`tests/fixtures/remaining-code.json`](../tests/fixtures/remaining-code.json), тест: [`tests/test_remaining_code_audit.py`](../tests/test_remaining_code_audit.py). Источник покрытия: [`docs/assembly-coverage.json`](assembly-coverage.json), граф вызовов: `call_graph.py (NORWIND.EXE)`.

## 1. Сводка по модулям (`LE:1` + `ARMY__00..05.WRK`)

Всего осталось **`100`** `code`-участков (`4172` Б) без статуса `ported`/`verified` (`unreviewed` = **0 Б**):
- **Приоритет 1 — реальный недозавершённый код (`genuine_remaining_code`)**: **0** участков, **0 Б**.
- **Приоритет 2 — наложения `partial` поверх уже `ported` кода (`partial_over_ported_overlay`)**: **19** участков, **3747 Б** (закрываются чисткой/верификацией пометок после проверки, без переноса нового кода!).
- **Приоритет 3 — точечные 2–7-байтные пометки косвенных вызовов (`cx-c75-*` / `cx-c76-*`)**: **81** участков, **425 Б**.

| Модуль | Всего Б | `ported` Б | `verified` Б | `partial` Б | `unreviewed` Б | Покрытие (`ported+verified`) |
|---|---:|---:|---:|---:|---:|---:|
| `LE:1` | 146882 | 142486 | 320 | 4076 | 0 | **97.22 %** |
| `ARMY__00.WRK` | 5403 | 5403 | 0 | 0 | 0 | **100.00 %** |
| `ARMY__01.WRK` | 4951 | 4909 | 0 | 42 | 0 | **99.15 %** |
| `ARMY__02.WRK` | 6930 | 6822 | 0 | 108 | 0 | **98.44 %** |
| `ARMY__03.WRK` | 13412 | 13406 | 0 | 6 | 0 | **99.96 %** |
| `ARMY__04.WRK` | 411 | 411 | 0 | 0 | 0 | **100.00 %** |
| `ARMY__05.WRK` | 882 | 870 | 0 | 12 | 0 | **98.64 %** |

## 2. Приоритет 1 — Достижимый незавершённый код (главный вклад в 100 % логики) (0 участков, 0 Б)

_Нет участков в этой группе._

## 3. Приоритет 2 — Наложения `partial` поверх `ported` (быстрый прирост покрытия) (19 участков, 3747 Б)

| # | Модуль | Диапазон | Б | Функция / пометка | Вызывающие | Схватка / Кампания | Категория |
|---:|---|---|---:|---|---|---|---|
| 1 | `LE:1` | `0x07497..0x079C0` | 1321 | Procedures translated from the original instructions (xlate_ (`0x07497`) | 0x072FE | да / нет | `partial_over_ported_overlay` |
| 2 | `LE:1` | `0x0FC63..0x0FEC6` | 611 | Procedures translated from the original instructions (xlate_ (`0x0FC63`) | 0x03321 | нет / да | `partial_over_ported_overlay` |
| 3 | `LE:1` | `0x02481..0x02646` | 453 | World initialization with separate data regions and empty ob (`0x02480`) | 0x02D9E | нет / да | `partial_over_ported_overlay` |
| 4 | `LE:1` | `0x09210..0x092FC` | 236 | Unit motion machine: rest/turn/walk/swing/move/frame range/r (`0x09210`) | — | да / нет | `partial_over_ported_overlay` |
| 5 | `LE:1` | `0x08F70..0x0902F` | 191 | Approach and handoff state machine (`0x08F70`) | 0x0843E, 0x08659, 0x086B6 | да / нет | `partial_over_ported_overlay` |
| 6 | `LE:1` | `0x073F5..0x07497` | 162 | Procedures translated from the original instructions (xlate_ (`0x073F5`) | 0x07FA7 | да / нет | `partial_over_ported_overlay` |
| 7 | `LE:1` | `0x0878D..0x0881B` | 142 | Vanishing action of the mages (FS:105): starts the frame ran (`0x0878D`) | — | да / нет | `partial_over_ported_overlay` |
| 8 | `LE:1` | `0x02D9E..0x02DF8` | 90 | Procedures translated from the original instructions (xlate_ (`0x02D9E`) | 0x0307F, 0x03321, 0x0FC63 | нет / да | `partial_over_ported_overlay` |
| 9 | `LE:1` | `0x06EC1..0x06F18` | 87 | Single selection command panel filtered by WorkFlags (`0x06EB2`) | 0x02480, 0x06A73, 0x09D87 | нет / да | `partial_over_ported_overlay` |
| 10 | `LE:1` | `0x08585..0x085CC` | 71 | Unit action 84AA (herd: cell, distance, sub-state, wander 85 (`0x084AA`) | — | да / нет | `partial_over_ported_overlay` |
| 11 | `LE:1` | `0x0945C..0x09498` | 60 | Unit motion machine: rest/turn/walk/swing/move/frame range/r (`0x09210`) | — | да / нет | `partial_over_ported_overlay` |
| 12 | `LE:1` | `0x090E9..0x09124` | 59 | Unit prefix: death dispatch, regeneration, bleeding, rest, f (`0x090E9`) | — | да / нет | `partial_over_ported_overlay` |
| 13 | `LE:1` | `0x0B72D..0x0B764` | 55 | Clear the slots of the table that do not match the template  (`0x0B6B2`) | 0x0B616 | нет / да | `partial_over_ported_overlay` |
| 14 | `LE:1` | `0x093AD..0x093DF` | 50 | Unit motion machine: rest/turn/walk/swing/move/frame range/r (`0x09210`) | — | да / нет | `partial_over_ported_overlay` |
| 15 | `LE:1` | `0x063CB..0x063F7` | 44 | Update health gauge value and threshold color (`0x05679`) | 0x0486D | нет / да | `partial_over_ported_overlay` |
| 16 | `LE:1` | `0x08227..0x0824F` | 40 | FS:E1 unit step dispatcher: six handlers by +14, the next st (`0x08227`) | — | да / нет | `partial_over_ported_overlay` |
| 17 | `LE:1` | `0x093DF..0x09406` | 39 | Unit motion machine: rest/turn/walk/swing/move/frame range/r (`0x09210`) | — | да / нет | `partial_over_ported_overlay` |
| 18 | `LE:1` | `0x09406..0x09429` | 35 | Unit motion machine: rest/turn/walk/swing/move/frame range/r (`0x09210`) | — | да / нет | `partial_over_ported_overlay` |
| 19 | `LE:1` | `0x02480..0x02481` | 1 | World initialization with separate data regions and empty ob (`0x02480`) | 0x02D9E | нет / да | `partial_over_ported_overlay` |

## 4. Приоритет 3 — Косвенные вызовы `cx-c75-*` / `cx-c76-*` (2–7 Б каждый) (81 участков, 425 Б)

| # | Модуль | Диапазон | Б | Функция / пометка | Вызывающие | Схватка / Кампания | Категория |
|---:|---|---|---:|---|---|---|---|
| 1 | `LE:1` | `0x04930..0x04937` | 7 | Pointer over the minimap: object, cursor kind and the mode h (`0x0486D`) | 0x044C0 | нет / да | `indirect_call_overlay_c75_c76` |
| 2 | `LE:1` | `0x12FCE..0x12FD5` | 7 | Dialog that finds a record to load (three ways, cleanup, fie (`0x12FC2`) | 0x12E57, 0x15A0E | нет / да | `indirect_call_overlay_c75_c76` |
| 3 | `LE:1` | `0x1430D..0x14314` | 7 | Stereo IRQ buffer selection and 255 voice dispatch (`0x14201`) | 0x0307F, 0x13849, 0x15B97 | нет / да | `indirect_call_overlay_c75_c76` |
| 4 | `LE:1` | `0x1449A..0x144A1` | 7 | PCM and ambient stereo voices (`0x14201`) | 0x0307F, 0x13849, 0x15B97 | нет / да | `indirect_call_overlay_c75_c76` |
| 5 | `LE:1` | `0x176D5..0x176DC` | 7 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 6 | `LE:1` | `0x176F3..0x176FA` | 7 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 7 | `LE:1` | `0x1ED5F..0x1ED66` | 7 | AI squad step loop and steps 0..3 (`0x1ED26`) | 0x1E7EA | да / да | `indirect_call_overlay_c75_c76` |
| 8 | `LE:1` | `0x1F0B3..0x1F0BA` | 7 | AI squad states 0..3 and the state loop (`0x1F078`) | 0x1E7EA | да / да | `indirect_call_overlay_c75_c76` |
| 9 | `ARMY__01.WRK` | `0x00067..0x0006D` | 6 | Standard unit script (swordsman): init, step, voice (`0x0000`) | ARMY__01.DAT[0] Мечник | да / да | `indirect_call_overlay_c75_c76` |
| 10 | `ARMY__01.WRK` | `0x000E6..0x000EC` | 6 | Standard unit script (archer): init, step, voice (`0x007F`) | ARMY__01.DAT[1] Лучник | да / да | `indirect_call_overlay_c75_c76` |
| 11 | `ARMY__01.WRK` | `0x00557..0x0055D` | 6 | Standard unit script (horseman): init, step, voice (`0x04F0`) | ARMY__01.DAT[7] Всадник | да / да | `indirect_call_overlay_c75_c76` |
| 12 | `ARMY__01.WRK` | `0x00B01..0x00B07` | 6 | Worker (peasant): init, step, voice, AH=7 takes the cargo (`0x0A77`) | ARMY__01.DAT[15] Рабочий | да / да | `indirect_call_overlay_c75_c76` |
| 13 | `ARMY__01.WRK` | `0x00BCB..0x00BD1` | 6 | Worker carrying cargo 3: init, step, effect 1Bh (`0x0B4F`) | ARMY__01.DAT[16] Рабочий | да / да | `indirect_call_overlay_c75_c76` |
| 14 | `ARMY__01.WRK` | `0x00C98..0x00C9E` | 6 | Worker carrying cargo 1/2: init, step, effect 1Ch (`0x0C1C`) | ARMY__01.DAT[17] Рабочий | да / да | `indirect_call_overlay_c75_c76` |
| 15 | `ARMY__01.WRK` | `0x00F52..0x00F58` | 6 | Creature spawner DEF and the breeders F64, FD1 (up to FD1+5C (`0x0DEF`) | ARMY__01.DAT[19] Заговоренный | да / да | `indirect_call_overlay_c75_c76` |
| 16 | `ARMY__02.WRK` | `0x00067..0x0006D` | 6 | Standard unit script (militiaman): init, step, voice (`0x0000`) | ARMY__02.DAT[0] Ополченец | да / да | `indirect_call_overlay_c75_c76` |
| 17 | `ARMY__02.WRK` | `0x000E6..0x000EC` | 6 | Standard unit script (archer): init, step, voice (`0x007F`) | ARMY__02.DAT[1] Лучник | да / да | `indirect_call_overlay_c75_c76` |
| 18 | `ARMY__02.WRK` | `0x01066..0x0106C` | 6 | Catapult (template 16): init, debris, step, voice, loading c (`0x0F86`) | ARMY__02.DAT[16] Катапульта | да / да | `indirect_call_overlay_c75_c76` |
| 19 | `ARMY__02.WRK` | `0x0121B..0x01221` | 6 | Standard unit script (horseman): init, step, voice (`0x11B4`) | ARMY__02.DAT[21] Всадник | да / да | `indirect_call_overlay_c75_c76` |
| 20 | `ARMY__02.WRK` | `0x0153C..0x01542` | 6 | Ballista (template 26): as the catapult with two kinds of de (`0x1462`) | ARMY__02.DAT[26] Балиста | да / да | `indirect_call_overlay_c75_c76` |
| 21 | `ARMY__02.WRK` | `0x0160B..0x01611` | 6 | Unit script 154E: participant scan for kinds 5/0Ah/0Bh/10h,  (`0x154E`) | ARMY__02.DAT[27] Непобедимый | да / да | `indirect_call_overlay_c75_c76` |
| 22 | `ARMY__03.WRK` | `0x00708..0x0070E` | 6 | WRK unit step and action service bridges (`0x06BA`) | ARMY__03.DAT[8] Ворон | да / да | `indirect_call_overlay_c75_c76` |
| 23 | `ARMY__05.WRK` | `0x0005E..0x00064` | 6 | Bird script: init, step with the wound effect and the unit s (`0x0000`) | ARMY__05.DAT[0] Птица | да / да | `indirect_call_overlay_c75_c76` |
| 24 | `ARMY__05.WRK` | `0x002F1..0x002F7` | 6 | Second wolf: wound effect handler 2F7 (`0x02A2`) | ARMY__05.DAT[4] Волк | да / да | `indirect_call_overlay_c75_c76` |
| 25 | `LE:1` | `0x00D17..0x00D1D` | 6 | Formatter of one printf conversion of the runtime library (x (`0x00D17`) | 0x00D1E | нет / да | `indirect_call_overlay_c75_c76` |
| 26 | `LE:1` | `0x01256..0x0125C` | 6 | Procedures translated from the original instructions chunk b (`0x0117F`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 27 | `LE:1` | `0x0125C..0x01262` | 6 | Procedures translated from the original instructions chunk b (`0x0117F`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 28 | `LE:1` | `0x0126E..0x01274` | 6 | Procedure 126C..12F8 translated from the original instructio (`0x0117F`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 29 | `LE:1` | `0x01274..0x0127A` | 6 | Procedure 126C..12F8 translated from the original instructio (`0x0117F`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 30 | `LE:1` | `0x041DE..0x041E4` | 6 | Timer chaining and restore (`0x0418A`) | 0x00010 | нет / да | `indirect_call_overlay_c75_c76` |
| 31 | `LE:1` | `0x04346..0x0434C` | 6 | Object cycle: gate, participants, chains, callback per objec (`0x042BB`) | 0x0307F, 0x11087 | да / да | `indirect_call_overlay_c75_c76` |
| 32 | `LE:1` | `0x08255..0x0825B` | 6 | FS:E1 unit step dispatcher: six handlers by +14, the next st (`0x08227`) | — | да / нет | `indirect_call_overlay_c75_c76` |
| 33 | `LE:1` | `0x0970A..0x09710` | 6 | Effect pool: update every live effect (96CD) and create an e (`0x096CD`) | 0x0307F, 0x11087 | нет / да | `indirect_call_overlay_c75_c76` |
| 34 | `LE:1` | `0x097A6..0x097AC` | 6 | Effect pool: update every live effect (96CD) and create an e (`0x09727`) | 0x070B0, 0x090E9, 0x09210 | да / нет | `indirect_call_overlay_c75_c76` |
| 35 | `LE:1` | `0x0A866..0x0A86C` | 6 | FS:45 object allocator: first-fit search in the chain of the (`0x0A758`) | 0x08917, 0x0A879, 0x0AFDB | да / да | `indirect_call_overlay_c75_c76` |
| 36 | `LE:1` | `0x0AF7D..0x0AF83` | 6 | May this be built here: probe, range rule, template check, l (`0x0AF07`) | 0x0AEA8, 0x22FE4 | да / да | `indirect_call_overlay_c75_c76` |
| 37 | `LE:1` | `0x0C8C1..0x0C8C7` | 6 | Building action dispatch (`0x0C88C`) | — | да / нет | `indirect_call_overlay_c75_c76` |
| 38 | `LE:1` | `0x0D196..0x0D19C` | 6 | Call the script of a template (D182, D19C) (`0x0D182`) | 0x06A73, 0x08A7F | да / да | `indirect_call_overlay_c75_c76` |
| 39 | `LE:1` | `0x0D1B4..0x0D1BA` | 6 | Call the script of a template (D182, D19C) (`0x0D19C`) | 0x0BC2E, 0x22E85 | да / да | `indirect_call_overlay_c75_c76` |
| 40 | `LE:1` | `0x0D3D2..0x0D3D8` | 6 | May template N be placed in a cell: creation check, range ru (`0x0D363`) | 0x0C0F6, 0x221AE | да / да | `indirect_call_overlay_c75_c76` |
| 41 | `LE:1` | `0x112DE..0x112E4` | 6 | Procedures translated from the original instructions (xlate_ (`0x11087`) | 0x03321, 0x10E19 | нет / да | `indirect_call_overlay_c75_c76` |
| 42 | `LE:1` | `0x123F9..0x123FF` | 6 | Procedures translated from the original instructions (xlate_ (`0x123D3`) | 0x084AA, 0x0B47F | да / нет | `indirect_call_overlay_c75_c76` |
| 43 | `LE:1` | `0x1242A..0x12430` | 6 | Visitor service: living target with flag 20000h, script AH=8 (`0x12406`) | 0x0902F | да / нет | `indirect_call_overlay_c75_c76` |
| 44 | `LE:1` | `0x12462..0x12468` | 6 | Goods handler dispatch and item slots (`0x1243A`) | 0x0902F, 0x0CC7B | да / нет | `indirect_call_overlay_c75_c76` |
| 45 | `LE:1` | `0x134BC..0x134C2` | 6 | Procedures translated from the original instructions (xlate_ (`0x1346C`) | 0x12E57, 0x159E8, 0x15A0E | нет / да | `indirect_call_overlay_c75_c76` |
| 46 | `LE:1` | `0x134CB..0x134D1` | 6 | Procedures translated from the original instructions (xlate_ (`0x1346C`) | 0x12E57, 0x159E8, 0x15A0E | нет / да | `indirect_call_overlay_c75_c76` |
| 47 | `LE:1` | `0x134EC..0x134F2` | 6 | Procedures translated from the original instructions (xlate_ (`0x134E2`) | 0x1346C, 0x13849 | нет / да | `indirect_call_overlay_c75_c76` |
| 48 | `LE:1` | `0x1422C..0x14232` | 6 | Audio interrupt entry and reentry (`0x14201`) | 0x0307F, 0x13849, 0x15B97 | нет / да | `indirect_call_overlay_c75_c76` |
| 49 | `LE:1` | `0x1771A..0x17720` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 50 | `LE:1` | `0x17744..0x1774A` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 51 | `LE:1` | `0x1774F..0x17755` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 52 | `LE:1` | `0x1775D..0x17763` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 53 | `LE:1` | `0x1776B..0x17771` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 54 | `LE:1` | `0x17779..0x1777F` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 55 | `LE:1` | `0x17797..0x1779D` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 56 | `LE:1` | `0x177BD..0x177C3` | 6 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 57 | `LE:1` | `0x176BF..0x176C4` | 5 | Procedure 176BF..17A9E translated from the original instruct (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 58 | `LE:1` | `0x00824..0x00828` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 59 | `LE:1` | `0x008E6..0x008EA` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 60 | `LE:1` | `0x008FF..0x00903` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 61 | `LE:1` | `0x0091D..0x00921` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 62 | `LE:1` | `0x00948..0x0094C` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 63 | `LE:1` | `0x0097B..0x0097F` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 64 | `LE:1` | `0x0099C..0x009A0` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 65 | `LE:1` | `0x009BB..0x009BF` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 66 | `LE:1` | `0x009F4..0x009F8` | 4 | Procedure of the runtime library with LES translated from th (`0x00785`) | 0x004D5 | нет / да | `indirect_call_overlay_c75_c76` |
| 67 | `LE:1` | `0x0DF1E..0x0DF21` | 3 | Put a message record into the queue and call its handler (DE (`0x0DEE4`) | 0x02480, 0x05580, 0x05593 | да / да | `indirect_call_overlay_c75_c76` |
| 68 | `LE:1` | `0x0E561..0x0E564` | 3 | Panel callback loop (`0x0E559`) | 0x044C0 | нет / да | `indirect_call_overlay_c75_c76` |
| 69 | `LE:1` | `0x0EE2A..0x0EE2D` | 3 | Queue and dispatch a message (`0x0EDD5`) | 0x044C0, 0x04E40, 0x0D895 | да / да | `indirect_call_overlay_c75_c76` |
| 70 | `LE:1` | `0x123B6..0x123B9` | 3 | Per-update loop of the held items (AH=1 handler call for eve (`0x12383`) | 0x0307F | нет / да | `indirect_call_overlay_c75_c76` |
| 71 | `LE:1` | `0x12542..0x12545` | 3 | Use an item at a cell/object: handler AH = 3 (`0x124FD`) | 0x055E0, 0x05679 | нет / да | `indirect_call_overlay_c75_c76` |
| 72 | `LE:1` | `0x18ECB..0x18ECE` | 3 | Menu callback loop (`0x18EC5`) | 0x18741, 0x18C7F, 0x1A0C2 | нет / да | `indirect_call_overlay_c75_c76` |
| 73 | `LE:1` | `0x1905B..0x1905E` | 3 | Procedures translated from the original instructions (xlate_ (`0x18EC5`) | 0x18741, 0x18C7F, 0x1A0C2 | нет / да | `indirect_call_overlay_c75_c76` |
| 74 | `LE:1` | `0x1A8BF..0x1A8C2` | 3 | Procedures translated from the original instructions (xlate_ (`0x1A8A4`) | 0x199B9, 0x1A0C2 | нет / да | `indirect_call_overlay_c75_c76` |
| 75 | `LE:1` | `0x1A8CC..0x1A8CF` | 3 | Procedures translated from the original instructions (xlate_ (`0x1A8A4`) | 0x199B9, 0x1A0C2 | нет / да | `indirect_call_overlay_c75_c76` |
| 76 | `LE:1` | `0x1B5A3..0x1B5A6` | 3 | Calls over the widget tables of the campaign screens (1B588, (`0x1B518`) | 0x19D06 | нет / да | `indirect_call_overlay_c75_c76` |
| 77 | `LE:1` | `0x1C6EF..0x1C6F2` | 3 | Procedures translated from the original instructions (xlate_ (`0x1C399`) | 0x1A24E | нет / да | `indirect_call_overlay_c75_c76` |
| 78 | `LE:1` | `0x005E7..0x005E9` | 2 | Runtime initializer callback selection (`0x004D5`) | 0x0015F, 0x0018C | нет / да | `indirect_call_overlay_c75_c76` |
| 79 | `LE:1` | `0x00637..0x00639` | 2 | Procedure translated from the original instructions (xlate_x (`0x005F5`) | 0x0045F | нет / да | `indirect_call_overlay_c75_c76` |
| 80 | `LE:1` | `0x16A84..0x16A86` | 2 | Smacker setup and dispatch (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |
| 81 | `LE:1` | `0x176BE..0x176BF` | 1 | Masked 4x4 block loop (`0x169BF`) | 0x1588B | нет / да | `indirect_call_overlay_c75_c76` |

### Примечание: `unknown` (не-`code`) `partial` участки в `*.WRK`

- `ARMY__02.WRK 0x00221..0x00251` (48 Б, `unknown`): `castle-production-table, army__02-building-fe` — таблицы производства, не исполняемый код.
- `ARMY__02.WRK 0x00336..0x0034E` (24 Б, `unknown`): `barracks-production-table, army__02-building-263` — таблицы производства, не исполняемый код.

## Что сделать Claude

1. **Крупнейшие реальные остатки логики (Приоритет 1 — закрывают основной объём `partial` в `LE:1`):**
2. **Быстрая очистка наложений `partial` поверх уже `ported` участков (Приоритет 2 — снимает сотни ложных байт `partial` в `data/reverse_engineering/annotations.json`):**
   - `LE:1 0x07497..0x079C0` (**1321 Б**): пометки `route-search-state-machine, le1-block-g73f5-73f5` — проверить, закрыт ли участок уже перенесённой реализацией, и перевести/удалить устаревшую `partial`-пометку.
   - `LE:1 0x0FC63..0x0FEC6` (**611 Б**): пометки `le1-block-save-fc63, cx-c101-real-map-read` — проверить, закрыт ли участок уже перенесённой реализацией, и перевести/удалить устаревшую `partial`-пометку.
   - `LE:1 0x02481..0x02646` (**453 Б**): пометки `le1-block-g2481-2481, cx-c101-empty-world-init` — проверить, закрыт ли участок уже перенесённой реализацией, и перевести/удалить устаревшую `partial`-пометку.
   - `LE:1 0x09210..0x092FC` (**236 Б**): пометки `worker-animation-dispatch, le1-unit-motion-9210, cx-c71-dispatch, gm-c81-09210-motion-dispatch` — проверить, закрыт ли участок уже перенесённой реализацией, и перевести/удалить устаревшую `partial`-пометку.
   - `LE:1 0x08F70..0x0902F` (**191 Б**): пометки `worker-approach, le1-unit-actions-8f70, cx-c71-approach, gm-c81-08f70-worker-approach` — проверить, закрыт ли участок уже перенесённой реализацией, и перевести/удалить устаревшую `partial`-пометку.
3. **Точечные `cx-c75-*` / `cx-c76-*` (Приоритет 3):** закрывать пакетно по мере завершения диспетчера косвенных вызовов (`docs/indirect-jumps.md`, `C75`/`C76`).
4. **Чем проверить:**
   - Обновить и сверить реестр: `NORTHWIND_GAME="$NORTHWIND_GAME" python3 tools/remaining_code_audit.py --game "$NORTHWIND_GAME" --write && python3 tools/remaining_code_audit.py --game "$NORTHWIND_GAME" --check`.
   - Тест (нехрупкий по G25): `python3 -m unittest tests/test_remaining_code_audit.py`.
