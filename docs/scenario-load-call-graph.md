# C101: этапы загрузки карты

Сгенерировано `tools/call_graph.py` (--start 2D9E --end 3180 --root 2D9E). Не правьте вручную: статусы берутся из `data/reverse_engineering/annotations.json`, процедуры — рекурсивным спуском по коду.

| Статус | Процедур | Инструкций |
|---|---|---|
| ported | 2 | 236 |

| Процедура | Инстр. | Статус | Имя | Вызывает (✓ перенесено, ~ частично, · нет) |
|---|---|---|---|---|
| 2D9E | 26 | ported | Procedures translated from the original instructions (xlate_x86.py) | 2480✓, 2DF8✓, 36A2✓, 37F5✓, 3B23✓, 420D✓, 14771✓, 15501✓, 1E4F0✓ |
| 2DF8 | 210 | ported | Level loader of one map (files through INT 21h) translated from the original instructions (xlate_x86.py) | 36F0✓ |

## Вызываемое вне диапазона

| Процедура | Статус | Имя | Кто вызывает |
|---|---|---|---|
| 2480 | ported | Clear direction flag | 2D9E |
| 36A2 | ported | Procedures translated from the original instructions (xlate_x86.py) | 2D9E |
| 36F0 | ported | Procedures translated from the original instructions (xlate_x86.py) | 2DF8 |
| 37F5 | ported | Procedures translated from the original instructions chunk by chunk (xlate_chunks.py): Graphics and sound helpers (3-chunk set 37F5..3C08) | 2D9E |
| 3B23 | ported | Procedures translated from the original instructions chunk by chunk (xlate_chunks.py): Graphics and sound helpers (3-chunk set 37F5..3C08) | 2D9E |
| 420D | ported | Procedures translated from the original instructions chunk by chunk (xlate_chunks.py): procedure 420D | 2D9E |
| 14771 | ported | Procedures translated from the original instructions (xlate_x86.py) | 2D9E |
| 15501 | ported | Procedures translated from the original instructions (xlate_x86.py) | 2D9E |
| 1E4F0 | ported | Procedures translated from the original instructions (xlate_x86.py) | 2D9E |
