# Снимок региона и проверка победы

Сгенерировано `tools/call_graph.py` (--start 10CA0 --end 11150 --root 10CA0 --root 110C8). Не правьте вручную: статусы берутся из `data/reverse_engineering/annotations.json`, процедуры — рекурсивным спуском по коду.

| Статус | Процедур | Инструкций |
|---|---|---|
| ported | 2 | 147 |

| Процедура | Инстр. | Статус | Имя | Вызывает (✓ перенесено, ~ частично, · нет) |
|---|---|---|---|---|
| 10CA0 | 107 | ported | Campaign regions: snapshot of the running mission into its region | 1ECA0✓ |
| 110C8 | 40 | ported | Campaign regions: victory check (regions without enemies) |  |

## Вызываемое вне диапазона

| Процедура | Статус | Имя | Кто вызывает |
|---|---|---|---|
| 1ECA0 | ported | First living object of a DAT class | 10CA0 |
