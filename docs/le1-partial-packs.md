# Последние 3,9 КБ `partial` в `LE:1` (G131)

Инструмент: [`tools/le1_partial_packs_audit.py`](../tools/le1_partial_packs_audit.py) → [`tests/fixtures/le1-partial-packs.json`](../tests/fixtures/le1-partial-packs.json).

- Всего `partial`-пометок в `LE:1`: **79** (**3934 Б**).
- Первые **5** диапазонов дают **2813 Б** (71.5% всего остатка!).
- Остальные **74** записей — в основном короткие косвенные переходы `cx-c75-*` (по `2..7 Б`, всего **1121 Б**).

## 1. Первые 5 пакетов по важности и размеру (с пробой Unicorn)

| Диапазон | Байт | ID пометки | Суть | Видно игроку? | Проба Unicorn (`entry → stop`) | Точка подключения |
| --- | ---: | --- | --- | --- | --- | --- |
| `0x07497..0x079C0` | 1321 | `route-search-state-machine` | Local contour search state machine | да (поиск обхода) | `0x07497 → 0x2FF000` | `OriginalRouteSearch` |
| `0x0FC63..0x0FEC6` | 611 | `cx-c101-real-map-read` | Read saved state through real map loading and LE3 container | да (возврат на карту 11h) | `0x0FC63 → 0x0F8ED` (UcError:Unhandled CPU exception (UC_ERR_EXCEPTION)) | `SkirmishRevisit.cs (класса загрузки в порте нет)` |
| `0x02480..0x02646` | 454 | `cx-c101-empty-world-init` | World initialization with separate data regions and empty object chains | да (запуск карты) | `0x02480 → 0x02499` | `Skirmish.cs (отдельного класса нет)` |
| `0x09210..0x092FC` | 236 | `worker-animation-dispatch` | Worker stationary animation dispatch | да (анимация рабочего) | `0x09210 → 0x2FF000` | `отдельного класса нет` |
| `0x08F70..0x0902F` | 191 | `worker-approach` | Approach and handoff state machine | да (подход/передача руды) | `0x08F70 → 0x2FF000` | `OriginalWorkerApproach` |

## 2. Все оставшиеся `partial`-диапазоны `LE:1` (топ 20)

| Диапазон | Байт | ID | Название |
| --- | ---: | --- | --- |
| `0x07497..0x079C0` | 1321 | `route-search-state-machine` | Local contour search state machine |
| `0x0FC63..0x0FEC6` | 611 | `cx-c101-real-map-read` | Read saved state through real map loading and LE3 container |
| `0x02480..0x02646` | 454 | `cx-c101-empty-world-init` | World initialization with separate data regions and empty object chain |
| `0x09210..0x092FC` | 236 | `worker-animation-dispatch` | Worker stationary animation dispatch |
| `0x08F70..0x0902F` | 191 | `worker-approach` | Approach and handoff state machine |
| `0x073F5..0x07497` | 162 | `route-prepare` | Prepare local contour search |
| `0x093AD..0x09429` | 124 | `worker-strike-init` | Initialize worker strike animation |
| `0x02D9E..0x02DF8` | 90 | `cx-c101-full-map-load` | Connect whole map loading with separate LE3 and FS |
| `0x06EC1..0x06F18` | 87 | `single-command-panel` | Single selection command panel filtered by WorkFlags |
| `0x08585..0x085CC` | 71 | `forestry-work` | Worker strike requests and timber-load counter |
| `0x0945C..0x09498` | 60 | `worker-strike-effect-args` | Prepare worker strike effect arguments |
| `0x090E9..0x09124` | 59 | `worker-common-update` | Common worker animation update prefix |
| `0x0B72D..0x0B764` | 55 | `group-command-panel-filter` | Intersect command slots across selected group members |
| `0x063CB..0x063F7` | 44 | `health-gauge-color` | Update health gauge value and threshold color |
| `0x08227..0x0824F` | 40 | `worker-action-dispatch` | Worker action dispatcher |
| `0x1430D..0x14314` | 7 | `cx-c75-1430d` | CALL 7003 + 4×EAX → 1433D 143DE 1446A 144DA 1459B 1459C 1459D 1459E |
| `0x04930..0x04937` | 7 | `cx-c75-4930` | CALL 14 + 4×[2] |
| `0x12FCE..0x12FD5` | 7 | `cx-c75-12fce` | CALL 6A3D + 4×EBX |
| `0x1449A..0x144A1` | 7 | `cx-c75-1449a` | CALL 7013 + 4×EAX |
| `0x176D5..0x176DC` | 7 | `cx-c75-176d5` | CALL 9B69 + 4×EAX |

> Проба Unicorn показывает только, что вход исполняется. Чего не хватает до полного переноса, она не говорит.

## Что сделать Claude

1. Закрыть 5 крупнейших пакетов (`2813 Б` = 71,5% остатка): `0x07497..0x079C0` (`route-search-state-machine`), `0x0FC63..0x0FEC6` (`cx-c101-real-map-read`), `0x02480..0x02646` (`cx-c101-empty-world-init`), `0x09210..0x092FC` (`worker-animation-dispatch`), `0x08F70..0x0902F` (`worker-approach`).
2. Оставшиеся 74 мелких записей `cx-c75-*` закрываются пакетно после подтверждения таблиц косвенных переходов (не влияют на кампанию, если покрыты фикстурами вызывающих).
