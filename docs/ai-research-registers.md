# G34. Регистры `ECX`, `EDX`, `EBP` на выходе процедур ИИ для вставки `1EB05` (`23C11..23DC1`)

Инструмент: [`tools/ai_research_registers_audit.py`](../tools/ai_research_registers_audit.py), фикстура: [`tests/fixtures/ai-research-registers.json`](../tests/fixtures/ai-research-registers.json) (**520** случаев без заглушек), тест: [`tests/test_ai_research_registers.py`](../tests/test_ai_research_registers.py).

## 1. Выходные регистры вспомогательных процедур (проверено в Unicorn)

| Процедура | Назначение | `ECX_out` | `EDX_out` | `EBP_out` | Сверок в Unicorn |
|---|---|---|---|---|---:|
| `9E41` | ГПСЧ (`[19EB]`) | `ECX_in` (не трогает) | `EDX_in` (не трогает) | `EBP_in` (не трогает) | 20 |
| `1ECA0` | `FirstObject` (`push ecx/edx`) | `ECX_in` (`pop ecx`) | `EDX_in` (`pop edx`) | `[0x6AA] + part[+0x09]` (конец цепочки объектов владельца) | 30 |
| `223B4` | `Buildable(AL=check, AH=army, ECX=mask, EDX=val)` | Если последний шаблон `t = n-1` не звал `A673`: `DAT[n-1][0x40] & mask` (для `ARMY__02.DAT` и маски `0xF08` всегда **`0x0800`**); если звал `A673`: `CL = [last_node+0x0F]`, `ECX[31:8]=0` | Если `A673` не вызывалась (`AL=0` или нет совпадений): `DL = DL_in, DH = army, EDX[31:16] = EDX_in[31:16]`; если вызывалась (последний совпавший шаблон `t_m`): `DL = t_m, DH = army, EDX[31:16] = EAX_in[31:16]` | `EBP_in` (не трогает) | 40 |
| `22E46` | `PickRandomBuildable(AL=owner, ECX=mask, EDX=val)` | `ECX_out` от `223B4` (`68A0` и `9E41` сохраняют `ECX`) | При `count == 0` (`ZF=1`): `(army << 8) \| ((0xF5 * owner) & 0xFF)` (из `22E5F pop edx`); при `count > 0` (`ZF=0`): `dat_base[army] + 0xAB * chosen_tmpl` (линейный указатель из `68A0`) | `EBP_in` (не трогает) | 30 |

## 2. Единственный вызывающий `23C11` и входные регистры (`1E7EA → 1E869`)

В `NORWIND.EXE` у `23C11` ровно один вызов: `1E869: call 0x23c11` в конце цикла `1E7EA`, сразу после `1E85F: call 0x2323A` и `1E864: call 0x23667`:
- Если `AI[0x1A27] & 1 == 0` (или список `+0x697` пуст), `23667` не трогает `ECX`/`EDX`/`EBP`, и на вход `23C11` приходят регистры от `2323A`: `ECX = [0xED2D]` (адрес записи участника `0x097A + 0xF5 * owner`), `EDX` = адрес последнего союзника (`0x097A + 0xF5 * ally`, или остаток `226F1`, если союзников нет), `EBP` = остаток от предыдущих шагов `1E7EA`.

| Режим `1E7EA` | `AI+1A27` | Союзник `+B9` | `ECX_in` | `EDX_in` | `EBP_in` | `[0xED2D]` |
|---|---:|---:|---|---|---|---|
| `diplomacy_off_with_ally` | 0 | 4 | `0x00000A6F` | `0x0000097A` | `0x00000000` | `0x00000A6F` |
| `diplomacy_off_no_ally` | 0 | 0 | `0x00000A6F` | `0x00000000` | `0x00000000` | `0x00000A6F` |
| `diplomacy_on_empty_697` | 1 | 4 | `0x00000A6F` | `0x0000097A` | `0x00000000` | `0x00000A6F` |

## 3. Точные формулы `CX` (`+4/+5`), `DX` (`+6/+7`), `EBP` (`+8..+B`) для всех 3 вызовов `1EB5C`

Запись `1EB05` кладёт: `+4 = CL`, `+5 = CH`, `+6 = DL`, `+7 = DH`, `+8..+B = EBP`.

1. **Вызов 1 — `23C7B` (`+0x34F`, `mode=5, +1=0x6A, +3=0x50`, постройка открытой лаборатории):**
   - `CX (+4/+5)` = `(DAT[n-1][0x40] & 0xF08)` (или `CL = A673.last_child_count, CH = 0`, если последний шаблон армии сам является лабораторией; на подлинном `ARMY__02.DAT` всегда `CL=0x00, CH=0x08`).
   - `DX (+6/+7)` = младшие 16 бит `(dat_base[army] + 0xAB * chosen_tmpl)` — **зависит от линейного адреса буфера `.DAT`** (влияет на режим 3 после `5 → 3`!).
   - `EBP (+8..+B)` = `(army << 8) | chosen_tmpl` (`+A = 0, +B = 0`).
2. **Вызов 2 — `23CBF` (`+0x83B`, `mode=2, +1=0x6A, +3=0x80`, заявка на закрытую лабораторию):**
   - `CX (+4/+5)` = `DAT[n-1][0x40] & 0xF08` (на `ARMY__02.DAT` всегда `CL=0x00, CH=0x08`).
   - `DX (+6/+7)` = `(army << 8) | 0x08` (`DL = 0x08`, `DH = army` — **чистая константа от номера армии**!).
   - `EBP (+8..+B)` = `(army << 16) | (known[0] << 8) | 0x80` (`+B = 0`).
3. **Вызов 3 — `23D03` (`+0x34F`, `mode=5, +1=0x61, +3=0x80`, обработка `+0x83B[k]`, `k = 0..19`):**
   - **Ветвь 3A (`Unlock` в текущей итерации `k` успешен, `23D12 → 23D88 → 23CE3`):**
     - `CL (+4)` = **`0xFF`** (`dec cl; js 23D74`); `CH (+5)` = **прежний `CH`** (не меняется внутри `23D12`).
     - `DL (+6)` = **`child_index`** (0-based индекс совпавшего ребра в узле-родителе), `DH (+7)` = **`0x00`** (`xor edx, edx` на `23D58`). **Полностью детерминированы данными дерева, без DOS-адресов!**
     - `EBP (+8..+B)` = `(tree_base & 0xFFFF0000) | (req[+10] << 8) | req[+9]` (старшие 16 бит из адреса дерева `23D24`, младшие 16 бит перезаписаны `23CF2 mov bp, [edi+9]`).
   - **Ветвь 3B (прямой `mode == 1` на слоте `k`, без `Unlock` на текущем `k`):**
     - `EBP[15:0]` = `(req[+10] << 8) | req[+9]`; **все остальные байты (`CL, CH, DL, DH, EBP[31:16]`) наследуются от последнего события**:
       1. Если на предыдущем слоте `j < k` выполнялся `mode == 2` (даже если `Unlock` **провалился**!): `EBP[31:16] = tree_base[31:16]`, `DH = 0`, `DL` = число детей последнего просмотренного узла (при `not found` / `unmet == 0`) или индекс ребра, на котором завершился цикл `23D5C..23D6C`; `CL` = остаток `pick` (если дошло до `23D4B`).
       2. Иначе, если на этом ходе работала ветвь лаборатории (`((turn+0x85)&0xFF)==0 && ai[0x53]!=0`): берутся выходные `(CX, DX, EBP)` соответствующей подветви L1 (`1ECA0`: `0x0F08 / 0x0808 / chain_end`), L2 (`23C7B`), L3 (`223B4(0)` пуст: `last_fl&0xF08 / (army<<8)|8 / chain_end`) или L4 (`23CBF`).
       3. Иначе: входные `(CX_in, DX_in, EBP_in)` процедуры `23C11`.

## 4. Сводка сверки на 520 случаях Unicorn (`23C11` целиком без заглушек)

- Всего прогнано случаев: **520**, точных побайтовых совпадений модели `+4..+B` с Unicorn: **520 / 520 (100 %)**.
- Покрытие вызовов `1EB5C`: `23C7B` = **104**, `23CBF` = **104**, `23D03` = **520**.
- SHA-256 матрицы 520 случаев: `9bf264d9a7c04366…`.

## Что сделать Claude

1. **Файл и методы — [`scripts/OriginalAiRules.cs`](../scripts/OriginalAiRules.cs), класс `OriginalAiResearch` (`Add`, `Step`, `Unlock`):**
   - Расширить `OriginalAiResearch.Add` параметрами `(byte cl, byte ch, byte dl, byte dh, ushort ebpHi = 0)` (записывает `record[4]=cl; record[5]=ch; record[6]=dl; record[7]=dh; W32(record, 8, (parameter & 0xFFFF) | ((uint)ebpHi << 16))` для `mode 5`, либо полный `parameter` для `mode 2`).
   - В `OriginalAiResearch.Step` протянуть локальное состояние регистров `(uint ecx, uint edx, uint ebp)` по формулам раздела 3 (с опциональными входными параметрами `uint ecxIn = 0, uint edxIn = 0, uint ebpIn = 0, uint datBase = 0, uint treeBase = 0, uint chainEnd = 0` со значениями по умолчанию `0` для обычного C# и точными значениями для оракула):
     - ветвь лаборатории (`23C25..23CBF`): обновлять `ecx`/`edx`/`ebp` для L1/L2/L3/L4 (включая `dl = 0x08, dh = army` на L3/L4, что закрывает сценарии `direct_mode1` из G26!);
     - `Unlock` (`23D12..23D88`): обновлять `ref uint ecx, ref uint edx, ref uint ebp` даже при возврате `false` (при успехе `cl = 0xFF, dl = (byte)c, dh = 0`, что закрывает сценарии `child_index > 0` из G26!).
2. **C#-тест-повтор:**
   - Добавить прогон всех 520 случаев из `tests/fixtures/ai-research-registers.json` в [`tests/AiScenarioOracleChecks.cs`](../tests/AiScenarioOracleChecks.cs) (передавая `datBase = 0x52000`, `treeBase = 0x40000`, `ecxIn/edxIn/ebpIn` из каждого случая) и сверять все 8 байт `+4..+B` (`out_34f[i].bytes_4_to_b`) побайтно — все 520 случаев должны дать 0 расхождений.
   - Одновременно проверить 4 сценария G26 (`tests/fixtures/ai-plus67-oracle.json`) — расхождения в решениях и `+2Dh/+2Fh` исчезнут.
3. **Чем проверить:**
   - Python-оракул и поломка: `NORTHWIND_GAME="$NORTHWIND_GAME" python3 tools/ai_research_registers_audit.py --game "$NORTHWIND_GAME" --check && NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_ai_research_registers.py`.
   - C#-прогон после правки: `godot --headless --path . tests/TestRunner.tscn -- ai-scenario-oracle`.
