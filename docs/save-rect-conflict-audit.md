# G31. Конфликт `w×w` (`FAB4`/`FC63`) и `w×h` (`1045D`/`10A32`) в формате сохранения

Инструмент: [`tools/save_rect_conflict_oracle.py`](../tools/save_rect_conflict_oracle.py), фикстура: [`tests/fixtures/save-rect-conflict-oracle.json`](../tests/fixtures/save-rect-conflict-oracle.json), тест: [`tests/test_save_rect_conflict_oracle.py`](../tests/test_save_rect_conflict_oracle.py).

## 1. Главный вывод (ошибка оригинала или разные записи?)

1. **Это ОДНА И ТА ЖЕ запись `0x11` и настоящая опечатка в `NORWIND.EXE` (`FAB4` и `FC63`)**:
   - `FAB4` (`0xFBB2..0xFBB7`: `mov eax, [0x18DE]; mul byte ptr [0x18DE]`) и `FC63` (`0xFE08..0xFE0D`: `mov eax, [0x18DE]; mul byte ptr [0x18DE]`) дважды обращаются к ширине `[0x18DE]` вместо высоты `[0x18E2]`, записывая и читая `17 × W × W` байт плоскостей карты (туман `1·W²`, тайлы `4·W²`, три плоскости занятости `12·W²`).
   - `1045D` (`0x10491..0x10495`: `movzx eax, [edi+0x22]; mul byte ptr [edi+0x23]`) и `10A32` (`0x10A51..0x10A55`: `movzx eax, [esi+0x22]; mul byte ptr [esi+0x23]`) работают с **той же самой записью `0x11`**, но считают смещение пула объектов и блоков ИИ правильно — как `17 × W × H`.
2. **Неквадратных карт в оригинальной игре НЕТ (`0` из 12):**
   - Все **12** оригинальных `MAP_*.MAP` (`MAP_1.MAP..MAP_10.MAP`, `MAP_21.MAP`, `MAP_22.MAP`, по 65 561 Б) и все **12** импортированных `assets/imported/**/map.json` — строго квадратные **`128 × 128`** (`W = H = 128`, `W×W = W×H = 16 384`). Поэтому в поставляемой игре (и во всех 3 эпизодах `GAME.EPI`, `DEMO.EPI`, `DEMO2.EPI`) конфликт никогда не проявляется.
3. **На неквадратной карте (`W ≠ H`) оригинал реально портит память или обрезает карту (доказано в Unicorn):**
   - При **`W > H`** (`32 × 16`): `FAB4` перечитывает `+8704` Б за концом буферов плоскостей, `FC63` **затирает `+8704` Б чужой памяти за буферами** (переполнение кучи!), а `1045D`/`10A32` промахиваются на `-8704` Б (попадают внутрь плоскости занятости вместо пула объектов).
   - При **`W < H`** (`16 × 32`): `FAB4` **обрезает нижнюю половину карты** (`y = 16..31`: `4352` Б тумана, тайлов и занятости навсегда теряются при `FC63`), а `1045D`/`10A32` промахиваются на `+4352` Б (перелетают начало пула объектов).

## 2. Оракул Unicorn (`FAB4` + `FC63` + расчёт смещений `1045D`/`10A32`)

| Карта (`W×H`) | `FAB4` плоскостей (`17·W²`) | Ожидалось (`17·W·H`) | Затёрто за буфером (`FC63`) | Потеряно байт карты (`FC63`) | Ошибка смещения `1045D`/`10A32` | Пул / ИИ восстановлены (`FC63`) |
|---|---:|---:|---:|---:|---:|---|
| `16×16` | 4352 Б | 4352 Б | **0 Б** | **0 Б** | **`+0` Б** | `True` / `True` |
| `32×16` | 17408 Б | 8704 Б | **8704 Б** | **0 Б** | **`-8704` Б** | `True` / `True` |
| `16×32` | 4352 Б | 8704 Б | **0 Б** | **4352 Б** | **`+4352` Б** | `True` / `True` |

## Что сделать Claude (и вывод для Codex)

1. **Сохранить побайтовую верность `FAB4`/`FC63` (`W × W`) по правилу `AGENTS.md`:**
   - В [`scripts/OriginalStateWriter.cs`](../scripts/OriginalStateWriter.cs), [`scripts/OriginalSaveLoad.cs`](../scripts/OriginalSaveLoad.cs) и [`scripts/OriginalBlockSave.cs`](../scripts/OriginalBlockSave.cs) **НЕ менять** `W × W` на `W × H` в штатном режиме: на всех 12 картах оригинала (`128 × 128`) формулы тождественны, а побайтовое соответствие оригинальным процедурам `.sav` сохраняется.
2. **Зафиксировать инвариант `width == height` на границе записи/чтения `.sav` (в [`scripts/OriginalSaveLoad.cs`](../scripts/OriginalSaveLoad.cs) и [`scripts/OriginalStateWriter.cs`](../scripts/OriginalStateWriter.cs)):**
   - При вызове `OriginalStateWriter`/`OriginalSaveLoad` (если добавится пользовательский редактор с неквадратными картами) либо явно проверять `width == height` с понятным `InvalidOperationException` (чтобы не допустить порчи памяти/усечения карты), либо документировать в [`docs/save-format.md`](save-format.md), что `FAB4`/`FC63` содержат опечатку `W×W`, из-за которой оригинальный `.sav` совместим только с квадратными картами (все 12 карт игры квадратные `128×128`).
3. **Чем проверить:**
   - Python-оракул и поломка: `NORTHWIND_GAME="$NORTHWIND_GAME" python3 tools/save_rect_conflict_oracle.py --game "$NORTHWIND_GAME" --check && NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_save_rect_conflict_oracle.py`.
   - C#-проверка сохранений: `godot --headless --path . tests/TestRunner.tscn -- scenario-save-read` и `scenario-campaign-roundtrip`.
