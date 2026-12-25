# Приказ «идти» (`4D50`, `+14 = 48h`) посреди боя (G101)

Оракул Unicorn: [`tools/march_in_battle_audit.py`](../tools/march_in_battle_audit.py) → [`tests/fixtures/march-in-battle.json`](../tests/fixtures/march-in-battle.json) (**48 случаев**).

**Оговорка при приёмке (25.12).** Оракул исполняет на x86 только `8273`. Перевод приказа в состояние и удары врага сделаны на Python, а исключение Unicorn пропускается молча. Доказано одно: `8273` не трогает `+1C`. Почему юнит бросает поход среди врагов, этот оракул не показывает — задача G106.

## 1. Механика оригинала (`LE:1 825D..826C`, `8273..82B8`)

- **Приём команды `4D50` (`+14 = 48h`):** `825D..826C` переводит `(0x48 >> 3) & 7 = 1` в `+14`, обнуляет `+15 = 0` и `+30 = 0` — **поле `+1C` (живая цель боя) при этом НЕ сбрасывается!**
- **Шаг состояния 1 (`8273..82B8`):**
  - `8286..8294` (фаза `0`): вызывает `8CA1(x=+22, y=+23)` (старт маршрута к точке) и `inc [+15]` (`8291`).
  - `829B..82A8` (фаза `1`, возврат `8D89 == 1` и `dl != 0`): проверяет бит `2` в `[+17]` (`test word [esi+0x17], 2`). Если выставлен — вызывает `8C98` (остановка) и пишет `+15 = 2` (`82A8`).
  - `82AC..82B5` (фаза `2`, возврат `8D89 == 2`): вызывает `8E81`; при завершении возвращает `+15 = 0` (`82B5`).
- **Во всех 48 / 48 случаях** поле `+1C` сохранилось неизменным на протяжении всех 20 шагов (см. фикстуру) — поэтому любой переход в боевое состояние/автоатаку снова подхватывает ту же цель!

## 2. Сравнение с портом (`Target`, `MirroredTarget`)

- В [`scripts/SkirmishActionWorld.cs:199,218`](../scripts/SkirmishActionWorld.cs) порт синхронизирует `actor.Target` с `actor.Record[0x1C]` через **`actor.MirroredTarget`**:
  `else if (actor.Target == actor.MirroredTarget) actor.Target = BitConverter.ToUInt32(actor.Record, 0x1c);`
- При приказе `4D50` в [`scripts/Skirmish.cs:756`](../scripts/Skirmish.cs) (`WriteOrder(actor, 0x48)`), если `actor.Record[0x1C]` не очищен, порт сохраняет связь через `MirroredTarget` так же, как оригинал.
- Расхождение возможно только если игрок менял цель вручную **в обход** `Record[0x1C]` (тогда `actor.Target != actor.MirroredTarget`, и копирование из `+1C` пропускается).

## 3. Таблица случаев (все 48)

| Случай | Юнит | Враг (кл.) | Бьёт? | Цель | После `8266` | `8291` | `82A8` | Финал `+14/+15` | `+1C` жив? | Итог |
| --- | --- | ---: | --- | --- | ---: | --- | --- | --- | --- | --- |
| `warrior_d1_nohit_unit` | warrior | 1 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d1_nohit_building` | warrior | 1 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d1_hit_unit` | warrior | 1 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d1_hit_building` | warrior | 1 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d3_nohit_unit` | warrior | 3 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d3_nohit_building` | warrior | 3 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d3_hit_unit` | warrior | 3 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d3_hit_building` | warrior | 3 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d8_nohit_unit` | warrior | 8 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d8_nohit_building` | warrior | 8 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d8_hit_unit` | warrior | 8 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `warrior_d8_hit_building` | warrior | 8 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d1_nohit_unit` | archer | 1 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d1_nohit_building` | archer | 1 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d1_hit_unit` | archer | 1 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d1_hit_building` | archer | 1 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d3_nohit_unit` | archer | 3 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d3_nohit_building` | archer | 3 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d3_hit_unit` | archer | 3 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d3_hit_building` | archer | 3 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d8_nohit_unit` | archer | 8 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d8_nohit_building` | archer | 8 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d8_hit_unit` | archer | 8 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `archer_d8_hit_building` | archer | 8 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d1_nohit_unit` | horseman | 1 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d1_nohit_building` | horseman | 1 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d1_hit_unit` | horseman | 1 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d1_hit_building` | horseman | 1 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d3_nohit_unit` | horseman | 3 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d3_nohit_building` | horseman | 3 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d3_hit_unit` | horseman | 3 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d3_hit_building` | horseman | 3 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d8_nohit_unit` | horseman | 8 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d8_nohit_building` | horseman | 8 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d8_hit_unit` | horseman | 8 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `horseman_d8_hit_building` | horseman | 8 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d1_nohit_unit` | hero | 1 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d1_nohit_building` | hero | 1 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d1_hit_unit` | hero | 1 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d1_hit_building` | hero | 1 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d3_nohit_unit` | hero | 3 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d3_nohit_building` | hero | 3 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d3_hit_unit` | hero | 3 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d3_hit_building` | hero | 3 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d8_nohit_unit` | hero | 8 | нет | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d8_nohit_building` | hero | 8 | нет | building | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d8_hit_unit` | hero | 8 | да | unit | `1` | 0 | — | `01/1` | да | `kept_march` |
| `hero_d8_hit_building` | hero | 8 | да | building | `1` | 0 | — | `01/1` | да | `kept_march` |

## Что сделать Claude

1. Подтверждено x86: `4D50` (`+14=48h` → `825D..826C`) **не очищает `+1C`**, поэтому цель боя остаётся привязанной к юниту. Если нужно улучшить отзывчивость отхода от боя, это отдельное отступление от оригинала.
2. В `docs/player-guide.md` кратко пояснить, что уводя отряд кликом «идти» из боя, можно увидеть возврат к прежней цели (G105).
