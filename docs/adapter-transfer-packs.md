# G60. Пакеты переноса для пяти главных адаптеров

Генератор: [adapter_transfer_packs.py](../tools/adapter_transfer_packs.py), фикстура: [adapter-transfer-packs.json](../tests/fixtures/adapter-transfer-packs.json), тест: [test_adapter_transfer_packs.py](../tests/test_adapter_transfer_packs.py).

Всего пакетов: **5**, всего реальных Unicorn-случаев (непатченный `LE:1`): **500** (по **100** на адаптер).

## Сводная таблица

| Пакет | Адаптер C# | Адрес `LE:1` | Перенесённая цель | Случаев | `SHA-256` |
|---|---|---|---|---:|---|
| `pack1_route_cursor_8120` | `scripts/Skirmish.cs (RebuildRoute / OriginalWalkEnd) & scripts/SkirmishRoute.cs (Clear)` | `LE:1 0x8120..0x813D` | `OriginalRoutePool.Release (scripts/OriginalRoutePool.cs)` | 100 | `ece2263e545d…` |
| `pack2_population_step_d40c` | `scripts/SkirmishPopulation.cs (PopulationStep)` | `LE:1 0xD40C..0xD452` | `OriginalParticipantStats.Step (scripts/OriginalParticipantStats.cs)` | 100 | `a72d0077f56b…` |
| `pack3_selection_switch_6a73` | `scripts/SkirmishMain.cs (IssueOrder / selection switch)` | `LE:1 0x6A73 / 0x6ACD` | `OriginalUnitActions.F6A73 / F6ACD (scripts/OriginalUnitActions.cs)` | 100 | `266239dab8fc…` |
| `pack4_template_lookup_6885` | `scripts/SkirmishActionWorld.cs / scripts/OriginalUnitActions.cs` | `LE:1 0x6885..0x689F` | `OriginalUnitActions.TemplateOffset (scripts/OriginalUnitActions.cs)` | 100 | `6b50534af2ac…` |
| `pack5_step_admission_7c63` | `scripts/Skirmish.cs (StepAdmission)` | `LE:1 0x7C63..0x7CE0 (prefix)` | `OriginalMovementAdmission / OriginalPathfinder (scripts/OriginalPathfinder.cs)` | 100 | `071292d991a2…` |

## Контракты входов и выходов

### `pack1_route_cursor_8120` (`LE:1 0x8120..0x813D`)

- **Адаптер:** `scripts/Skirmish.cs (RebuildRoute / OriginalWalkEnd) & scripts/SkirmishRoute.cs (Clear)`
- **Перенесённая цель:** `OriginalRoutePool.Release (scripts/OriginalRoutePool.cs)`
- **Входы:** ESI=record ptr, record[+28]=cursor u32, [0x6B6]=route pool base
- **Выходы:** if cursor!=FFFFFFFFh: pool[(cursor>>1)&~3Fh]=FFh, record[+28]=FFFFFFFFh
- **Unicorn-случаев:** **100**, `SHA-256`: `ece2263e545d7ef85ad0554b6d6453db2835dccaf3e78d9fde108cc73aad2b56`

### `pack2_population_step_d40c` (`LE:1 0xD40C..0xD452`)

- **Адаптер:** `scripts/SkirmishPopulation.cs (PopulationStep)`
- **Перенесённая цель:** `OriginalParticipantStats.Step (scripts/OriginalParticipantStats.cs)`
- **Входы:** [0x6C6]=count, [0x1CA9]=clock, participant[+24]=idle, [+28]=busy, [+2C]=support, [+30]=cap
- **Выходы:** mask = (0x3FF >> (min(support,100) >> 5)) | 1; if (clock & mask)==0 and idle+busy<cap: idle++
- **Unicorn-случаев:** **100**, `SHA-256`: `a72d0077f56be6318236553346afe545dc9f69f4ce5b0d6af2dce68acaf390f0`

### `pack3_selection_switch_6a73` (`LE:1 0x6A73 / 0x6ACD`)

- **Адаптер:** `scripts/SkirmishMain.cs (IssueOrder / selection switch)`
- **Перенесённая цель:** `OriginalUnitActions.F6A73 / F6ACD (scripts/OriginalUnitActions.cs)`
- **Входы:** [0x1C87], [0x1C89], [0x1A1B], [0x1969]
- **Выходы:** 6A73: [1C89]=0,[1A1B]=1; 6ACD: [1C89]=1,[1969]=0,[1A1B]=1 (preserves [1C87])
- **Unicorn-случаев:** **100**, `SHA-256`: `266239dab8fc7154d2557f520afc09231599ed928c18791a8999717f6fbe9dd0`

### `pack4_template_lookup_6885` (`LE:1 0x6885..0x689F`)

- **Адаптер:** `scripts/SkirmishActionWorld.cs / scripts/OriginalUnitActions.cs`
- **Перенесённая цель:** `OriginalUnitActions.TemplateOffset (scripts/OriginalUnitActions.cs)`
- **Входы:** ESI=record ptr, record[+00]=army (0..5), record[+0E]=template, [0x6CE+army*56h]=DAT base
- **Выходы:** EDI = DAT_base + template * 171
- **Unicorn-случаев:** **100**, `SHA-256`: `6b50534af2ac53ea81f4f2d08d2c244eb98ef512bb50bfab0ea3671b8e00b93a`

### `pack5_step_admission_7c63` (`LE:1 0x7C63..0x7CE0 (prefix)`)

- **Адаптер:** `scripts/Skirmish.cs (StepAdmission)`
- **Перенесённая цель:** `OriginalMovementAdmission / OriginalPathfinder (scripts/OriginalPathfinder.cs)`
- **Входы:** AL=flag, ESI=record ptr, [0x6CE+army*56h], [0x98C+owner*F5h], [0x18CE..18E5]
- **Выходы:** [2753]=AL, [1C49]=DAT_rec, [2798]=hostiles, [2741]=DAT[+3F], [2750]=layer, [273F..2740]=W/H, [2748..2749]=maxY/maxX
- **Unicorn-случаев:** **100**, `SHA-256`: `071292d991a23e9e25e016f92564c40490ce70e79b9bc430adc66da47dcdb01d`

## Что сделать Claude

- **Файлы:** `scripts/Skirmish.cs`, `scripts/SkirmishPopulation.cs`, `scripts/SkirmishMain.cs`, `scripts/SkirmishActionWorld.cs`.
- **Точное изменение:** последовательно заменить 5 перечисленных адаптеров вызовами уже перенесённых целей из столбца «Перенесённая цель», сверяя результаты по `tests/fixtures/adapter-transfer-packs.json` (`100` случаев на каждый адаптер).
- **Чем проверить:** `NORTHWIND_GAME="$GAME" python3 tools/adapter_transfer_packs.py --game "$GAME" --check` и `NORTHWIND_GAME="$GAME" python3 -m unittest tests/test_adapter_transfer_packs.py`.
