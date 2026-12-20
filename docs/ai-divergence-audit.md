# G23 (C95). Влияние расхождения трёх байтов оракула ИИ

Источник: [ai-oracle.md](ai-oracle.md), инструмент [`tools/ai_divergence_audit.py`](../tools/ai_divergence_audit.py), фикстура [`tests/fixtures/ai-divergence-audit.json`](../tests/fixtures/ai-divergence-audit.json), тест [`tests/test_ai_divergence_audit.py`](../tests/test_ai_divergence_audit.py). Код ИИ (`scripts/OriginalAi*.cs`) не изменялся.

## Главный вывод

1. **Три конкретных расходящихся байта из [ai-oracle.md](ai-oracle.md) (`+353h`, `+354h`, `+359h` в первой записи списка `+34F`, режим `5`) полностью мертвы на всех игровых путях**: ни одна инструкция `LE:1` не читает их до безусловной перезаписи или удаления записи (`0xFF`). Единственное место, где они наблюдаемы в оригинале, — сырые дампы памяти и сырая сериализация блока ИИ `0x1A35` в сохранении (`FAB4` → `FC34`, пока приказ режима `5` не выполнился).
2. **Однако допущение в [`OriginalAiRules.cs`](../scripts/OriginalAiRules.cs) о безопасности обнуления всех «остаточных» байтов `+4..+7` неверно для соседних байтов `+6` (`+355h`, `DL`) и `+7` (`+356h`, `DH`)**: при переходе режима `5` по ветви 5A (`22ABA..22AF5` → `22A2B Convert` → режим `3`) перезаписываются только `+4` и `+5`, а `+6`/`+7` попадают в режим `3` (`22940`/`2294A` и `229C9`/`229CC` → `22F82`). Если `DL`/`DH ≠ 0` (например, совпавший потомок в дереве технологий имеет индекс `> 0` или заявка `+83B` пришла сразу в режиме `1`), это меняет координаты `x1/y1` строителя (`+2Dh/+2Fh`), а для линейных построек (`DAT[40h] & 80h`, например `ARMY__02` шаблоны `5, 7, 25`) — **меняет само решение ИИ строить или отказаться от постройки**.

## Происхождение трёх байтов в `ai-scenario-oracle.json` (ход 1)

Запись `+34F` после хода 1: `05610080ff0a000007020400000000000000000000` (`1EB05`: `EAX=0x00000005`, `EBX=0x00008061`, `ECX=0x00000AFF`, `EDX=0x00000000`, `EBP=0x00040207`).

| Смещение блока | Поле записи `+34F` | EXE | C# | Инструкция записи | Точный источник значения в EXE | Влияет на решения ИИ? |
|---|---|---|---|---|---|---|
| `0x353` | `+4` (`CL`) | `0xFF` | `0x00` | `1EB0D mov [edi+4], cl` | `0x23D63` (`dec cl; js 23D74`: `0 → 0xFF` в `Unlock`) | **Нет** (режим `5` не читает `+4`; перезаписывается на `22A33` и `22B10`) |
| `0x354` | `+5` (`CH`) | `0x0A` | `0x00` | `1EB10 mov [edi+5], ch` | `0x2323E` (`mov ecx, [0xed2d]`: байт 1 DS-адреса участника `0x0A6F`) | **Нет** (режим `5` не читает `+5`; перезаписывается на `22A36` и `22B13`) |
| `0x359` | `+0xA` (`EBP[23:16]`) | `0x04` | `0x00` | `1EB19 mov [edi+8], ebp` | `0x23D24` (`mov ebp, ebx` адрес дерева `0x00040000`; `23CF2 mov bp, [edi+9]` меняет только младшие 16 бит) | **Нет** (режимы `3, 4, 5, 8` читают только байты `+8` и `+9`) |
| `0x355` (соседний) | `+6` (`DL`) | `0x00` в C95, `≠0` при `child_index>0` или `mode=1` | `0x00` | `1EB13 mov [edi+6], dl` | `23D67 inc dl` (индекс дочернего ребра) или `23C91 mov edx, 0x808` | **Да!** Сохраняется в `22A2B`, читается в `22940` и `229C9→22F82` |
| `0x356` (соседний) | `+7` (`DH`) | `0x00` в C95, `≠0` при `mode=1` | `0x00` | `1EB16 mov [edi+7], dh` | Остаток `EDX` до `23CE3` (напр. `23C91`/`22E46`) | **Да!** Сохраняется в `22A2B`, читается в `2294A` и `229CC→22F82` |

## Полный аудит чтений полей `+4..+0xB` в диспетчере `+34F` (`LE:1 227C7..22E45`)

Список `+34F` используется только в `1EB33` (очистка), `1EB40` (поиск дубликата по `+0/+1`), `1EB5C`/`1EAED` (вставка), `227C7..22E45` (диспетчер приказов) и сыром сохранении/загрузке всего блока ИИ (`FAB4` на `FC34`, `FC63` на `FE93`).

| Режим | Диапазон LE:1 | Читает `+4/+5` | Читает `+6/+7` | Читает `+8/+9` | Читает `+A/+B` | Пишет `+4/+5` | Пишет `+6/+7` | Назначение |
|---|---|---|---|---|---|---|---|---|
| `1` | `2281B..228B6` | False | True | True | True | False | False | Reads +6 (class mask/val at 22838/2283E) and full dword +8..+B (strength budget sub at 228AD). |
| `2` | `228BB..228F6` | True | False | True | True | False | False | Reads +4 (template at 228CD/228E5), +5 (army at 228D0), and full dword +8..+B (dec at 228ED). |
| `3` | `228FB..229D4` | True | True | True | False | False | False | Reads +8/+9 (2291E/22921/229AD/229B0/229C0), +4/+5/+6/+7 in linear cost (2293D..2294A if DAT[40]&80h) and unconditionally in Build 22F82 (229C3..229CC). Never reads +A/+B. |
| `4` | `229D9..22A45` | True | True | True | False | True | False | Reads +4..+7 (rect via 229F8/229FB, only dl/dh used from 229FB) and +8/+9 (22A18/22A1B); Convert 22A2B overwrites +4/+5 and switches to mode 3. Never reads +A/+B. |
| `5` | `22A4A..22B2A` | False | False | True | False | True | path_5b_only | Reads ONLY +8/+9 (22AE2/22AE5). Path 5A (22A2B->mode 3) overwrites +4/+5 ONLY (preserving +6/+7 leftovers into mode 3!). Path 5B (22AFA->mode 4) overwrites +4..+7. Timeout (22A67) sets [edi]=0xFF. Never reads +4/+5/+A/+B. |
| `6` | `22B2F..22B4E` | False | False | False | False | False | False | Ignores +4..+B; inserts mode 7 with ebp=0, cl=[esi+61], ch=[esi+62] and frees slot. |
| `7` | `22B53..22BD6` | True | False | True | True | False | False | Reads full dword +8..+B (fortification index at 22B71) and +4/+5 (anchor at 22B9F/22BA4). |
| `8` | `22BDB..22C40` | False | False | True | False | True | False | Reads ONLY +8/+9 (22C2D/22C30); Convert 22A2B overwrites +4/+5 ONLY (preserving +6/+7) and enters mode 3. |
| `9` | `22C45..22C48` | False | False | False | False | False | False | Empty stub (jne 22C4A falls directly through to mode 10 check -> freed at 22E18). |
| `10` | `22C4A..22E16` | True | True | False | False | True | True | Reads +4..+7 (search rect), overwrites +4..+7 and +8/+9 (22DDC..22E10), switches to mode 3. Never reads +A/+B. |

## Почему три байта не успели даже перезаписаться в `ai-scenario-oracle.json`

В [`tools/make_ai_oracle.py`](../tools/make_ai_oracle.py) флаг `AI + 0x1A15` оставлен равным `0`, поэтому диспетчер `227C7` немедленно выходит на `227CE je 22E3F`, и запись режима `5` в `+34F` лежит нетронутой все 384 хода (и блокирует повторную вставку `1EB40` по паре `(5, 0x61)`).

## Дополнительные сценарии оракула Unicorn (реальный `1E7EA` с `AI+0x1A15 = 1`)

| Сценарий | Вход | EXE (`1E7EA`) | C# (нули в остатках) | Расхождение поведения? |
|---|---|---|---|---|
| 1. Три байта, ветвь 5A (`5 → 3`) | `tmpl=7`, замок `(10,10)`, строитель `tmpl=15`, `res=(400,400,800)`, `child_index=0` | `completed=True`, `cmd=0x59`, `coords=[544, 320, 0, 0]` | `completed=True`, `cmd=0x59`, `coords=[544, 320, 0, 0]` | **Нет** (SHA-256 блока ИИ без мёртвого `+359` совпадает) |
| 2. Три байта, ветвь 5B (`5 → 4 → 3`) | `tmpl=7`, без зданий рядом, `res=(400,400,800)`, `child_index=0` | `rec_t2=03610080030310100702…` (`+4..+7` перезаписаны `22B10..22B19`) | `rec_t2=03610080030310100702…` | **Нет** (SHA-256 блока ИИ без мёртвого `+359` совпадает) |
| 3. Соседний `+6` (`DL=5`), обычное здание | `tmpl=3` (нелинейное), `child_index=5`, `res=(500,500,1000)` | `cmd=0x59`, `coords=[480, 320, 160, 0]` (`x1=160`) | `cmd=0x59`, `coords=[480, 320, 0, 0]` (`x1=0`) | **Да** (`builder +2Dh` отличается на 160 px) |
| 4. **Смена решения ИИ**: `+6` (`DL=5`), линейное здание | `tmpl=7` (`DAT[40]=0xFE`), `child_index=5`, `res=(300,300,600)` | **Строит**: `completed=True`, `cmd=0x59`, `coords=[544, 320, 160, 0]` (`count=6`, цена `300/300/600`) | **Отказ**: `completed=False`, `cmd=0x01` (`count=8`, цена `400/400/800`) | **Да (решение ИИ перевернулось!)** |
| 5. **Смена решения ИИ**: прямой `mode=1` в `+83B` (`DL=8, DH=2`) | `tmpl=7`, `turn=0x7A`, `AI+53=1`, `res=(300,300,600)` | **Строит**: `completed=True`, `cmd=0x59`, `coords=[544, 320, 256, 64]` (`count=4`, цена `200/200/400`) | **Отказ**: `completed=False`, `cmd=0x01` (`count=8`, цена `400/400/800`) | **Да (решение ИИ перевернулось!)** |

Линейные постройки (`DAT[0x40] & 0x80`), подверженные сценариям 4–5 в оригинальных DAT:

- `ARMY__01.DAT`: шаблон `8` (`flags=0x6FC`, размер `1x1`, цена `[0, 30, 50, 0]`), шаблон `9` (`flags=0xFE`, размер `2x2`, цена `[0, 50, 100, 0]`)
- `ARMY__02.DAT`: шаблон `5` (`flags=0x6FC`, размер `1x1`, цена `[5, 30, 50, 0]`), шаблон `7` (`flags=0xFE`, размер `2x2`, цена `[50, 50, 100, 0]`), шаблон `25` (`flags=0x6FC`, размер `1x1`, цена `[0, 1, 1, 0]`)

## Предложение исправления для Claude

1. **По трём байтам `+353h`, `+354h`, `+359h` (`OriginalAiResearch.Add` в [`scripts/OriginalAiRules.cs`](../scripts/OriginalAiRules.cs) и [`tests/AiScenarioOracleChecks.cs`](../tests/AiScenarioOracleChecks.cs)):**
   - **Не эмулировать** DOS-остатки регистров (`CH = 0x0A` из DS-указателя `0x0A6F` и `EBP_hi = 0x0004` из линейного адреса дерева `0x00040000`) в игровом коде C# — они доказанно мертвы на всех игровых путях.
   - Оставить `OriginalAiResearch.Add` обнуляющим `+4/+5/+A/+B` и закрыть пункт «Расхождение для Claude» в [`docs/ai-oracle.md`](ai-oracle.md) со ссылкой на это доказательство (в [`tests/AiScenarioOracleChecks.cs`](../tests/AiScenarioOracleChecks.cs) допуск именно этих 3 мёртвых байтов обоснован и достаточен; аналогично [`tests/OriginalAiSquadStateChecks.cs`](../tests/OriginalAiSquadStateChecks.cs) уже очищает мёртвые байты `+5..+B`).
2. **По реальному поведенческому риску в `+6`/`+7` (`OriginalAiOrders.Convert` в [`scripts/OriginalAiSquads.cs`](../scripts/OriginalAiSquads.cs)):**
   - Для режима `world.Improved` в `OriginalAiOrders.Convert(r, x, y)` (строка 1832) задавать `r[6] = x; r[7] = y;` (при переходе из режимов `5` и `8`), чтобы линейная постройка, разблокированная через `23C11` или заказанная через `22890`/`22198`/`23657`, строилась в выбранной точке `(x, y)`, а не тянулась до угла карты `(0, 0)` (в C#) или случайного мусора `DL/DH` (баг оригинального EXE).
   - Уточнить комментарий над `OriginalAiResearch` в [`scripts/OriginalAiRules.cs`](../scripts/OriginalAiRules.cs) (строка 518): безопасно обнуляются `+4`, `+5`, `+0xA`, `+0xB`, тогда как `+6`/`+7` читаются в режиме `3` (`22940`/`2294A` и `229C9`/`229CC` → `22F82`) после перехода `5 → 3` через `22A2B`.

## Воспроизведение

```bash
NORTHWIND_GAME=/path/to/Program_Executable_Files python3 tools/ai_divergence_audit.py --game "$NORTHWIND_GAME" --check
NORTHWIND_GAME=/path/to/Program_Executable_Files python3 -m unittest tests/test_ai_divergence_audit.py
```
