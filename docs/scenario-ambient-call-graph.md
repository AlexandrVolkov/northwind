# C101: загрузка дополнительного звука

Сгенерировано `tools/call_graph.py` (--start 14771 --end 14802 --root 14771). Не правьте вручную: статусы берутся из `data/reverse_engineering/annotations.json`, процедуры — рекурсивным спуском по коду.

| Статус | Процедур | Инструкций |
|---|---|---|
| ported | 1 | 40 |

| Процедура | Инстр. | Статус | Имя | Вызывает (✓ перенесено, ~ частично, · нет) |
|---|---|---|---|---|
| 14771 | 40 | ported | Procedures translated from the original instructions (xlate_x86.py) | 36F0✓, 14ADE✓, 15501✓ |

## Вызываемое вне диапазона

| Процедура | Статус | Имя | Кто вызывает |
|---|---|---|---|
| 36F0 | ported | Procedures translated from the original instructions (xlate_x86.py) | 14771 |
| 14ADE | ported | Procedure translated from the original instructions (xlate_x86.py) | 14771 |
| 15501 | ported | Procedures translated from the original instructions (xlate_x86.py) | 14771 |
