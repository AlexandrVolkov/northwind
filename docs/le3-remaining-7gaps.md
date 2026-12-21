# G55. `LE:3`: разбор 7 оставшихся промежутков после G53

Генератор: [le3_remaining_7gaps_audit.py](../tools/le3_remaining_7gaps_audit.py), фикстура: [le3-remaining-7gaps.json](../tests/fixtures/le3-remaining-7gaps.json), тест: [test_le3_remaining_7gaps.py](../tests/test_le3_remaining_7gaps.py).

## Итог

- Всего в 7 промежутках после G53: **4584 Б**.
- Доказано и размечено пометками `gm-le3-…` (`classification: data`, `status: verified`): **253 Б** (2 участка).
- Честно оставлено «не доказано» без догадок: **4331 Б** (6 участков: 185 Б неадресуемых структур + 4 146 Б нулевого заполнения).

## Доказанные и размеченные участки (+253 Б)

| Пометка | Диапазон | Б | `SHA-256` | В `annotations.json` |
|---|---|---:|---|---|
| `gm-le3-019be-dip-types-145-152` | `0x019BE..0x01A56` | 152 | `0f68e98b7c32…` | да |
| `gm-le3-0b8e6-campaign-screen-widgets` | `0x0B8E6..0x0B94B` | 101 | `c608e0600494…` | да |

### 1. `gm-le3-019be-dip-types-145-152` (8 × 19 Б = 152 Б)

Продолжение `cx-c77-dip-19ab` (тип 144, тоже 19 Б). Каждый из 8 указателей текста проверен по `data/strings.json`, каждый колбэк — `LE:1 E65A` или `F5AF`.

| # | Смещение | Текст `LE:3` | Колбэк `LE:1` | Флаги |
|---:|---|---|---|---|
| 0 | `0x019BE` | `0x396D` | `0x0E65A` | `0x00000400` |
| 1 | `0x019D1` | `0x2EC5` | `0x0E65A` | `0x00000800` |
| 2 | `0x019E4` | `0x399B` | `0x0E65A` | `0x00000200` |
| 3 | `0x019F7` | `0x39C0` | `0x0F5AF` | `0xFFFFFFFF` |
| 4 | `0x01A0A` | `0x3A6F` | `0x0E65A` | `0x00000400` |
| 5 | `0x01A1D` | `0x3A86` | `0x0E65A` | `0x00000800` |
| 6 | `0x01A30` | `0x3ABC` | `0x0E65A` | `0x00000800` |
| 7 | `0x01A43` | `0x3AF1` | `0x0E65A` | `0x00000800` |

### 2. `gm-le3-0b8e6-campaign-screen-widgets` (2 × 49 Б + `FFFFFF` = 101 Б)

Вход через `LE:1 1A0CC: mov edi, 0xB8E5; call 0x18EC5`, сразу за байтом-счётчиком `0xB8E5` и перед терминатором `FFFFFF` (`0xB948..0xB94B`).

| # | Смещение | `cb1` (`LE:1`) | `cb2` (`LE:1`) |
|---:|---|---|---|
| 0 | `0x0B8E6` | `0x18F16` | `0x1A242` |
| 1 | `0x0B917` | `0x18F16` | `0x1A236` |

## Не доказано (оставлено `unreviewed`, 4 331 Б)

| Диапазон | Б | Класс | Причина |
|---|---:|---|---|
| `0x002DC..0x0033F` | 99 | `structured_unreferenced` | No direct LE:1 fixup; resembles tail of widget 0x2BE (39 B) plus two 30-byte records referencing LE:1 645B. |
| `0x03E2D..0x03E83` | 86 | `structured_unreferenced` | Immediately follows gm-le3-3d45-ai-formations (whose pointer table lists only 3D55/3DAB/3DEC); no LE:1 fixup or internal LE:3 ptr. |
| `0x04782..0x04790` | 14 | `zero_pad` | 14 zero bytes before 4790 heading-step table; no LE:1 fixup. |
| `0x0B94B..0x0C94F` | 4100 | `zero_buffer` | 4100 zero bytes after campaign screen widget terminator FFFFFF and before C94F stat labels; no direct LE:1 fixup. |
| `0x0D03E..0x0D04E` | 16 | `zero_pad` | 16 zero bytes between intro line 43 and intro end pointer; no LE:1 fixup. |
| `0x0D052..0x0D062` | 16 | `zero_pad` | 16 zero bytes between intro end pointer and intro text 0; no LE:1 fixup. |

## Что сделать Claude

- **Файл:** `docs/assembly-coverage.json` / `docs/annotation-audit.md`.
- **Точное изменение:** пересобирать ничего дополнительно не требуется — `assembly_database.py sync && report` будет выполнен сразу в G55 (`LE:3`: **`57 502 / 61 833 Б` = 93,0 %**).
- **Чем проверить:** `NORTHWIND_GAME="$GAME" python3 tools/le3_remaining_7gaps_audit.py --game "$GAME" --check` и `NORTHWIND_GAME="$GAME" python3 -m unittest tests/test_le3_remaining_7gaps.py`.
