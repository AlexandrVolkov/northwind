# Кто видит старую запись после `D1BA` (G113)

Инструмент: [`tools/dead_record_walks_audit.py`](../tools/dead_record_walks_audit.py) → [`tests/fixtures/dead-record-walks.json`](../tests/fixtures/dead-record-walks.json).

- Всего найдено обходов цепочки (`add r, [r + 0x10]`) в `NORWIND.LE1.asm`: **68**.
- Без проверки `+0x19` рядом со шагом цикла: **46**.

## 1. Контрольные пробы Unicorn (цепочка со старой записью `+19=0` vs без неё)

| Функция | Адрес | Без мёртвой (`EAX`) | С мёртвой (`EAX`) | Различается? |
| --- | --- | ---: | ---: | --- |
| `B9EB_count_chain` | `B9EB` | `0` | `1` | **да** |
| `BA2E_exists_chain` | `BA2E` | `0` | `255` | **да** |
| `B5D8_free_id_1b` | `B5D8` | `1` | `3` | **да** |
| `BA60_nearest_living_ctrl` | `BA60` | `0` | `0` | нет |

## 2. Все обходы цепочки участника в `LE:1`

| Адрес | Проверка `+19` | Инструкция | Функция / заголовок |
| --- | --- | --- | --- |
| `26AA` | **нет** | `add esi, dword ptr [esi + 0x10]` | 2646: Procedure 2646..26F4 translated from the original instructions [ported] (l |
| `4394` | `+19` | `add esi, dword ptr [esi + 0x10]` | 434D: Object update tail: previous condition, stale target, periodic mark reset  |
| `5A60` | `+19 <= 0` | `add edi, dword ptr [edi + 0x10]` | 59DE: Group widget list: kinds of the chain, records per kind (59DE) [ported] (l |
| `5F80` | `+19 <= 0` | `add edi, dword ptr [edi + 0x10]` | 5F0A: Group health widget tick: mean health and colour (5F0A) [ported] (le1-widg |
| `602C` | `+19 <= 0` | `add edi, dword ptr [edi + 0x10]` | 5FC5: Group widget tick: mean of byte +16 (5FC5) [ported] (le1-widget-mean-5fc5) |
| `6123` | **нет** | `add edi, dword ptr [edi + 0x10]` | 608E: Widget tick: E03C hand-over, scroll position, clear slot in chain (608E) [ |
| `9925` | **нет** | `add edi, dword ptr [esi + 0x10]` | 98DB: Remove pool record and update counters [ported] (cx-c84-98db) |
| `A7EC` | **нет** | `add esi, dword ptr [esi + 0x10]` | A758: FS:45 object allocator: first-fit search in the chain of the owner, carvin |
| `B26C` | `+19` и `DAT[46]` | `add esi, dword ptr [esi + 0x10]` | B1EC: Range rules of building: a centre building within DAT[4E] cells, a castle- |
| `B308` | `+19` и `DAT[46]` | `add esi, dword ptr [esi + 0x10]` |  |
| `B38C` | `+19` и `DAT[46]` | `add edi, dword ptr [edi + 0x10]` | B319: Hand over distant objects of the chain to another owner (B319) [ported] (l |
| `B60C` | **нет** | `add esi, dword ptr [esi + 0x10]` | B5D8: The smallest free number in +1B of the chain (B5D8) [ported] (le1-unit-act |
| `B721` | **нет** | `add esi, dword ptr [esi + 0x10]` | B6F1: Clear the slots of the table that do not match the template of the chain o |
| `B7B1` | **нет** | `add esi, dword ptr [esi + 0x10]` | B765: Group orders to squad members and squad bounds [ported] (group-orders) |
| `B849` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `B89A` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `B8E6` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `B93A` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `B96F` | **нет** | `add esi, dword ptr [esi + 0x10]` | B942: Squad members drop their commands [ported] (squad-clear-commands) |
| `B9D0` | **нет** | `add esi, dword ptr [esi + 0x10]` | B942: Squad members drop their commands [ported] (squad-clear-commands) |
| `BA26` | **нет** | `add esi, dword ptr [esi + 0x10]` | B9EB: Count the objects of the chain with a given +1B (B9EB) [ported] (le1-unit- |
| `BA51` | **нет** | `add esi, dword ptr [esi + 0x10]` | BA2E: Is there an object of the chain with a given +1B (BA2E) [ported] (le1-unit |
| `BAD7` | `+19 <= 0` | `add esi, dword ptr [esi + 0x10]` | BA60: Nearest living squad member to a point [ported] (ai-nearest-member) |
| `C4C3` | `+19` и `DAT[46]` | `add edx, dword ptr [edx + 0x10]` | C439: Nearest object of the chain by template flags (C439) [ported] (le1-unit-ac |
| `C602` | **нет** | `add esi, dword ptr [esi + 0x10]` | C5D8: Procedure C5D8..C67F translated from the original instructions [ported] (l |
| `C678` | **нет** | `add esi, dword ptr [esi + 0x10]` | C5D8: Procedure C5D8..C67F translated from the original instructions [ported] (l |
| `D25A` | **нет** | `add esi, dword ptr [esi + 0x10]` | D1BA: Hand an object over to another owner (D1BA) [ported] (le1-object-transfer- |
| `D51B` | `+19` и `DAT[46]` | `add edi, dword ptr [edi + 0x10]` | D453: Owner population demand, support and limit recount [ported] (owner-populat |
| `F23C` | `+19` и `DAT[46]` | `add esi, dword ptr [esi + 0x10]` |  |
| `10256` | **нет** | `add esi, dword ptr [esi + 0x10]` | 101B4: Nearest free member of a class to a formation point [ported] (formation-n |
| `10BAA` | **нет** | `add esi, dword ptr [esi + 0x10]` | 10B75: Select the hero of the player and centre the view on it (10B75) [ported]  |
| `1107C` | `+19` и `DAT[46]` | `add edi, dword ptr [edi + 0x10]` | 10FDE: Campaign: casualties of an army away from its mission (units drop to the  |
| `11872` | **нет** | `add esi, dword ptr [esi + 0x10]` | 117C5: Tribute transfer between participants (117C5) [ported] (le1-tribute-trans |
| `11B41` | **нет** | `add edi, dword ptr [edi + 0x10]` |  |
| `11C12` | **нет** | `add edi, dword ptr [edi + 0x10]` | 11BE0: Find the n-th object of a participant by army and template (11BE0) [porte |
| `11FAD` | **нет** | `add esi, dword ptr [esi + 0x10]` | 11F64: Curses of Rufin (units flee), Onis (experience 0) and Irvil (-100 gold):  |
| `12007` | **нет** | `add esi, dword ptr [esi + 0x10]` | 11F64: Curses of Rufin (units flee), Onis (experience 0) and Irvil (-100 gold):  |
| `1D2E5` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `1EA34` | **нет** | `add edi, dword ptr [edi + 0x10]` |  |
| `1ECEA` | `+19` и `DAT[46]` | `add edi, dword ptr [edi + 0x10]` | 1ECA0: First living object of a DAT class [ported] (ai-first-object-1eca0) |
| `1EF0B` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `201E9` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `20225` | **нет** | `add esi, dword ptr [esi + 0x10]` |  |
| `20350` | **нет** | `add esi, dword ptr [esi + 0x10]` | 202FB: Squad members leave up to a strength [ported] (ai-release-members) |
| `203F8` | **нет** | `add esi, dword ptr [esi + 0x10]` | 2035A: Nearest free object of a class [ported] (ai-nearest-free) |
| `206A9` | **нет** | `add esi, dword ptr [esi + 0x10]` | 205FB: AI squad census from its members [ported] (ai-squad-census) |
| `20724` | **нет** | `add esi, dword ptr [esi + 0x10]` | 206D5: Random idle member of a squad [ported] (ai-idle-member) |
| `20766` | **нет** | `add esi, dword ptr [esi + 0x10]` | 20730: Squad member with an activity code [ported] (ai-member-activity) |
| `207A4` | **нет** | `add esi, dword ptr [esi + 0x10]` | 20771: Procedures translated from the original instructions (xlate_x86.py) [port |
| `20873` | **нет** | `add esi, dword ptr [esi + 0x10]` | 207CB: Squad stands; members outside the area return [ported] (ai-squad-hold-are |
| `2094E` | `+19` и `DAT[46]` | `add edx, dword ptr [edx + 0x10]` | 208AA: Procedures translated from the original instructions chunk by chunk (xlat |
| `20B13` | **нет** | `add edi, dword ptr [edi + 0x10]` |  |
| `20CBA` | **нет** | `add edi, dword ptr [edi + 0x10]` |  |
| `20D4B` | **нет** | `add edi, dword ptr [edi + 0x10]` |  |
| `20DC2` | **нет** | `add edi, dword ptr [edi + 0x10]` |  |
| `21545` | `+19` и `DAT[46]` | `add edi, dword ptr [edi + 0x10]` | 214C3: AI raid targets: random building, nearest mine [ported] (ai-target-choice |
| `215E1` | `+19` и `DAT[46]` | `add edi, dword ptr [edi + 0x10]` |  |
| `2189A` | **нет** | `add edi, dword ptr [edi + 0x10]` | 2182F: Procedures translated from the original instructions chunk by chunk (xlat |
| `21AFB` | **нет** | `add esi, dword ptr [esi + 0x10]` | 21A7D: Procedures translated from the original instructions chunk by chunk (xlat |
| `21E88` | **нет** | `add esi, dword ptr [esi + 0x10]` | 21DD4: Nearest object for a squad of a priority [ported] (ai-recruit-candidate) |
| `22060` | `+19 <= 0` | `add esi, dword ptr [esi + 0x10]` |  |
| `2214D` | `+19 <= 0` | `add esi, dword ptr [esi + 0x10]` |  |
| `224AA` | **нет** | `add esi, dword ptr [esi + 0x10]` | 22435: Gather free workers into a squad [ported] (ai-gather-workers) |
| `2276D` | `+19` | `add edi, dword ptr [edi + 0x10]` | 226F1: AI upkeep: repair requests and decay [ported] (ai-226f1) |
| `227BB` | `+19 <= 0` | `add edi, dword ptr [edi + 0x10]` | 226F1: AI upkeep: repair requests and decay [ported] (ai-226f1) |
| `22F3D` | `+19` и `DAT[46]` | `add esi, dword ptr [esi + 0x10]` |  |
| `2316B` | **нет** | `add esi, dword ptr [esi + 0x10]` | 230ED: Procedures translated from the original instructions chunk by chunk (xlat |
| `23BFA` | `+19` и `DAT[46]` | `add edi, dword ptr [edi + 0x10]` | 23B8E: Procedure 23B8E..23C10 translated from the original instructions [ported] |

> Исполнением проверены четыре обхода из таблицы 1; остальные строки — чтение кода.

## Что сделать Claude

1. Основные переписи (`1E87A`, `D453`) проверяют `+19` и старую запись пропускают; особое внимание — обходам без проверки `+19` (`B5D8`, `B765`, `B942`, `B9EB`, `BA2E`, `202FB`, `2035A`, `206D5`, `20730`, `22435`): они считают и выбирают старую запись, пока она остаётся в цепочке (6 ходов после `D1BA`).
2. В порте `SkirmishAi.AiChain` уже скрывает старую запись — при проверке точного совпадения `B5D8`/`B9EB`/`206D5` учитывать это отличие.
