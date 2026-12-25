# Дампы порта для сверки прохода с x86

Сняты с `main` ed85f1c1 (25.12), оригинальный ИИ. Сцены `warN` — маг на войне: `SOAK_HIT=war SOAK_DUMP=300:250` на картах 1, 3, 5, 9. `longN` — без вмешательства: карта 2 `21800:250`, карта 3 `1300:900`, карта 6 `20000:250`.

Распаковать и сверить (инструмент — из `main`):

```bash
xz -dk dumps/war3.json.xz
python3 tools/compare_soak_with_original.py --game <Program_Executable_Files> --dump dumps/war3.json --more
```
