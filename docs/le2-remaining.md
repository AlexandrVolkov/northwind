# G56. `LE:2`: разбор остатка вне 74,1 %

Генератор: [le2_remaining_audit.py](../tools/le2_remaining_audit.py), фикстура: [le2-remaining.json](../tests/fixtures/le2-remaining.json), тест: [test_le2_remaining.py](../tests/test_le2_remaining.py).

## Итог

- Размер `LE:2`: **15872 Б** (из них из файла EXE: **12288 Б**, виртуальный нулевой хвост: **3584 Б**).
- Найдена и добавлена последняя адресуемая поправкой `LE:1` ячейка ниже `0x2E00`: **`gm-le2-2ac0-crt-stack-seg`** (`0x2AC0..0x2AC2`, **+2 Б**, `mov [2AC0], ss` в `LE:1 0144`, `cmp ax, [2AC0]` в `0173`).
- Покрытие `LE:2` теперь: **11768 / 15872 Б (74.14 %)**; все адреса с поправками `LE:1` ниже `0x2E00` покрыты: **да**.
- Оставшиеся **4104 Б** разметить статическими `verified`-данными **нельзя**:
  - `dynamic_argv_stack_file_backed`: **512 Б** (`0x2E00..0x3000`).
  - `dynamic_stack_zero_tail`: **3580 Б** (`0x3000..0x3DFC`).
  - `unreferenced_padding_or_header`: **12 Б** (5 мелких промежутков с 0 поправок `LE:1`).

## Разбивка остатка (`4 104 Б`)

| Диапазон | Б | Класс | Все нули | Можно разметить? | Причина |
|---|---:|---|---|---|---|
| `0x0000..0x0004` | 4 | `unreferenced_padding_or_header` | нет | нет | Watcom null/header guard before printf formats (0x0004); 0 LE:1 fixups. |
| `0x00F6..0x00F8` | 2 | `unreferenced_padding_or_header` | да | нет | 2 zero alignment bytes between error strings (0x00F6) and Watcom errors (0x00F8); 0 LE:1 fixups. |
| `0x0317..0x0318` | 1 | `unreferenced_padding_or_header` | да | нет | 1 zero padding byte between asset filenames (0x0317) and error pointer table (0x0318); 0 LE:1 fixups. |
| `0x1973..0x1974` | 1 | `unreferenced_padding_or_header` | нет | нет | 1 byte (0x01) between local player slot (0x1972) and leader pointer (0x1974); 0 LE:1 fixups. |
| `0x1C8A..0x1C8E` | 4 | `unreferenced_padding_or_header` | да | нет | 4 zero bytes between selection group (0x1C89) and wind state (0x1C8E); 0 LE:1 fixups. |
| `0x2E00..0x3000` | 512 | `dynamic_argv_stack_file_backed` | да | нет | File-backed zero buffer holding runtime argv/_LpCmdLine/_LpPgmName (grows upward from 0x2E00 to [2AF0]). Exact split depends on launch command line. |
| `0x3000..0x3DFC` | 3580 | `dynamic_stack_zero_tail` | да | нет | LE virtual zero-fill tail (no bytes in EXE) used as stack growing downward from 0x3E00 (top 4 B already in cx-c78-3dfc). |

## Что сделать Claude

- **Файл:** `docs/assembly-coverage.json` / `docs/annotation-audit.md`.
- **Точное изменение:** ничего дополнительного делать не требуется — `assembly_database.py sync && report` и `audit_annotations.py --write` выполнены в G56 (`LE:2`: **`11 768 / 15 872 Б` = 74,14 %**, 100 % адресуемых поправками байт ниже `0x2E00`). Дальнейший рост покрытия `LE:2` невозможен без выдумывания границ стека/командной строки или неадресуемого выравнивания.
- **Чем проверить:** `NORTHWIND_GAME="$GAME" python3 tools/le2_remaining_audit.py --game "$GAME" --check` и `NORTHWIND_GAME="$GAME" python3 -m unittest tests/test_le2_remaining.py tests/test_le2_references.py`.
