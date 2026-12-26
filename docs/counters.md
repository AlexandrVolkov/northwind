# Аудит счётчиков времени и кадров (G115)

Инструмент: [`tools/counter_audit.py`](../tools/counter_audit.py) (`--write` / `--check`).

- `fs:[10h]` и `[19EA]` растут **раз за обновление объектов** (`LE:1 42DB`, `42E1`).
- `[19E8]`, `[19E9]` и `[1CA9]` / `fs:[17Fh]` растут **раз за шаг мира** (`LE:1 9BF9`, `9C08`, `9C0E`, `9C19`) — вдвое чаще.
- Всего найдено обращений в `LE:1` и `ARMY__00..05.WRK`: **136**.

## 1. Сводка по файлам

| Файл | Обращений |
| --- | ---: |
| `NORWIND.LE1.asm` | 70 |
| `ARMY__00.WRK.asm` | 11 |
| `ARMY__01.WRK.asm` | 3 |
| `ARMY__02.WRK.asm` | 0 |
| `ARMY__03.WRK.asm` | 49 |
| `ARMY__04.WRK.asm` | 2 |
| `ARMY__05.WRK.asm` | 1 |

## 2. Сопоставление с портом (`тот же` / `другой`)

| Место порта | Символ | Оригинал | Порт | Статус | Доказательство |
| --- | --- | --- | --- | --- | --- |
| `scripts/SkirmishRockfall.cs:171` | `SkirmishRockfall.Tick` | `fs:[0x10] ([19EA])` | `battle.Tick19E9(Step) (когда Rock != null)` | **другой** | Скрипты эффектов (камнепад/остатки) в WRK читают `fs:[0x10]` (`42E1`, растёт раз за обновление объектов), а порт отдаёт им `[19E9]` (растёт вдвое чаще — раз за шаг мира). |
| `scripts/SkirmishDeathEffects.cs:59` | `DeathEffectWorld.Tick` | `fs:[0x10] ([19EA])` | `battle.Tick19E9(battle._poolStep)` | **другой** | Скрипты эффектов смерти в `ARMY__00/03.WRK` читают `fs:[0x10]` (`[19EA]`), а порт передаёт `[19E9]`. |
| `scripts/SkirmishGroundItems.cs:105` | `GroundItemWorld.Tick` | `fs:[0x10] ([19EA])` | `battle.Tick19E9(0)` | **другой** | Скрипты предметов на земле (`ARMY__00.WRK`) читают `fs:[0x10]` (`[19EA]`), а порт передаёт `Tick19E9(0)`. |
| `scripts/SkirmishPits.cs:34` | `Skirmish.StepPit` | `fs:[0x10] ([19EA])` | `(byte)_globalTick` | тот же | Ямы `ARMY__03:12,31` получают `_globalTick` (= `[19EA]`/`fs:[10]`). |
| `scripts/SkirmishRufin.cs:269,286` | `SkirmishRufinWorld.Time / Tick` | `fs:[0x17F] / fs:[0x10]` | `WorldTime / (byte)_globalTick` | тот же | `Time` = `[1CA9]`/`fs:[17F]`, `Tick` = `[19EA]`/`fs:[10]`. |
| `scripts/SkirmishMessages.cs:10,12,15,26,42` | `WorldTime / UpdateCounter / StepCounter / ExpireMessages / CheckLeader` | `[1CA9] / [19EA] / [19E9]` | `WorldTime / _globalTick / Tick19E9` | тот же | Все 5 счётчиков совпадают с частотой оригинала. |
| `scripts/SkirmishPopulation.cs:42,44` | `StepPopulation` | `[19E9] / [1CA9]` | `Tick19E9(_populationStep) / WorldTime` | тот же | Пересчёт раз в 32 шага мира по `[19E9]` и рост по `[1CA9]`. |
| `scripts/SkirmishEconomy.cs:311` | `FrameTail` | `[19EA]` | `_globalTick` | тот же | `OriginalBuildingFrames.Update` получает `_globalTick`. |
| `scripts/SkirmishMining.cs:47,85` | `MineExtract / CastleReceive` | `[19EA]` | `_globalTick` | тот же | `OriginalOreRules.Extract` / `CastleReceive` получают `_globalTick`. |
| `scripts/SkirmishContainers.cs:126` | `Tick19E9 / Tick19EA` | `[19E9] / [19EA]` | `battle.Tick19E9 / battle._globalTick` | тот же | Разделены явно и правильно. |

## 3. Все обращения в `NORWIND.LE1.asm` и `ARMY__00..05.WRK.asm`

| Файл | Адрес | Счётчик | Маска | Инструкция |
| --- | --- | --- | --- | --- |
| `NORWIND.LE1.asm` | `256D` | `0x1ca9` | `—` | `mov dword ptr [0x1ca9], eax` |
| `NORWIND.LE1.asm` | `2627` | `0x19ea` | `—` | `mov al, byte ptr [0x19ea]` |
| `NORWIND.LE1.asm` | `262C` | `fs:[0x10]` | `—` | `mov byte ptr fs:[0x10], al` |
| `NORWIND.LE1.asm` | `334D` | `0x1ca9` | `—` | `push dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `335B` | `0x1ca9` | `—` | `sub eax, dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `337E` | `0x1ca9` | `—` | `mov dword ptr [0x1ca9], ebx` |
| `NORWIND.LE1.asm` | `42DB` | `0x19ea` | `—` | `inc byte ptr [0x19ea]` |
| `NORWIND.LE1.asm` | `42E1` | `fs:[0x10]` | `—` | `inc byte ptr fs:[0x10]` |
| `NORWIND.LE1.asm` | `4375` | `0x19ea` | `7` | `test byte ptr [0x19ea], 7` |
| `NORWIND.LE1.asm` | `4533` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `913A` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `9189` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `9BF9` | `0x19e8` | `—` | `inc byte ptr [0x19e8]` |
| `NORWIND.LE1.asm` | `9C08` | `0x19e9` | `—` | `inc byte ptr [0x19e9]` |
| `NORWIND.LE1.asm` | `9C0E` | `0x1ca9` | `—` | `inc dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `9C14` | `0x1ca9` | `—` | `mov eax, dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `9C19` | `fs:[0x17f]` | `—` | `mov dword ptr fs:[0x17f], eax` |
| `NORWIND.LE1.asm` | `9D30` | `0x19e9` | `0xff` | `test byte ptr [0x19e9], 0xff` |
| `NORWIND.LE1.asm` | `9D39` | `0x1ca9` | `0xfff` | `test dword ptr [0x1ca9], 0xfff` |
| `NORWIND.LE1.asm` | `9F02` | `0x19e8` | `0` | `cmp byte ptr [0x19e8], 0` |
| `NORWIND.LE1.asm` | `A463` | `0x19ea` | `—` | `add al, byte ptr [0x19ea]` |
| `NORWIND.LE1.asm` | `B4E3` | `0x19ea` | `0xf` | `test byte ptr [0x19ea], 0xf` |
| `NORWIND.LE1.asm` | `C926` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `C94E` | `0x19ea` | `1` | `test byte ptr [0x19ea], 1` |
| `NORWIND.LE1.asm` | `CCAE` | `0x19ea` | `0xf` | `test byte ptr [0x19ea], 0xf` |
| `NORWIND.LE1.asm` | `CD05` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `D3EE` | `0x19e9` | `0x1f` | `test byte ptr [0x19e9], 0x1f` |
| `NORWIND.LE1.asm` | `D432` | `0x1ca9` | `—` | `test dword ptr [0x1ca9], eax` |
| `NORWIND.LE1.asm` | `EE13` | `0x1ca9` | `—` | `mov eax, dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `EEBB` | `0x19e9` | `—` | `mov al, byte ptr [0x19e9]` |
| `NORWIND.LE1.asm` | `EEDD` | `0x1ca9` | `—` | `cmp eax, dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `F629` | `0x19e9` | `0xf` | `test byte ptr [0x19e9], 0xf` |
| `NORWIND.LE1.asm` | `F776` | `0x1ca9` | `—` | `mov eax, dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `F7A1` | `0x19ea` | `1` | `test byte ptr [0x19ea], 1` |
| `NORWIND.LE1.asm` | `F7E3` | `0x19ea` | `1` | `test byte ptr [0x19ea], 1` |
| `NORWIND.LE1.asm` | `F862` | `0x19ea` | `1` | `test byte ptr [0x19ea], 1` |
| `NORWIND.LE1.asm` | `FB2E` | `0x1ca9` | `—` | `mov eax, dword ptr [0x1ca9]` |
| `NORWIND.LE1.asm` | `FB3E` | `0x19e8` | `—` | `mov al, byte ptr [0x19e8]` |
| `NORWIND.LE1.asm` | `FB46` | `0x19e9` | `—` | `mov al, byte ptr [0x19e9]` |
| `NORWIND.LE1.asm` | `FB4E` | `0x19ea` | `—` | `mov al, byte ptr [0x19ea]` |
| `NORWIND.LE1.asm` | `FCF4` | `0x1ca9` | `—` | `mov dword ptr [0x1ca9], eax` |
| `NORWIND.LE1.asm` | `FD04` | `0x19e8` | `—` | `mov byte ptr [0x19e8], al` |
| `NORWIND.LE1.asm` | `FD0C` | `0x19e9` | `—` | `mov byte ptr [0x19e9], al` |
| `NORWIND.LE1.asm` | `FD14` | `0x19ea` | `—` | `mov byte ptr [0x19ea], al` |
| `NORWIND.LE1.asm` | `FFEE` | `0x1ca9` | `—` | `mov dword ptr [0x1ca9], 0` |
| `NORWIND.LE1.asm` | `10D23` | `0x19e9` | `—` | `mov eax, dword ptr [esi + 0x19e9]` |
| `NORWIND.LE1.asm` | `10E2E` | `0x1ca9` | `—` | `add dword ptr [0x1ca9], eax` |
| `NORWIND.LE1.asm` | `10E82` | `0x19e9` | `—` | `mov eax, dword ptr [esi + 0x19e9]` |
| `NORWIND.LE1.asm` | `10F05` | `0x1ca9` | `—` | `add dword ptr [0x1ca9], eax` |
| `NORWIND.LE1.asm` | `10F5E` | `0x19e9` | `—` | `mov eax, dword ptr [esi + 0x19e9]` |
| `NORWIND.LE1.asm` | `10FE6` | `0x19e9` | `—` | `mov ecx, dword ptr [esi + 0x19e9]` |
| `NORWIND.LE1.asm` | `10FF5` | `0x19e9` | `—` | `mov ebx, dword ptr [esi + 0x19e9]` |
| `NORWIND.LE1.asm` | `11816` | `0x19e9` | `—` | `mov eax, dword ptr [eax + 0x19e9]` |
| `NORWIND.LE1.asm` | `1188F` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `11A63` | `0x19e9` | `0` | `cmp dword ptr [edx + 0x19e9], 0` |
| `NORWIND.LE1.asm` | `11F74` | `0x19e9` | `0xff` | `test byte ptr [0x19e9], 0xff` |
| `NORWIND.LE1.asm` | `11FD8` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `12032` | `0x19ea` | `0xff` | `test byte ptr [0x19ea], 0xff` |
| `NORWIND.LE1.asm` | `121AE` | `0x19ea` | `0x3f` | `test byte ptr [0x19ea], 0x3f` |
| `NORWIND.LE1.asm` | `12D47` | `0x19ea` | `1` | `test byte ptr [0x19ea], 1` |
| `NORWIND.LE1.asm` | `1E625` | `0x19e8` | `—` | `mov byte ptr [esi + 0x19e8], al` |
| `NORWIND.LE1.asm` | `1E891` | `0x19e9` | `—` | `mov dword ptr [esi + 0x19e9], eax` |
| `NORWIND.LE1.asm` | `1E961` | `0x19e9` | `—` | `add dword ptr [esi + 0x19e9], eax` |
| `NORWIND.LE1.asm` | `1EA4B` | `0x19e9` | `0x190` | `cmp dword ptr [esi + 0x19e9], 0x190` |
| `NORWIND.LE1.asm` | `1F080` | `0x19e8` | `—` | `mov byte ptr [esi + 0x19e8], cl` |
| `NORWIND.LE1.asm` | `1F0AB` | `0x19e8` | `—` | `inc byte ptr [esi + 0x19e8]` |
| `NORWIND.LE1.asm` | `1F72C` | `0x19e9` | `0xff` | `cmp byte ptr [0x19e9], 0xff` |
| `NORWIND.LE1.asm` | `20BDB` | `0x19e8` | `—` | `cmp ah, byte ptr [esi + 0x19e8]` |
| `NORWIND.LE1.asm` | `20FF4` | `0x19e9` | `—` | `mov eax, dword ptr [esi + 0x19e9]` |
| `NORWIND.LE1.asm` | `20FFA` | `0x19e9` | `—` | `mov ebx, dword ptr [edx + 0x19e9]` |
| `ARMY__00.WRK.asm` | `1BE` | `fs:[0x10]` | `0x7f` | `test byte ptr fs:[0x10], 0x7f` |
| `ARMY__00.WRK.asm` | `1C7` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__00.WRK.asm` | `266` | `fs:[0x10]` | `0x7f` | `test byte ptr fs:[0x10], 0x7f` |
| `ARMY__00.WRK.asm` | `26F` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__00.WRK.asm` | `2E5` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__00.WRK.asm` | `377` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__00.WRK.asm` | `3BB` | `fs:[0x10]` | `0x3f` | `test byte ptr fs:[0x10], 0x3f` |
| `ARMY__00.WRK.asm` | `43A` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__00.WRK.asm` | `1052` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__00.WRK.asm` | `111B` | `fs:[0x10]` | `7` | `test byte ptr fs:[0x10], 7` |
| `ARMY__00.WRK.asm` | `11B1` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__01.WRK.asm` | `E2D` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__01.WRK.asm` | `EB9` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__01.WRK.asm` | `F85` | `fs:[0x10]` | `3` | `test byte ptr fs:[0x10], 3` |
| `ARMY__03.WRK.asm` | `451` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `48C` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `4C7` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `4F1` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `55E` | `fs:[0x10]` | `7` | `test byte ptr fs:[0x10], 7` |
| `ARMY__03.WRK.asm` | `5E1` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `64C` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `822` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `86E` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `8B0` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `8BD` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `96C` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `CC2` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `E3F` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `119A` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `1317` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `15CB` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `181A` | `fs:[0x17f]` | `—` | `mov eax, dword ptr fs:[0x17f]` |
| `ARMY__03.WRK.asm` | `1827` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `190B` | `fs:[0x17f]` | `—` | `mov eax, dword ptr fs:[0x17f]` |
| `ARMY__03.WRK.asm` | `195E` | `fs:[0x17f]` | `—` | `mov eax, dword ptr fs:[0x17f]` |
| `ARMY__03.WRK.asm` | `1992` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `1AEE` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `1C7C` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `1DEE` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `1E77` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `1FB1` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `201B` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `2248` | `fs:[0x17f]` | `—` | `mov eax, dword ptr fs:[0x17f]` |
| `ARMY__03.WRK.asm` | `232C` | `fs:[0x17f]` | `—` | `mov eax, dword ptr fs:[0x17f]` |
| `ARMY__03.WRK.asm` | `2389` | `fs:[0x17f]` | `—` | `mov eax, dword ptr fs:[0x17f]` |
| `ARMY__03.WRK.asm` | `23BD` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `2519` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `261A` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `27E0` | `fs:[0x10]` | `0x1f` | `test byte ptr fs:[0x10], 0x1f` |
| `ARMY__03.WRK.asm` | `282B` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `287B` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `28D5` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `2989` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `29FC` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |
| `ARMY__03.WRK.asm` | `2D0E` | `fs:[0x10]` | `0x3f` | `test byte ptr fs:[0x10], 0x3f` |
| `ARMY__03.WRK.asm` | `2D6F` | `fs:[0x10]` | `0x3f` | `test byte ptr fs:[0x10], 0x3f` |
| `ARMY__03.WRK.asm` | `2D9B` | `fs:[0x10]` | `3` | `test byte ptr fs:[0x10], 3` |
| `ARMY__03.WRK.asm` | `2DFE` | `fs:[0x10]` | `0x3f` | `test byte ptr fs:[0x10], 0x3f` |
| `ARMY__03.WRK.asm` | `3025` | `fs:[0x10]` | `3` | `test byte ptr fs:[0x10], 3` |
| `ARMY__03.WRK.asm` | `325B` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__03.WRK.asm` | `3358` | `fs:[0x10]` | `3` | `test byte ptr fs:[0x10], 3` |
| `ARMY__03.WRK.asm` | `33C7` | `fs:[0x10]` | `3` | `test byte ptr fs:[0x10], 3` |
| `ARMY__03.WRK.asm` | `33F9` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__04.WRK.asm` | `143` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__04.WRK.asm` | `185` | `fs:[0x10]` | `1` | `test byte ptr fs:[0x10], 1` |
| `ARMY__05.WRK.asm` | `7B` | `fs:[0x10]` | `0xff` | `test byte ptr fs:[0x10], 0xff` |

## Что сделать Claude

1. Заменить `battle.Tick19E9(...)` на `battle._globalTick` (`fs:[0x10]` = `[19EA]`) в трёх местах порта:
   - `scripts/SkirmishRockfall.cs:171` (эффекты с `Rock != null`);
   - `scripts/SkirmishDeathEffects.cs:59` (`DeathEffectWorld.Tick`);
   - `scripts/SkirmishGroundItems.cs:105` (`GroundItemWorld.Tick`).
2. После правок обновить список `PORT_MISMATCHES` и перепроверить `python3 tools/counter_audit.py --check`.
