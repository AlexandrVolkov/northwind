# Бит `10h` поля `+0F` у зданий (G126)

Оракул Unicorn: [`tools/building_0f_audit.py`](../tools/building_0f_audit.py) → [`tests/fixtures/building-0f.json`](../tests/fixtures/building-0f.json).

В оригинале `+0F` — 6-битная маска активности кнопок панели приказов (`LE:1 6ED6..6EF5`, `cl = 6`, слоты `0..5` в `[1978]`). Бит **`10h`** управляет **слотом 4**.

## 1. Все записи и чтения бита `10h` поля `+0F`

| Источник | Адрес | Операция | Когда / условие | Порт (строка) |
| --- | --- | --- | --- | --- |
| `LE:1` | `6ED6` | чтение 6 бит | Заполнение 6 слотов кнопок `[1978]` | `OriginalUnitActions.cs:1664,1688` |
| `LE:1` | `89F7` / `8A2A` | `and 0CFh` / `or 10h` | Юнит, раз в 32 обн.: владелец имеет `0xF08/0x508` (`1ECA0`+`22E46`+`BE2E`) | `OriginalUnitActions.cs:580-584` |
| `LE:1` | `AA48` | `mov [esi+0Fh], 24h` | Очередь производства опустела (`+22 == FFh`) — сбрасывает `10h` | `OriginalProductionRules.cs:43`, `SkirmishProduction.cs:125` |
| `LE:1` | `D68F` | `and [esi+0Fh], 0EFh` | Ворота перед открытием/закрытием | `OriginalGateMotion.cs:50` |
| `ARMY__01.WRK` | `1EF/1F9`, `316/320`, `49A/4A4`, `A45/A4F`, `DAD/DB7` | `or 10h` / `and 0EFh` | Продюсеры: `10h` при `+22 != FFh` (слот отмены), сброс при `FFh` | `OriginalBuildingScripts.cs:140` (нет в `SkirmishProduction.cs`) |
| `ARMY__01.WRK` | `83D`, `855` | `mov 18h` / `mov 14h` | Замок/главное здание во время действия | `OriginalBuildingScripts.cs:339-343`, `SkirmishMain.cs:835` (только UI-постройка!) |
| `ARMY__02.WRK` | `1F5/1FF`, `316/320`, `F28/F32`, `12EC/12F6` | `or 10h` / `and 0EFh` | Продюсеры врага/ИИ | `OriginalBuildingScripts.cs:140` |
| `ARMY__02.WRK` | `E22`, `E3A`, `11A2` | `mov 18h/14h`, `and 0EFh` | Замок и спецздания | нет в `Skirmish*.cs` |

## 2. Фикстура Unicorn (19 случаев)

| Случай | Источник | Вход `+0F` | Параметр | Выход `+0F` | Бит `10h` |
| --- | --- | --- | --- | --- | --- |
| `a1_1ef_busy` | `ARMY__01.WRK:1EF` | `04` | `+22=00` | `14` | **1** |
| `a1_1ef_idle` | `ARMY__01.WRK:1EF` | `14` | `+22=ff` | `04` | 0 |
| `a1_316_busy` | `ARMY__01.WRK:316` | `00` | `+22=02` | `10` | **1** |
| `a1_316_idle` | `ARMY__01.WRK:316` | `1f` | `+22=ff` | `0f` | 0 |
| `a1_49a_busy` | `ARMY__01.WRK:49A` | `04` | `+22=01` | `14` | **1** |
| `a1_49a_idle` | `ARMY__01.WRK:49A` | `14` | `+22=ff` | `04` | 0 |
| `a1_a45_busy` | `ARMY__01.WRK:A45` | `04` | `+22=03` | `14` | **1** |
| `a1_a45_idle` | `ARMY__01.WRK:A45` | `14` | `+22=ff` | `04` | 0 |
| `a1_dad_busy` | `ARMY__01.WRK:DAD` | `04` | `+22=00` | `14` | **1** |
| `a1_dad_idle` | `ARMY__01.WRK:DAD` | `14` | `+22=ff` | `04` | 0 |
| `a2_1f5_busy` | `ARMY__02.WRK:1F5` | `04` | `+22=00` | `14` | **1** |
| `a2_1f5_idle` | `ARMY__02.WRK:1F5` | `14` | `+22=ff` | `04` | 0 |
| `a2_f28_busy` | `ARMY__02.WRK:F28` | `04` | `+22=01` | `14` | **1** |
| `a2_f28_idle` | `ARMY__02.WRK:F28` | `14` | `+22=ff` | `04` | 0 |
| `a1_84f_zero` | `ARMY__01.WRK:84F` | `00` | `check0` | `00` | 0 |
| `a1_84f_nonzero` | `ARMY__01.WRK:84F` | `04` | `check0` | `14` | **1** |
| `le1_d68f_wait` | `LE:1:D68F` | `14` | `+23=0` | `04` | 0 |
| `le1_d68f_open` | `LE:1:D68F` | `14` | `+23=1` | `08` | 0 |
| `le1_aa48_empty` | `LE:1:AA44` | `14` | `+22=ff` | `24` | 0 |

## Что сделать Claude

1. `SkirmishMain.cs:835` выставляет бит `10h` только у `PlayerCastle` во время размещения здания (`PlacingBuilding && !PlacingLeader`). Для всех производящих зданий (казарма, конюшня, завод, шатёр) в `SkirmishProduction.cs` нужно также ставить `10h` при непустой очереди (`+22 != FFh`) и снимать при `FFh` (как `ARMY__01.WRK:1EF/1F9`), чтобы слот 4 (отмена) совпадал с оригиналом.
2. Проверить ворота (`D68F`) — `OriginalGateMotion.cs:50` уже сбрасывает `10h`.
