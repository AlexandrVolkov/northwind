# C101: полный хвост инициализации карты

Сгенерировано `tools/call_graph.py` (--start 2480 --end 2646 --root 2480). Не правьте вручную: статусы берутся из `data/reverse_engineering/annotations.json`, процедуры — рекурсивным спуском по коду.

| Статус | Процедур | Инструкций |
|---|---|---|
| ported | 1 | 107 |

| Процедура | Инстр. | Статус | Имя | Вызывает (✓ перенесено, ~ частично, · нет) |
|---|---|---|---|---|
| 2480 | 107 | ported | Clear direction flag | 2646✓, 6EB2✓, 9E7D✓, DEC8✓, DEE4✓, 1E53A✓ |

## Вызываемое вне диапазона

| Процедура | Статус | Имя | Кто вызывает |
|---|---|---|---|
| 2646 | ported | Procedure 2646..26F4 translated from the original instructions | 2480 |
| 6EB2 | ported | Clear the slot table (6EB2) | 2480 |
| 9E7D | ported | Wind vector, direction and random acceleration | 2480 |
| DEC8 | ported | Message queue: reset (DEC8) | 2480 |
| DEE4 | ported | Put a message record into the queue and call its handler (DEE4) | 2480 |
| 1E53A | ported | AI block initialisation from character table | 2480 |
