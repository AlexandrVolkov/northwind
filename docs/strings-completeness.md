# G22 (C85). Полнота адресного индекса строк по ссылкам из кода

Отчёт и фикстура [strings-completeness-audit.json](../tests/fixtures/strings-completeness-audit.json) сгенерированы инструментом [strings_completeness_audit.py](../tools/strings_completeness_audit.py) по подлинному `NORWIND.EXE` (`SHA-256: eb52f043143d763f…`), всем 6 `ARMY__00..05.DAT`, всем 3 `*.EPI` и текущему индексу [strings.json](../data/strings.json) (**518** установленных адресов, см. [strings.md](strings.md); исходный `data/strings.json` не изменялся).

## 1. Доказательство полноты по ссылкам из кода

- **`.DAT` (все 6 файлов):** в `ARMY__00..05.DAT` ровно **159** уникальных адресов имён/подсказок команд; в `data/strings.json` — **159** (**100% покрытие**).
- **`.EPI` (все 3 файла):** ровно **9** непустых имён участников; в `data/strings.json` — **9** (**100% покрытие**).
- **`LE:3` (`785` уникальных целей fixups):** из 346 адресов `strings.json` доказательно не хватало лишь **1** двубайтного строкового суффикса слота сохранения `LE:3 0x90C9` (`'00'`, ссылки `1885F/18878/196FD/1CEB9`).
- **`LE:2` (`406` уникальных целей fixups):** в `data/strings.json` **вообще не было ни одной записи `LE:2`** (`0` адресов). По прямым fixups `LE:1 → LE:2` и таблице указателей `LE:2 0x0318..0x033C` доказательно выявлено **51** дополнительных строковых полей `LE:2` (включая **2 игровые CP866 FF-строки** `LE:2 0x284F` `' Свободная память: '` и `0x2863` `' Kb'`, а также **9 сообщений об ошибках запуска** включая CP866 `'Вставьте CD-ROM c игрой!\n'`).
- **Остаток неучтённых 4+ символьных строк по всем fixups `LE:1 → LE:2/LE:3` после объединения (518 + 52 = 570):** **0**.

### Распределение 52 новых доказанных строковых полей по категориям

| Категория | Количество |
|---|---:|
| `cli_or_token` | 5 |
| `filename_template` | 27 |
| `ingame_ui_cp866` | 2 |
| `printf_format` | 5 |
| `save_slot_token` | 1 |
| `startup_error` | 8 |
| `startup_error_cp866` | 1 |
| `watcom_runtime` | 3 |

## 2. Доказанные дополнительные строковые поля (по ссылкам из кода `LE:1`)

| Источник | Смещение | Длина | Терм. | Категория | Ссылки из кода | Текст (CP866) |
|---|---|---:|---|---|---|---|
| `LE:2` | `0x0004` | 3 | `0x00` | `printf_format` | LE:1 0x0008F | `\n%s` |
| `LE:2` | `0x0008` | 3 | `0x00` | `printf_format` | LE:1 0x000AC | `\n%s` |
| `LE:2` | `0x000C` | 2 | `0x00` | `printf_format` | LE:1 0x000DD | `%s` |
| `LE:2` | `0x000F` | 2 | `0x00` | `printf_format` | LE:1 0x00106 | `%s` |
| `LE:2` | `0x0012` | 2 | `0x00` | `printf_format` | LE:1 0x00130 | `%s` |
| `LE:2` | `0x0015` | 29 | `0x00` | `startup_error` | LE:2 0x0318 (1-based [edx*4+0x0314] at LE:1 0x000D7) | `File with palette not found!\n` |
| `LE:2` | `0x0033` | 27 | `0x00` | `startup_error` | LE:2 0x031C (1-based [edx*4+0x0314] at LE:1 0x000D7) | `XMS memory allocate error!\n` |
| `LE:2` | `0x004F` | 25 | `0x00` | `startup_error` | LE:2 0x0320 (1-based [edx*4+0x0314] at LE:1 0x000D7) | `VESA video not detected!\n` |
| `LE:2` | `0x0069` | 26 | `0x00` | `startup_error` | LE:2 0x0324 (1-based [edx*4+0x0314] at LE:1 0x000D7) | `File with font not found!\n` |
| `LE:2` | `0x0084` | 27 | `0x00` | `startup_error` | LE:2 0x0328 (1-based [edx*4+0x0314] at LE:1 0x000D7) | `DOS memory allocate error!\n` |
| `LE:2` | `0x00A0` | 22 | `0x00` | `startup_error` | LE:2 0x032C (1-based [edx*4+0x0314] at LE:1 0x000D7) | `DPMI error! (INT 31h)\n` |
| `LE:2` | `0x00B7` | 22 | `0x00` | `startup_error` | LE:2 0x0330 (direct [0x0330] at LE:1 0x00100) | `Initialization error!\n` |
| `LE:2` | `0x00CE` | 13 | `0x00` | `startup_error` | LE:2 0x0334 (direct [0x0334] at LE:1 0x0012A) | `Fatal error!\n` |
| `LE:2` | `0x00DC` | 25 | `0x00` | `startup_error_cp866` | LE:2 0x0338 (direct [0x0338] at LE:1 0x00089, LE:1 0x000A6) | `Вставьте CD-ROM c игрой!\n` |
| `LE:2` | `0x00F8` | 47 | `0x00` | `watcom_runtime` | LE:1 0x012C6 | `Not enough memory to allocate file structures\r\n` |
| `LE:2` | `0x0128` | 35 | `0x00` | `watcom_runtime` | LE:1 0x01537 | `Floating-point support not loaded\r\n` |
| `LE:2` | `0x2AC2` | 17 | `0x00` | `watcom_runtime` | LE:1 0x0017E | `Stack Overflow!\r\n` |
| `LE:2` | `0x0168` | 8 | `0x00` | `filename_template` | LE:1 0x03B24, LE:1 0x03BAB, LE:1 0x18AFE | `work.spr` |
| `LE:2` | `0x0174` | 10 | `0x00` | `filename_template` | LE:1 0x03C09 | `color1.pal` |
| `LE:2` | `0x0180` | 12 | `0x00` | `filename_template` | LE:1 0x0308E, LE:1 0x03110, LE:1 0x03397 (+1) | `game    .epi` |
| `LE:2` | `0x0190` | 12 | `0x00` | `filename_template` | LE:1 0x02E18, LE:1 0x1051F, LE:1 0x1E6D7 | `scena_01.scn` |
| `LE:2` | `0x01A0` | 12 | `0x00` | `filename_template` | LE:1 0x033F7, LE:1 0x03440, LE:1 0x03545 (+1) | `army__00.spr` |
| `LE:2` | `0x01B0` | 12 | `0x00` | `filename_template` | LE:1 0x03423, LE:1 0x03571 | `army__00.dat` |
| `LE:2` | `0x01C0` | 12 | `0x00` | `filename_template` | LE:1 0x03418, LE:1 0x03495, LE:1 0x03566 (+1) | `army__00.wrk` |
| `LE:2` | `0x01E0` | 12 | `0x00` | `filename_template` | LE:1 0x0340D, LE:1 0x0347E, LE:1 0x0355B (+1) | `army__00.fx ` |
| `LE:2` | `0x01F0` | 12 | `0x00` | `filename_template` | LE:1 0x03031, LE:1 0x03402, LE:1 0x03457 (+2) | `army__00.tre` |
| `LE:2` | `0x0200` | 12 | `0x00` | `filename_template` | LE:1 0x054D1 | `army__00.pic` |
| `LE:2` | `0x0210` | 12 | `0x00` | `filename_template` | LE:1 0x02F88 | `color_00.tab` |
| `LE:2` | `0x0220` | 12 | `0x00` | `filename_template` | LE:1 0x06B79 | `fade_col.tab` |
| `LE:2` | `0x0230` | 11 | `0x00` | `filename_template` | LE:1 0x06B15 | `font_01.fnt` |
| `LE:2` | `0x023C` | 11 | `0x00` | `filename_template` | LE:1 0x02CE0, LE:1 0x11194, LE:1 0x11262 (+12) | `screens.scr` |
| `LE:2` | `0x0254` | 8 | `0x00` | `filename_template` | LE:1 0x03B49, LE:1 0x03BD5 | `work.fx ` |
| `LE:2` | `0x0278` | 12 | `0x00` | `filename_template` | LE:1 0x1520A, LE:1 0x15221, LE:1 0x152A0 | `screen00.pcx` |
| `LE:2` | `0x0288` | 10 | `0x00` | `filename_template` | LE:1 0x153E6, LE:1 0x15425, LE:1 0x15455 | `config.   ` |
| `LE:2` | `0x0294` | 7 | `0x00` | `filename_template` | LE:1 0x18C4C | `menu.fx` |
| `LE:2` | `0x029C` | 8 | `0x00` | `filename_template` | LE:1 0x18AD9 | `menu.spr` |
| `LE:2` | `0x02A8` | 12 | `0x00` | `filename_template` | LE:1 0x15480, LE:1 0x154C7 | `messages.txt` |
| `LE:2` | `0x02B8` | 17 | `0x00` | `filename_template` | LE:1 0x0C7AC, LE:1 0x0C7BB, LE:1 0x0F8E3 (+9) | `save\game_00 .sav` |
| `LE:2` | `0x02D8` | 9 | `0x00` | `filename_template` | LE:1 0x18979 | `menu1.pal` |
| `LE:2` | `0x02E4` | 9 | `0x00` | `filename_template` | LE:1 0x1899D | `menu2.pal` |
| `LE:2` | `0x02F0` | 12 | `0x00` | `filename_template` | LE:1 0x18AB9 | `menu_col.tab` |
| `LE:2` | `0x0300` | 8 | `0x00` | `filename_template` | LE:1 0x18A2D, LE:1 0x19ACF | `menu.fnt` |
| `LE:2` | `0x030C` | 10 | `0x00` | `filename_template` | LE:1 0x18A51, LE:1 0x19AEF | `scroll.fnt` |
| `LE:2` | `0x1ED4` | 12 | `0x00` | `filename_template` | LE:1 0x0695D | `help    .pic` |
| `LE:2` | `0x1EE1` | 2 | `0x00` | `cli_or_token` | LE:1 0x04272 | `cd` |
| `LE:2` | `0x1EE4` | 11 | `0x00` | `cli_or_token` | LE:1 0x0429B, LE:1 0x042A0 | `?:\7bitlabs` |
| `LE:2` | `0x1EF0` | 16 | `0x00` | `cli_or_token` | LE:1 0x0310B, LE:1 0x1A256, LE:1 0x1C2EF | `game    demo    ` |
| `LE:2` | `0x1F02` | 2 | `0x00` | `cli_or_token` | LE:1 0x037E1 | `D2` |
| `LE:2` | `0x1F05` | 2 | `0x00` | `cli_or_token` | LE:1 0x037D3 | `D1` |
| `LE:2` | `0x284F` | 19 | `0xFF` | `ingame_ui_cp866` | LE:1 0x036BF | ` Свободная память: ` |
| `LE:2` | `0x2863` | 3 | `0xFF` | `ingame_ui_cp866` | LE:1 0x036E1 | ` Kb` |
| `LE:3` | `0x90C9` | 2 | `0x00` | `save_slot_token` | LE:1 0x1885F, LE:1 0x18878, LE:1 0x196FD (+1) | `00` |

## 3. Эвристические находки БЕЗ ссылок из кода (НЕ доказанные)

Ниже перечислены **18** строкоподобных фрагментов, для которых **не найдено** ни одного прямого fixup `LE:1` или записи таблицы указателей (приведены отдельно и не включаются в доказанную полноту):

| Источник | Смещение | Длина | Зона / причина отсутствия ссылки | Фрагмент |
|---|---|---:|---|---|
| `LE:2` | `0x01D0` | 12 | LE:2 filename block (no LE:1 fixup) | `army__00.ani` |
| `LE:2` | `0x0248` | 8 | LE:2 filename block (no LE:1 fixup) | `work.pic` |
| `LE:2` | `0x0260` | 11 | LE:2 filename block (no LE:1 fixup) | `cartoon.dod` |
| `LE:2` | `0x026C` | 11 | LE:2 filename block (no LE:1 fixup) | `xmi_lib.mus` |
| `LE:2` | `0x02CC` | 8 | LE:2 filename block (no LE:1 fixup) | `menu.pal` |
| `LE:2` | `0x1EC7` | 12 | LE:2 config/exe literals (no LE:1 fixup) | `our_game.exe` |
| `LE:3` | `0x47D0` | 7 | Embedded AIL3DIG driver #1 (internal driver text, not referenced as game string) | `AIL3DIG` |
| `LE:3` | `0x488A` | 39 | Embedded AIL3DIG driver #1 (internal driver text, not referenced as game string) | `Creative Labs Sound Blaster 16 or AWE32` |
| `LE:3` | `0x4CD6` | 7 | Embedded AIL3DIG driver #1 (internal driver text, not referenced as game string) | `BLASTER` |
| `LE:3` | `0x52E4` | 7 | Embedded AIL3DIG driver #2 (internal driver text, not referenced as game string) | `AIL3DIG` |
| `LE:3` | `0x539E` | 50 | Embedded AIL3DIG driver #2 (internal driver text, not referenced as game string) | `Creative Labs Sound Blaster Pro or 100% compatible` |
| `LE:3` | `0x57EA` | 7 | Embedded AIL3DIG driver #2 (internal driver text, not referenced as game string) | `BLASTER` |
| `LE:3` | `0x5DAF` | 7 | Embedded AIL3DIG driver #3 (internal driver text, not referenced as game string) | `AIL3DIG` |
| `LE:3` | `0x5E69` | 46 | Embedded AIL3DIG driver #3 (internal driver text, not referenced as game string) | `Creative Labs Sound Blaster or 100% compatible` |
| `LE:3` | `0x62B5` | 7 | Embedded AIL3DIG driver #3 (internal driver text, not referenced as game string) | `BLASTER` |
| `LE:3` | `0x1FFD` | 71 | Unreferenced dialog gap between 0EFB pointer targets | `Присоединяюсь к вашему союзу %n1` |
| `LE:3` | `0x312A` | 33 | Unreferenced dialog gap between 0EFB pointer targets | ` лесу, я не буду воевать с тобой` |
| `LE:3` | `0x3237` | 34 | Unreferenced dialog gap between 0EFB pointer targets | ` Калач, я не буду воевать с тобой` |

## 4. Команды воспроизведения

```sh
python3 tools/strings_completeness_audit.py --game "$NORTHWIND_GAME" --write-fixture --write-doc
NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_strings_completeness.py -v
```
