# G53. `LE:3` и строки: остаток G21/G22

Генератор: [le3_strings_remaining_audit.py](../tools/le3_strings_remaining_audit.py), фикстура: [le3-strings-remaining.json](../tests/fixtures/le3-strings-remaining.json), тест: [test_le3_strings_remaining.py](../tests/test_le3_strings_remaining.py). Существующие пометки `cx-*` и прежние `gm-le3-*` **не изменены**.

## Итог полноты

- Размер `LE:3`: **61833 Б** (`0x00000..0x0F189`).
- Новые проверенные пометки `gm-le3-…` (`classification: data`, `status: verified`): **39 участков**, **+6101 Б**:
  - Таблицы и глобалы с прямыми поправками `LE:1`: **18** (2488 Б).
  - Блоки строк, уже входящих в `data/strings.json`: **11** (1063 Б).
  - Хвосты `0xFF`-заполнения 10 фиксированных слотов финала (`E26B..EC8D`): **10** (2550 Б).
- Итоговое покрытие `LE:3`: **57249 / 61833 Б (92.6 %)**; остаток без прямых поправок `LE:1`: **4584 Б** (7 промежутков).
- Полнота строк (`data/strings.json`): всего **518** адресов (**346** в `LE:3`). Длинных (≥ 4 Б, NUL/FF-терминированных) строк с поправками `LE:1` **вне** 518 известных адресов: **0**.
- Единственная короткая ASCII-таблица вне `data/strings.json`: **`0x0B756..0x0B75A`** (` _ +`, 4 Б, `LE:1 0x1BEC9`, `in_strings_json=False`).

## Новые пометки `gm-le3-…` (`verified`)

| Пометка | Диапазон | Б | Тип | Поправки `LE:1` | Проверка | Назначение |
|---|---|---:|---|---|---|---|
| `gm-le3-00000-ui-flag-word` | `0x00000..0x00002` | 2 | `le1_fixup` | 0x00000 | `zero` | LE:3 zero-init global word 0000..0001 (LE:1 02541) |
| `gm-le3-00004-ui-flag-byte` | `0x00004..0x00005` | 1 | `le1_fixup` | 0x00004 | `zero` | LE:3 zero-init global byte 0004 (LE:1 04875) |
| `gm-le3-0000e-ui-state-dword` | `0x0000E..0x00012` | 4 | `le1_fixup` | 0x0000E | `zero` | LE:3 zero-init global dword 000E..0011 (LE:1 04E37) |
| `gm-le3-0004c-sound-ui-bytes` | `0x0004C..0x0004E` | 2 | `le1_fixup` | 0x0004C, 0x0004D | `zero` | LE:3 zero-init global bytes 004C..004D (LE:1 02555, 068DB) |
| `gm-le3-00438-strings-count-squad` | `0x00438..0x0044B` | 19 | `strings_json` | — | `9f827b6c3a…` | CP866 labels 'Численность ' and 'Отряд' (data/strings.json) |
| `gm-le3-004b7-string-turn-transition` | `0x004B7..0x004F0` | 57 | `strings_json` | 0x004C4 | `6bd9394f00…` | CP866 label 'Переход хода ...' (data/strings.json, LE:1 fixup 04C4) |
| `gm-le3-0079a-army03-obe-and-globals` | `0x0079A..0x007D4` | 58 | `le1_fixup` | 0x0079A, 0x007A3, 0x007B8, 0x007BC (+1) | `516b890ea3…` | Filename 'army__03.obe' (data/strings.json) and adjacent runtime fields (7 LE:1 fixups) |
| `gm-le3-01ffd-strings-alliance` | `0x01FFD..0x02044` | 71 | `strings_json` | — | `d0809de13b…` | Diplomacy alliance CP866 dialog strings (data/strings.json 8190, 8223) |
| `gm-le3-0312a-string-peace-forest` | `0x0312A..0x0314B` | 33 | `strings_json` | — | `fc7632cc4f…` | Diplomacy CP866 string fragment (data/strings.json 12586) |
| `gm-le3-03237-string-peace-kalach` | `0x03237..0x03259` | 34 | `strings_json` | — | `9e10fa6208…` | Diplomacy CP866 string fragment (data/strings.json 12855) |
| `gm-le3-0396d-strings-campaign-events` | `0x0396D..0x03B27` | 442 | `strings_json` | — | `b3288a9dcc…` | Campaign event CP866 dialog block (7 entries in data/strings.json) |
| `gm-le3-03b4e-string-choose-nation` | `0x03B4E..0x03B5D` | 15 | `strings_json` | — | `f8319365e1…` | CP866 diplomacy UI label 'Выберите народ' (data/strings.json 15182) |
| `gm-le3-03b84-string-their-offers` | `0x03B84..0x03B94` | 16 | `strings_json` | — | `5d3dcb8f84…` | CP866 diplomacy UI label 'Их предложения:' (data/strings.json 15236) |
| `gm-le3-03bbb-string-our-offers` | `0x03BBB..0x03BCC` | 17 | `strings_json` | — | `e5d0fd257c…` | CP866 diplomacy UI label 'Наши предложения' (data/strings.json 15291) |
| `gm-le3-03bf3-string-send-reply` | `0x03BF3..0x03C01` | 14 | `strings_json` | — | `12f7b217d1…` | CP866 diplomacy UI label 'Послать ответ' (data/strings.json 15347) |
| `gm-le3-03cd1-runtime-globals` | `0x03CD1..0x03CDE` | 13 | `le1_fixup` | 0x03CD1, 0x03CD9, 0x03CDA | `zero` | LE:3 zero-init globals 3CD1..3CDD (LE:1 0F622, 0F614, 02573) |
| `gm-le3-03d20-runtime-globals` | `0x03D20..0x03D45` | 37 | `le1_fixup` | 0x03D20, 0x03D21, 0x03D25, 0x03D29 (+1) | `zero` | LE:3 zero-init globals 3D20..3D44 (10 LE:1 fixups, 10076..10136) |
| `gm-le3-04515-strings-item-names` | `0x04515..0x0466E` | 345 | `strings_json` | — | `077c9676bb…` | 24 CP866 item/artifact names (data/strings.json 17685..18012) |
| `gm-le3-09086-audio-runtime-bytes` | `0x09086..0x0908D` | 7 | `le1_fixup` | 0x09086, 0x09087, 0x09088, 0x0908C | `zero` | LE:3 zero-init audio/driver globals 9086..908C (7 LE:1 fixups) |
| `gm-le3-0992e-intro-smk` | `0x0992E..0x0993C` | 14 | `le1_fixup` | 0x09932 | `6cb5abc4c9…` | Padding + 'intro.smk\0' filename (data/strings.json 39218, LE:1 15714) |
| `gm-le3-09a80-video-handle` | `0x09A80..0x09A84` | 4 | `le1_fixup` | 0x09A80 | `zero` | LE:3 zero-init dword 9A80..9A83 (LE:1 15719) |
| `gm-le3-09a98-video-runtime-state` | `0x09A98..0x09ABE` | 38 | `le1_fixup` | 0x09A98, 0x09A9C, 0x09A9D, 0x09AA2 (+2) | `zero` | LE:3 zero-init video/UI globals 9A98..9ABD (10 LE:1 fixups) |
| `gm-le3-09b22-video-viewport-state` | `0x09B22..0x09B32` | 16 | `le1_fixup` | 0x09B22, 0x09B2A, 0x09B2E | `zero` | LE:3 zero-init globals 9B22..9B31 (LE:1 16393..1647E) |
| `gm-le3-09b36-video-loop-state` | `0x09B36..0x09B3E` | 8 | `le1_fixup` | 0x09B36, 0x09B3A | `zero` | LE:3 zero-init globals 9B36..9B3D (LE:1 16485, 16491) |
| `gm-le3-09b41-video-word-fields` | `0x09B41..0x09B49` | 8 | `le1_fixup` | 0x09B43, 0x09B45, 0x09B47 | `zero` | LE:3 zero-init word fields 9B43..9B48 (LE:1 16225, 162AD, 16335) |
| `gm-le3-0acbc-case-swap-lut` | `0x0ACBC..0x0ADBC` | 256 | `le1_fixup` | 0x0ACBC | `a2aac8ee7c…` | 256-byte ASCII + CP866 toggle-case lookup table (LE:1 13CEA) |
| `gm-le3-0af69-hotseat-setup-state` | `0x0AF69..0x0B50E` | 1445 | `le1_fixup` | 0x0AFB7, 0x0AFB8, 0x0AFBC, 0x0AFC2 (+5) | `b53a85142f…` | Hotseat/network setup metadata, 27-byte UI widget tables, and timer label pointer table B4F6 (12 LE:1 fixups) |
| `gm-le3-0b528-setup-strings-and-ff-pad` | `0x0B528..0x0B75A` | 562 | `le1_fixup` | 0x0B667, 0x0B70B, 0x0B70F, 0x0B711 (+4) | `a9cf34334c…` | 319 B FF-fill buffer, player/timer pointer table B667, CP866 setup strings, and UI glyph LUT B756 (' _ +') |
| `gm-le3-0e26b-victory-pad-10` | `0x0E26B..0x0E36A` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 10 FF-fill padding (255 B) |
| `gm-le3-0e36b-victory-pad-11` | `0x0E36B..0x0E46A` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 11 FF-fill padding (255 B) |
| `gm-le3-0e46b-victory-pad-12` | `0x0E46B..0x0E56A` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 12 FF-fill padding (255 B) |
| `gm-le3-0e577-victory-pad-13` | `0x0E577..0x0E676` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 13 FF-fill padding (255 B) |
| `gm-le3-0e677-victory-pad-14` | `0x0E677..0x0E776` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 14 FF-fill padding (255 B) |
| `gm-le3-0e78e-victory-pad-15` | `0x0E78E..0x0E88D` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 15 FF-fill padding (255 B) |
| `gm-le3-0e88e-victory-pad-16` | `0x0E88E..0x0E98D` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 16 FF-fill padding (255 B) |
| `gm-le3-0e98e-victory-pad-17` | `0x0E98E..0x0EA8D` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 17 FF-fill padding (255 B) |
| `gm-le3-0ea8e-victory-pad-18` | `0x0EA8E..0x0EB8D` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 18 FF-fill padding (255 B) |
| `gm-le3-0eb8e-victory-pad-19` | `0x0EB8E..0x0EC8D` | 255 | `victory_pad` | — | `ff` | Victory initial text slot 19 FF-fill padding (255 B) |
| `gm-le3-0f0eb-ai-fort-ptrs` | `0x0F0EB..0x0F0F8` | 13 | `le1_fixup` | 0x0F0EB, 0x0F0EC, 0x0F0F0 | `2ab5b68c3a…` | AI fortification runtime fields (F0EB..F0EF) and pointer table F0F0 -> F0F8 (LE:1 22853..22B77) |

## Оставшиеся `unreviewed`-промежутки (4584 Б, без догадок)

| Диапазон | Б | Причина / наблюдение |
|---|---:|---|
| `0x002DC..0x0033F` | 99 | 99 B between cx-c77-fixed-2be and cx-c77-order-33f; no direct LE:1 fixup (likely inline widget/dialog payload). |
| `0x019BE..0x01A56` | 152 | 152 B between cx-c77-dip-19ab and cx-c77-dip-1a56; no direct LE:1 fixup (diplomacy table metadata/continuation). |
| `0x03E2D..0x03E83` | 86 | 86 B between gm-le3-3d45-ai-formations and gm-le3-3e83-region-snapshot-ptrs; no direct LE:1 fixup or internal LE:3 ptr. |
| `0x04782..0x04790` | 14 | 14 B zero-fill padding without direct LE:1 fixup. |
| `0x0B8E6..0x0C94F` | 4201 | 4201 B after gm-le3-b8ba-turn-banner-and-startup-spr: 101 B two campaign screen widget records (B8E6..B94A) + 4100 B zero buffer; no direct LE:1 fixup. |
| `0x0D03E..0x0D04E` | 16 | 16 B zero-fill padding without direct LE:1 fixup. |
| `0x0D052..0x0D062` | 16 | 16 B zero-fill padding without direct LE:1 fixup. |

## Что сделать Claude

1. **Пересобрать сводки покрытия после принятия `annotations.json` из G53:**
   - **Файлы:** [`docs/assembly-coverage.json`](assembly-coverage.json) и [`docs/annotation-audit.md`](annotation-audit.md).
   - **Точное изменение:** после принятия `data/reverse_engineering/annotations.json` пересобрать базу покрытия (`tools/assembly_database.py`) и прогнать `python3 tools/audit_annotations.py --write`, чтобы зафиксировать рост `LE:3` до **`57249 / 61833 Б (92.6 %)`**.
   - **Чем проверить:** `NORTHWIND_GAME="$GAME" python3 tools/le3_strings_remaining_audit.py --game "$GAME" --check`, `NORTHWIND_GAME="$GAME" python3 -m unittest tests/test_le3_strings_remaining.py tests/test_audit_annotations.py`.
2. **При желании добавить `0x0B756` (`" _ +"`, 4 Б) в индекс строк/символов:**
   - **Файл:** [`tools/game_strings.py`](../tools/game_strings.py) / [`data/strings.json`](../data/strings.json).
   - **Точное изменение:** задокументировать 4-байтную ASCII-таблицу знаков `LE:3 0x0B756..0x0B75A` (читается `mov al, [eax + 0xB756]` на `LE:1 1BEC9`) — без терминатора `00`/`FF`, поэтому в 518 строковых записей не попала.
   - **Чем проверить:** `python3 -m unittest tests/test_le3_strings_remaining.py`.
