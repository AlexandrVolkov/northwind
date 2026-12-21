# G43: Полнота `SkirmishEffects.Pure` и всех эффектов пула `ARMY__00..05.DAT`

Отчёт сгенерирован автоматически инструментом [`tools/effect_pool_pure_audit.py`](../tools/effect_pool_pure_audit.py)
по оригинальным `NORWIND.EXE` (`LE:1`), `ARMY__00..05.DAT`, `ARMY__00..05.WRK`, текущему коду
[`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) и разметке [`data/reverse_engineering/annotations.json`](../data/reverse_engineering/annotations.json).

## 1. Сводка по армиям

| Армия | Ненулевых типов в DAT | Запрашиваются LE:1/WRK/DAT | В `Pure` | В пуле (другой `Kind`) | Отдельный путь `Skirmish*` | Не в пуле (запрашиваются) | Не запрашиваются |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ARMY__00` | 35 | 34 | 0 | 20 | 4 | **10** | 1 |
| `ARMY__01` | 12 | 11 | 11 | 0 | 0 | **1** | 0 |
| `ARMY__02` | 18 | 18 | 17 | 0 | 1 | **0** | 0 |
| `ARMY__03` | 21 | 21 | 4 | 0 | 3 | **14** | 0 |
| `ARMY__04` | 3 | 3 | 0 | 0 | 0 | **3** | 0 |
| `ARMY__05` | 1 | 1 | 0 | 0 | 0 | **1** | 0 |
| **Итого** | **90** | **88** | **32** | **20** | **8** | **29** | **1** |

Ключевые наблюдения по текущему [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs):

- `Pure[1]` покрывает все 11 скриптов `Scripts[1]` (`0x10ED..0x12E5`), `Pure[2]` — все 17 скриптов `Scripts[2]` (включая `k=3, 4` — пламя/обломки `0x1795`/`0x1828`, добавленные 21.12), `Pure[3]` — все 4 драконьих скрипта `Scripts[3]` (`0x324C..0x33E0`).
- `Scripts[0]` содержит 8 скриптов `OriginalArmy00Effects` (`0x1267..0x14CE`), но `Pure[0]` пуст (`[]`), а `Kind(0, type)` возвращает `-1` для всех типов вне `StoneTypes`, `FootKind`, `FragmentKind` и `SparkKind`/`HardSparkKind` — поэтому `OriginalArmy00Effects.Run` вообще не вызывается из `SkirmishEffects`.
- `Kind(army, type)` отсекает `army > 3`, поэтому эффекты `ARMY__04` (вулкан, 3 типа) и `ARMY__05` (останки фауны `0x0313`, 1 тип) пул не принимает (и `OriginalEffectTypes.Load` загружает только армии 0..3).
- Все 90 ненулевых скриптов эффектов `ARMY__00..05.WRK` уже имеют пометку `ported` в `annotations.json` — отсутствуют именно подключения к пулу/вызывающим местам.

## 2. Запрашиваемые типы, которых ещё нет в `Pure` и нет в `Skirmish*`

| Армия | Тип | Размер | WRK | Режим | Источники запроса (LE:1 / WRK / DAT) | Пометка `annotations.json` | Перевод C# | Примечание |
|---|---|---|---|---:|---|---|---|---|
| `ARMY__00` | `0x07` | 32×32 | `0x07FE` | 4 | `ARMY__00.WRK 0x67E` (переход je 0x07FE) | `army00-fx7fe-7fe` (`ported`) | `scripts/OriginalObjectScripts.cs` | OriginalArrowRules возвращает 7FE/AEB, но StepArrow отбрасывает результат |
| `ARMY__00` | `0x0F` | 32×32 | `0x0AEB` | 0 | `ARMY__00.WRK 0x684` (переход jmp 0x0AEB) | `army00-fxaeb-aeb` (`ported`) | `scripts/OriginalObjectScripts.cs` | OriginalArrowRules возвращает 7FE/AEB, но StepArrow отбрасывает результат |
| `ARMY__00` | `0x19` | 0×0 | `0x10B3` | 1 | `ARMY__03.DAT t8+70` (LE:1 948B (DAT[+70]=0x99)); `ARMY__05.DAT t0+70` (LE:1 948B (DAT[+70]=0x99)) | `army00-fx10b3-10b3` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__00` | `0x1A` | 0×0 | `0x1105` | 1 | `LE:1 0x120D8` (call 9727 (BL=0x9A)); `ARMY__00.WRK 0x1185` (FS:19 (9727), BL=0x9A) | `army00-fx1105-1105` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__00` | `0x1C` | 0×0 | `0x129D` | 1 | `ARMY__01.DAT t19+70` (LE:1 948B (DAT[+70]=0x9C)) | `army__00-effects-1267` (`ported`) | `scripts/OriginalArmy00Effects.cs` | есть в `Scripts[0]` (`k=1`), но `Pure[0]` пуст |
| `ARMY__00` | `0x1E` | 72×72 | `0x13A3` | 4 | `LE:1 0x1228C` (call 9727 (BL=0x9E)) | `army__00-effects-1267` (`ported`) | `scripts/OriginalArmy00Effects.cs` | есть в `Scripts[0]` (`k=3`), но `Pure[0]` пуст |
| `ARMY__00` | `0x1F` | 72×72 | `0x13F9` | 4 | `LE:1 0x122CC` (call 9727 (BL=0x9F)) | `army__00-effects-1267` (`ported`) | `scripts/OriginalArmy00Effects.cs` | есть в `Scripts[0]` (`k=4`), но `Pure[0]` пуст |
| `ARMY__00` | `0x20` | 72×72 | `0x143D` | 4 | `LE:1 0x1230C` (call 9727 (BL=0xA0)) | `army__00-effects-1267` (`ported`) | `scripts/OriginalArmy00Effects.cs` | есть в `Scripts[0]` (`k=5`), но `Pure[0]` пуст |
| `ARMY__00` | `0x21` | 0×0 | `0x1481` | 1 | `ARMY__05.DAT t2+70` (LE:1 948B (DAT[+70]=0xA1)); `ARMY__05.DAT t4+70` (LE:1 948B (DAT[+70]=0xA1)) | `army__00-effects-1267` (`ported`) | `scripts/OriginalArmy00Effects.cs` | есть в `Scripts[0]` (`k=6`), но `Pure[0]` пуст |
| `ARMY__00` | `0x22` | 0×0 | `0x14CE` | 1 | `ARMY__05.DAT t3+70` (LE:1 948B (DAT[+70]=0xA2)) | `army__00-effects-1267` (`ported`) | `scripts/OriginalArmy00Effects.cs` | есть в `Scripts[0]` (`k=7`), но `Pure[0]` пуст |
| `ARMY__01` | `0x01` | 62×62 | `0x102D` | 6 | `ARMY__01.DAT t0+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__01.DAT t1+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__01.DAT t5+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__01.DAT t12+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); … (+2) | `army__01-script-102d` (`ported`) | `scripts/OriginalBuildingScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x01` | 62×62 | `0x2F4E` | 2 | `ARMY__03.WRK 0x2CBB→0x2CFB` (FS:19 (9727) через переход, BL=0x01); `ARMY__03.DAT t0+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__03.DAT t3+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__03.DAT t32+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)) | `army03-m2f4e-2f4e` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x02` | 62×62 | `0x2F75` | 2 | `ARMY__03.DAT t13+53..56` (LE:1 A5A1 (DAT[+53..56]=0x02)) | `army03-mblast-2f75` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x03` | 62×62 | `0x2FA7` | 2 | `ARMY__03.DAT t14+53..56` (LE:1 A5A1 (DAT[+53..56]=0x03)) | `army03-mblast-2f75` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x04` | 62×62 | `0x2FD9` | 2 | `ARMY__03.DAT t15+53..56` (LE:1 A5A1 (DAT[+53..56]=0x04)) | `army03-mblast-2f75` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x05` | 62×62 | `0x300B` | 3 | `ARMY__03.WRK 0x309B` (переход в тело 300B (jmp 0x3010)); `ARMY__03.WRK 0x3134` (переход в тело 300B (jmp 0x3010)); `ARMY__03.WRK 0x3155` (переход в тело 300B (jmp 0x3010)); `ARMY__03.WRK 0x3176` (переход в тело 300B (jmp 0x3010)); … (+2) | `army03-mspray-300b` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x06` | 62×62 | `0x307F` | 2 | `ARMY__03.DAT t17+53..56` (LE:1 A5A1 (DAT[+53..56]=0x06)) | `army03-mspray-300b` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x09` | 62×62 | `0x3118` | 2 | `ARMY__03.DAT t18+53..56` (LE:1 A5A1 (DAT[+53..56]=0x09)) | `army03-mspray2-3118` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x0A` | 62×62 | `0x3139` | 2 | `ARMY__03.DAT t19+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0A)) | `army03-mspray2-3118` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x0B` | 62×62 | `0x315A` | 2 | `ARMY__03.DAT t20+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0B)) | `army03-mspray2-3118` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x0C` | 62×62 | `0x317B` | 2 | `ARMY__03.DAT t21+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0C)) | `army03-mspray2-3118` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x0D` | 62×62 | `0x319C` | 2 | `ARMY__03.DAT t22+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0D)) | `army03-mclear-319c` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x0E` | 62×62 | `0x31D0` | 2 | `ARMY__03.DAT t23+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0E)) | `army03-mclear-319c` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x0F` | 50×48 | `0x31E7` | 6 | `ARMY__03.DAT t8+53..56` (LE:1 12DF9 (DAT[+53..56]=0x0F)) | `army03-m31e7-31e7` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__03` | `0x14` | 72×72 | `0x340F` | 4 | `ARMY__03.WRK 0x306F` (FS:19 (9727), BL=0x14) | `army03-m340f-340f` (`ported`) | `scripts/OriginalObjectScripts.cs` | нет в `Scripts`/`Pure` |
| `ARMY__04` | `0x00` | 128×128 | `0x00A0` | 0 | `ARMY__04.WRK 0x7E` (FS:19 (9727), BL=0x00) | `cx-c61-a0` (`ported`) | `scripts/OriginalVolcanoScript.cs` | нет в `Scripts`/`Pure` |
| `ARMY__04` | `0x01` | 75×75 | `0x00D3` | 4 | `ARMY__04.WRK 0x69` (FS:19 (9727), BL=0x01) | `cx-c61-d3` (`ported`) | `scripts/OriginalVolcanoScript.cs` | нет в `Scripts`/`Pure` |
| `ARMY__04` | `0x02` | 32×32 | `0x010A` | 0 | `ARMY__04.WRK 0x96` (FS:19 (9727), BL=0x02) | `cx-c61-10a` (`ported`) | `scripts/OriginalVolcanoScript.cs` | нет в `Scripts`/`Pure` |
| `ARMY__05` | `0x00` | 32×32 | `0x0313` | 6 | `ARMY__05.DAT t0+53..56` (LE:1 12DF9 (DAT[+53..56]=0x00)) | `army05-remains-313` (`ported`) | `scripts/OriginalFauna.cs` | нет в `Scripts`/`Pure` |

## 3. Типы с оговорками (в `Pure` или в отдельном пути `Skirmish*`)

### 3.1. Запрашиваемые типы, идущие отдельным путём вне `SkirmishEffects.Pure`

| Армия | Тип | WRK | Где обрабатывается в порте | Примечание |
|---|---|---|---|---|
| `ARMY__00` | `0x00` | `0x04F3` | `scripts/Skirmish.cs` (`OriginalCombatRules.StrikeEffect`) | ближний удар 4F3; результат 4/5 передаётся в Fx.Adopt |
| `ARMY__00` | `0x03` | `0x06C7` | `scripts/Skirmish.cs` (`Corpses / OriginalCorpseRules.CreateBlood`) | брызги крови 6C7 создаются в DeathWorld.Corpse (только для трупов ARMY__02:0x01) |
| `ARMY__00` | `0x06` | `0x0762` | `scripts/Skirmish.cs` (`OriginalCombatRules.CellHitEffect`) | удар рабочего по клетке 762; результат 4/5 передаётся в Fx.Adopt |
| `ARMY__00` | `0x18` | `0x1012` | `scripts/SkirmishRockfall.cs` (`OriginalObjectScripts.Fx1012`) | камни камнепада 1012 добавляются напрямую в Stones и шагаются в SkirmishRockfall |
| `ARMY__02` | `0x01` | `0x161D` | `scripts/Skirmish.cs` (`Corpses / OriginalCorpseRules`) | трупы юнитов ARMY__02 (161D) ведутся в отдельном списке Corpses |
| `ARMY__03` | `0x00` | `0x2E4C` | `scripts/SkirmishRufin.cs` (`MageFlashes / OriginalMageSpell`) | разряд мага 2E4C ведётся в отдельном списке MageFlashes |
| `ARMY__03` | `0x07` | `0x30A0` | `scripts/SkirmishContainers.cs` (`ContainerServices / MageFx30a0`) | остатки разбитого кувшина 30A0 кладутся напрямую в Stones |
| `ARMY__03` | `0x08` | `0x30D1` | `scripts/SkirmishRufin.cs` (`OriginalMageSpell.BlastStep`) | взрыв мага 30D1 вызывается напрямую из SkirmishRufin.SpellWorld |

### 3.2. Типы уже в `Pure`, но с оговоркой по вызывающей стороне

| Армия | Тип | WRK | Слот `Pure` | Оговорка |
|---|---|---|---|---|
| `ARMY__01` | `0x09` | `0x10ED` | `Pure[1] (k=0)` | в Pure, но DeathWorld.Corpse пропускает всё кроме A2:0x01 |
| `ARMY__01` | `0x17` | `0x11A2` | `Pure[1] (k=3)` | в Pure, но прямых запросов в LE:1/WRK/DAT не найдено |
| `ARMY__02` | `0x09` | `0x170C` | `Pure[2] (k=1)` | в Pure, но DeathWorld.Corpse пропускает всё кроме A2:0x01 |
| `ARMY__02` | `0x20` | `0x1A06` | `Pure[2] (k=8)` | в Pure, но DeathWorld.Corpse пропускает всё кроме A2:0x01 |

## 4. Полная таблица всех ненулевых типов эффектов `ARMY__00..05.DAT`

### `ARMY__00.DAT` (35 ненулевых типов)

| Тип | Размер | WRK | Режим | Статус | Путь в `SkirmishEffects` / `Skirmish*` | Источники запроса |
|---|---|---|---:|---|---|---|
| `0x00` | 2×2 | `0x04F3` | 1 | отдельный путь Skirmish* | `OriginalCombatRules.StrikeEffect` | `ARMY__01.DAT t0+70` (LE:1 948B (DAT[+70]=0x80)); `ARMY__01.DAT t5+70` (LE:1 948B (DAT[+70]=0x80)); `ARMY__01.DAT t7+70` (LE:1 948B (DAT[+70]=0x80)); `ARMY__02.DAT t0+70` (LE:1 948B (DAT[+70]=0x80)); … (+4) |
| `0x01` | 32×32 | `0x054A` | 0 | в пуле (отдельный Kind) | FootKind | `ARMY__01.DAT t7+A2` (LE:1 729A (DAT[+A2]=0x81)); `ARMY__02.DAT t21+A2` (LE:1 729A (DAT[+A2]=0x81)) |
| `0x02` | 32×32 | `0x0593` | 4 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__01.DAT t1+70` (LE:1 948B (DAT[+70]=0x82)); `ARMY__01.DAT t10+70` (LE:1 CAE1 (DAT[+70]=0x82)); `ARMY__02.DAT t1+70` (LE:1 948B (DAT[+70]=0x82)); `ARMY__02.DAT t13+70` (LE:1 CAE1 (DAT[+70]=0x82)) |
| `0x03` | 40×30 | `0x06C7` | 0 | отдельный путь Skirmish* | `Corpses / OriginalCorpseRules.CreateBlood` | `ARMY__01.WRK 0x10B3` (FS:19 (9727), BL=0x83); `ARMY__02.WRK 0x16A3` (FS:19 (9727), BL=0x83) |
| `0x04` | 32×32 | `0x06FE` | 0 | в пуле (отдельный Kind) | SparkKind/HardSparkKind | `ARMY__00.WRK 0x52B` (переход jmp 0x06FE); `ARMY__00.WRK 0x665` (переход je 0x06FE); `ARMY__00.WRK 0x7DC` (переход jmp 0x06FE); `ARMY__00.WRK 0x10E6` (переход jmp 0x06FE); … (+3) |
| `0x05` | 32×32 | `0x0735` | 4 | в пуле (отдельный Kind) | SparkKind/HardSparkKind | `ARMY__00.WRK 0x53F` (переход jmp 0x0735); `ARMY__00.WRK 0x66B` (переход jmp 0x0735); `ARMY__00.WRK 0x7D6` (переход jne 0x0735); `ARMY__00.WRK 0x7F5` (переход jmp 0x0735); … (+4) |
| `0x06` | 0×0 | `0x0762` | 1 | отдельный путь Skirmish* | `OriginalCombatRules.CellHitEffect` | `ARMY__01.DAT t15+70` (LE:1 948B (DAT[+70]=0x86)); `ARMY__02.DAT t10+70` (LE:1 948B (DAT[+70]=0x86)) |
| `0x07` | 32×32 | `0x07FE` | 4 | не в пуле (запрашивается) | не в пуле | `ARMY__00.WRK 0x67E` (переход je 0x07FE) |
| `0x08` | 10×10 | `0x085A` | 0 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__02.DAT t16+70` (LE:1 948B (DAT[+70]=0x88)) |
| `0x09` | 32×32 | `0x08DA` | 4 | в пуле (отдельный Kind) | FragmentKind | `ARMY__00.WRK 0xAA7` (FS:19 (9727), BL=0x09) |
| `0x0A` | 128×128 | `0x0986` | 0 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__00.WRK 0x8D5` (переход jmp 0x0986) |
| `0x0B` | 64×64 | `0x09D5` | 0 | в пуле (отдельный Kind) | StoneKind (MadeStones) | `ARMY__00.WRK 0xF8F` (переход je 0x09D5); `ARMY__01.WRK 0x493` (FS:99 (BE6F→9727), BL=0x8B); `ARMY__02.WRK 0x15DD` (FS:19 (9727), BL=0x8B); `ARMY__02.WRK 0x7E2` (FS:99 (BE6F→9727), BL=0x8B); … (+2) |
| `0x0C` | 128×128 | `0x0A44` | 0 | в пуле (отдельный Kind) | StoneKind (MadeStones) | `ARMY__00.WRK 0x139D` (переход jmp 0x0A44); `ARMY__01.DAT t10+4F` (LE:1 C9F7 (DAT[+4F]=0x8C)); `ARMY__01.DAT t11+4F` (LE:1 C9F7 (DAT[+4F]=0x8C)); `ARMY__01.DAT t21+4F` (LE:1 C9F7 (DAT[+4F]=0x8C)); … (+2) |
| `0x0D` | 128×128 | `0x0A6C` | 0 | в пуле (отдельный Kind) | StoneKind (MadeStones) | `ARMY__01.DAT t4+4F` (LE:1 C9F7 (DAT[+4F]=0x8D)); `ARMY__01.DAT t9+4F` (LE:1 C9F7 (DAT[+4F]=0x8D)); `ARMY__01.DAT t13+4F` (LE:1 C9F7 (DAT[+4F]=0x8D)); `ARMY__02.DAT t3+4F` (LE:1 C9F7 (DAT[+4F]=0x8D)); … (+5) |
| `0x0E` | 128×128 | `0x0AB4` | 0 | в пуле (отдельный Kind) | StoneKind (MadeStones) | `ARMY__01.DAT t2+4F` (LE:1 C9F7 (DAT[+4F]=0x8E)); `ARMY__01.DAT t3+4F` (LE:1 C9F7 (DAT[+4F]=0x8E)); `ARMY__01.DAT t6+4F` (LE:1 C9F7 (DAT[+4F]=0x8E)); `ARMY__01.DAT t14+4F` (LE:1 C9F7 (DAT[+4F]=0x8E)); … (+6) |
| `0x0F` | 32×32 | `0x0AEB` | 0 | не в пуле (запрашивается) | не в пуле | `ARMY__00.WRK 0x684` (переход jmp 0x0AEB) |
| `0x10` | 32×32 | `0x0B62` | 0 | в пуле (отдельный Kind) | FootKind | `ARMY__01.DAT t0+A2` (LE:1 729A (DAT[+A2]=0x90)); `ARMY__01.DAT t1+A2` (LE:1 729A (DAT[+A2]=0x90)); `ARMY__01.DAT t5+A2` (LE:1 729A (DAT[+A2]=0x90)); `ARMY__01.DAT t12+A2` (LE:1 729A (DAT[+A2]=0x90)); … (+13) |
| `0x11` | 32×32 | `0x0BAB` | 4 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__00.WRK 0x1365` (FS:19 (9727), BL=0x91); `ARMY__01.DAT t12+70` (LE:1 948B (DAT[+70]=0x91)); `ARMY__02.DAT t17+70` (LE:1 948B (DAT[+70]=0x91)) |
| `0x12` | 16×16 | `0x0C8A` | 4 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__00.WRK 0xBFA` (FS:19 (9727), BL=0x12) |
| `0x13` | 26×32 | `0x0CE3` | 0 | в пуле (отдельный Kind) | StoneKind (MadeStones) | `ARMY__00.WRK 0xEF5` (FS:19 (9727), BL=0x13); `ARMY__00.WRK 0xC80` (переход jmp 0x0CE3); `ARMY__03.WRK 0x2F25` (FS:19 (9727), BL=0x93); `ARMY__03.WRK 0x32E4` (FS:19 (9727), BL=0x93); … (+4) |
| `0x14` | 48×70 | `0x0CE3` | 0 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__00.WRK 0xC80` (переход jmp 0x0CE3); `ARMY__00.WRK 0xEFB` (рост огня CE3: inc [esi] (13h→14h→15h)) |
| `0x15` | 68×100 | `0x0CE3` | 0 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__00.WRK 0xC80` (переход jmp 0x0CE3); `ARMY__00.WRK 0xEFB` (рост огня CE3: inc [esi] (13h→14h→15h)) |
| `0x16` | 62×62 | `0x0FA4` | 4 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__00.WRK 0xE25` (FS:19 (9727), BL=0x16); `ARMY__00.WRK 0xC6B` (переход jne 0x0FA4) |
| `0x17` | 62×62 | `0x0FD1` | 0 | в пуле (отдельный Kind) | FootKind | `ARMY__02.DAT t16+A2` (LE:1 729A (DAT[+A2]=0x97)); `ARMY__02.DAT t26+A2` (LE:1 729A (DAT[+A2]=0x97)) |
| `0x18` | 16×16 | `0x1012` | 0 | отдельный путь Skirmish* | `OriginalObjectScripts.Fx1012` | `ARMY__03.WRK 0x1F4` (FS:19 (9727), BL=0x98); `ARMY__03.WRK 0x34C` (FS:19 (9727), BL=0x98) |
| `0x19` | 0×0 | `0x10B3` | 1 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t8+70` (LE:1 948B (DAT[+70]=0x99)); `ARMY__05.DAT t0+70` (LE:1 948B (DAT[+70]=0x99)) |
| `0x1A` | 0×0 | `0x1105` | 1 | не в пуле (запрашивается) | не в пуле | `LE:1 0x120D8` (call 9727 (BL=0x9A)); `ARMY__00.WRK 0x1185` (FS:19 (9727), BL=0x9A) |
| `0x1B` | 0×0 | `0x1267` | 1 | не в пуле (не запрашивается) | не в пуле | — |
| `0x1C` | 0×0 | `0x129D` | 1 | не в пуле (запрашивается) | не в пуле | `ARMY__01.DAT t19+70` (LE:1 948B (DAT[+70]=0x9C)) |
| `0x1D` | 62×62 | `0x12EC` | 4 | в пуле (отдельный Kind) | StoneKind (StepStone) | `ARMY__02.DAT t26+70` (LE:1 948B (DAT[+70]=0x9D)) |
| `0x1E` | 72×72 | `0x13A3` | 4 | не в пуле (запрашивается) | не в пуле | `LE:1 0x1228C` (call 9727 (BL=0x9E)) |
| `0x1F` | 72×72 | `0x13F9` | 4 | не в пуле (запрашивается) | не в пуле | `LE:1 0x122CC` (call 9727 (BL=0x9F)) |
| `0x20` | 72×72 | `0x143D` | 4 | не в пуле (запрашивается) | не в пуле | `LE:1 0x1230C` (call 9727 (BL=0xA0)) |
| `0x21` | 0×0 | `0x1481` | 1 | не в пуле (запрашивается) | не в пуле | `ARMY__05.DAT t2+70` (LE:1 948B (DAT[+70]=0xA1)); `ARMY__05.DAT t4+70` (LE:1 948B (DAT[+70]=0xA1)) |
| `0x22` | 0×0 | `0x14CE` | 1 | не в пуле (запрашивается) | не в пуле | `ARMY__05.DAT t3+70` (LE:1 948B (DAT[+70]=0xA2)) |

### `ARMY__01.DAT` (12 ненулевых типов)

| Тип | Размер | WRK | Режим | Статус | Путь в `SkirmishEffects` / `Skirmish*` | Источники запроса |
|---|---|---|---:|---|---|---|
| `0x01` | 62×62 | `0x102D` | 6 | не в пуле (запрашивается) | не в пуле | `ARMY__01.DAT t0+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__01.DAT t1+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__01.DAT t5+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__01.DAT t12+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); … (+2) |
| `0x09` | 62×62 | `0x10ED` | 6 | в Pure | Pure[1] (k=0) | `ARMY__01.DAT t7+53..56` (LE:1 A5A1 (DAT[+53..56]=0x09)) |
| `0x0A` | 7×70 | `0x114C` | 0 | в Pure | Pure[1] (k=1) | `ARMY__01.WRK 0x825` (FS:19 (9727), BL=0x0A); `ARMY__01.WRK 0x834` (FS:19 (9727), BL=0x0A) |
| `0x16` | 128×127 | `0x117B` | 6 | в Pure | Pure[1] (k=2) | `ARMY__01.DAT t2+50` (LE:1 CA3B (DAT[+50]=0x16)); `ARMY__01.DAT t18+50` (LE:1 CA3B (DAT[+50]=0x16)) |
| `0x17` | 128×110 | `0x11A2` | 6 | в Pure | Pure[1] (k=3) | — |
| `0x18` | 128×95 | `0x11AC` | 6 | в Pure | Pure[1] (k=4) | `ARMY__01.DAT t3+50` (LE:1 CA3B (DAT[+50]=0x18)); `ARMY__01.DAT t4+50` (LE:1 CA3B (DAT[+50]=0x18)); `ARMY__01.DAT t6+50` (LE:1 CA3B (DAT[+50]=0x18)); `ARMY__01.DAT t13+50` (LE:1 CA3B (DAT[+50]=0x18)); … (+1) |
| `0x19` | 48×62 | `0x11B6` | 6 | в Pure | Pure[1] (k=5) | `ARMY__01.DAT t8+50` (LE:1 CA3B (DAT[+50]=0x19)) |
| `0x1A` | 64×95 | `0x11C0` | 6 | в Pure | Pure[1] (k=6) | `ARMY__01.DAT t10+50` (LE:1 CA3B (DAT[+50]=0x1A)) |
| `0x1B` | 62×62 | `0x11CA` | 0 | в Pure | Pure[1] (k=7) | `ARMY__01.WRK 0xC12` (FS:19 (9727), BL=0x1B) |
| `0x1C` | 62×62 | `0x120E` | 0 | в Pure | Pure[1] (k=8) | `ARMY__01.WRK 0xCD9` (FS:19 (9727), BL=0x1C) |
| `0x1D` | 49×49 | `0x1258` | 6 | в Pure | Pure[1] (k=9) | `ARMY__01.WRK 0x1E0` (FS:19 (9727), BL=0x1D); `ARMY__01.WRK 0x2F5` (FS:19 (9727), BL=0x1D); `ARMY__01.WRK 0x307` (FS:19 (9727), BL=0x1D); `ARMY__01.WRK 0x762` (FS:19 (9727), BL=0x1D); … (+2) |
| `0x1E` | 32×32 | `0x12E5` | 6 | в Pure | Pure[1] (k=10) | `ARMY__01.WRK 0x12DF` (переход jmp 0x12E5) |

### `ARMY__02.DAT` (18 ненулевых типов)

| Тип | Размер | WRK | Режим | Статус | Путь в `SkirmishEffects` / `Skirmish*` | Источники запроса |
|---|---|---|---:|---|---|---|
| `0x01` | 62×62 | `0x161D` | 6 | отдельный путь Skirmish* | `Corpses / OriginalCorpseRules` | `ARMY__02.DAT t0+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__02.DAT t1+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__02.DAT t10+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__02.DAT t17+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); … (+2) |
| `0x07` | 7×70 | `0x16DD` | 0 | в Pure | Pure[2] (k=0) | `ARMY__02.WRK 0xE0A` (FS:19 (9727), BL=0x07); `ARMY__02.WRK 0xE19` (FS:19 (9727), BL=0x07) |
| `0x09` | 62×62 | `0x170C` | 2 | в Pure | Pure[2] (k=1) | `ARMY__02.DAT t16+53..56` (LE:1 A5A1 (DAT[+53..56]=0x09)); `ARMY__02.DAT t26+53..56` (LE:1 A5A1 (DAT[+53..56]=0x09)) |
| `0x16` | 128×128 | `0x1775` | 0 | в Pure | Pure[2] (k=2) | `ARMY__02.WRK 0xFF5` (FS:19 (9727), BL=0x16); `ARMY__02.WRK 0x14D1` (FS:19 (9727), BL=0x16) |
| `0x17` | 32×32 | `0x1795` | 4 | в Pure | Pure[2] (k=3) | `ARMY__02.WRK 0x1007` (FS:19 (9727), BL=0x17) |
| `0x18` | 32×32 | `0x1828` | 4 | в Pure | Pure[2] (k=4) | `ARMY__02.WRK 0x1019` (FS:19 (9727), BL=0x18); `ARMY__02.WRK 0x14EF` (FS:19 (9727), BL=0x18) |
| `0x1A` | 62×62 | `0x18B8` | 0 | в Pure | Pure[2] (k=5) | `ARMY__02.WRK 0x9E3` (FS:19 (9727), BL=0x1A) |
| `0x1C` | 49×49 | `0x18FC` | 6 | в Pure | Pure[2] (k=6) | `ARMY__02.WRK 0x1E6` (FS:19 (9727), BL=0x1C); `ARMY__02.WRK 0x307` (FS:19 (9727), BL=0x1C); `ARMY__02.WRK 0x66E` (FS:19 (9727), BL=0x1C); `ARMY__02.WRK 0xD47` (FS:19 (9727), BL=0x1C); … (+1) |
| `0x1D` | 32×32 | `0x1989` | 6 | в Pure | Pure[2] (k=7) | `ARMY__02.WRK 0x1983` (переход jmp 0x1989) |
| `0x20` | 62×62 | `0x1A06` | 6 | в Pure | Pure[2] (k=8) | `ARMY__02.DAT t21+53..56` (LE:1 A5A1 (DAT[+53..56]=0x20)) |
| `0x21` | 128×95 | `0x1A65` | 6 | в Pure | Pure[2] (k=9) | `ARMY__02.DAT t3+50` (LE:1 CA3B (DAT[+50]=0x21)); `ARMY__02.DAT t4+50` (LE:1 CA3B (DAT[+50]=0x21)); `ARMY__02.DAT t9+50` (LE:1 CA3B (DAT[+50]=0x21)); `ARMY__02.DAT t12+50` (LE:1 CA3B (DAT[+50]=0x21)); … (+1) |
| `0x22` | 128×127 | `0x1A8C` | 6 | в Pure | Pure[2] (k=10) | `ARMY__02.DAT t2+50` (LE:1 CA3B (DAT[+50]=0x22)) |
| `0x23` | 48×62 | `0x1A96` | 6 | в Pure | Pure[2] (k=11) | `ARMY__02.DAT t5+50` (LE:1 CA3B (DAT[+50]=0x23)) |
| `0x24` | 96×95 | `0x1AA0` | 6 | в Pure | Pure[2] (k=12) | `ARMY__02.DAT t6+50` (LE:1 CA3B (DAT[+50]=0x24)) |
| `0x25` | 64×95 | `0x1AAA` | 6 | в Pure | Pure[2] (k=13) | `ARMY__02.DAT t13+50` (LE:1 CA3B (DAT[+50]=0x25)) |
| `0x26` | 62×62 | `0x1AC8` | 0 | в Pure | Pure[2] (k=16) | `ARMY__02.WRK 0xAC4` (FS:19 (9727), BL=0x26) |
| `0x27` | 128×126 | `0x1AB4` | 6 | в Pure | Pure[2] (k=14) | `ARMY__02.DAT t22+50` (LE:1 CA3B (DAT[+50]=0x27)); `ARMY__02.DAT t24+50` (LE:1 CA3B (DAT[+50]=0x27)) |
| `0x28` | 96×120 | `0x1ABE` | 6 | в Pure | Pure[2] (k=15) | `ARMY__02.DAT t23+50` (LE:1 CA3B (DAT[+50]=0x28)) |

### `ARMY__03.DAT` (21 ненулевых типов)

| Тип | Размер | WRK | Режим | Статус | Путь в `SkirmishEffects` / `Skirmish*` | Источники запроса |
|---|---|---|---:|---|---|---|
| `0x00` | 72×72 | `0x2E4C` | 4 | отдельный путь Skirmish* | `MageFlashes / OriginalMageSpell` | `ARMY__03.DAT t0+70` (LE:1 948B (DAT[+70]=0x00)); `ARMY__03.DAT t3+70` (LE:1 948B (DAT[+70]=0x00)); `ARMY__03.DAT t13+70` (LE:1 948B (DAT[+70]=0x00)); `ARMY__03.DAT t14+70` (LE:1 948B (DAT[+70]=0x00)); … (+12) |
| `0x01` | 62×62 | `0x2F4E` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.WRK 0x2CBB→0x2CFB` (FS:19 (9727) через переход, BL=0x01); `ARMY__03.DAT t0+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__03.DAT t3+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)); `ARMY__03.DAT t32+53..56` (LE:1 A5A1 (DAT[+53..56]=0x01)) |
| `0x02` | 62×62 | `0x2F75` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t13+53..56` (LE:1 A5A1 (DAT[+53..56]=0x02)) |
| `0x03` | 62×62 | `0x2FA7` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t14+53..56` (LE:1 A5A1 (DAT[+53..56]=0x03)) |
| `0x04` | 62×62 | `0x2FD9` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t15+53..56` (LE:1 A5A1 (DAT[+53..56]=0x04)) |
| `0x05` | 62×62 | `0x300B` | 3 | не в пуле (запрашивается) | не в пуле | `ARMY__03.WRK 0x309B` (переход в тело 300B (jmp 0x3010)); `ARMY__03.WRK 0x3134` (переход в тело 300B (jmp 0x3010)); `ARMY__03.WRK 0x3155` (переход в тело 300B (jmp 0x3010)); `ARMY__03.WRK 0x3176` (переход в тело 300B (jmp 0x3010)); … (+2) |
| `0x06` | 62×62 | `0x307F` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t17+53..56` (LE:1 A5A1 (DAT[+53..56]=0x06)) |
| `0x07` | 32×32 | `0x30A0` | 0 | отдельный путь Skirmish* | `ContainerServices / MageFx30a0` | `ARMY__03.WRK 0x17C` (FS:19 (9727), BL=0x07); `ARMY__03.WRK 0x2CFB` (FS:19 (9727), BL=0x07) |
| `0x08` | 0×0 | `0x30D1` | 1 | отдельный путь Skirmish* | `OriginalMageSpell.BlastStep` | `ARMY__03.WRK 0x2ED3→0x2F25` (FS:19 (9727) через переход, BL=0x08) |
| `0x09` | 62×62 | `0x3118` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t18+53..56` (LE:1 A5A1 (DAT[+53..56]=0x09)) |
| `0x0A` | 62×62 | `0x3139` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t19+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0A)) |
| `0x0B` | 62×62 | `0x315A` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t20+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0B)) |
| `0x0C` | 62×62 | `0x317B` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t21+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0C)) |
| `0x0D` | 62×62 | `0x319C` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t22+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0D)) |
| `0x0E` | 62×62 | `0x31D0` | 2 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t23+53..56` (LE:1 A5A1 (DAT[+53..56]=0x0E)) |
| `0x0F` | 50×48 | `0x31E7` | 6 | не в пуле (запрашивается) | не в пуле | `ARMY__03.DAT t8+53..56` (LE:1 12DF9 (DAT[+53..56]=0x0F)) |
| `0x10` | 171×157 | `0x324C` | 4 | в Pure | Pure[3] (k=0) | `ARMY__03.WRK 0x2900` (FS:19 (9727), BL=0x10) |
| `0x11` | 200×230 | `0x333A` | 0 | в Pure | Pure[3] (k=1) | `ARMY__03.WRK 0x29E0` (FS:19 (9727), BL=0x11) |
| `0x12` | 32×32 | `0x336E` | 0 | в Pure | Pure[3] (k=2) | `ARMY__03.WRK 0x32B6` (FS:19 (9727), BL=0x12) |
| `0x13` | 115×165 | `0x33E0` | 4 | в Pure | Pure[3] (k=3) | `ARMY__03.WRK 0x3307` (смена типа [edi]=0x13) |
| `0x14` | 72×72 | `0x340F` | 4 | не в пуле (запрашивается) | не в пуле | `ARMY__03.WRK 0x306F` (FS:19 (9727), BL=0x14) |

### `ARMY__04.DAT` (3 ненулевых типов)

| Тип | Размер | WRK | Режим | Статус | Путь в `SkirmishEffects` / `Skirmish*` | Источники запроса |
|---|---|---|---:|---|---|---|
| `0x00` | 128×128 | `0x00A0` | 0 | не в пуле (запрашивается) | не в пуле | `ARMY__04.WRK 0x7E` (FS:19 (9727), BL=0x00) |
| `0x01` | 75×75 | `0x00D3` | 4 | не в пуле (запрашивается) | не в пуле | `ARMY__04.WRK 0x69` (FS:19 (9727), BL=0x01) |
| `0x02` | 32×32 | `0x010A` | 0 | не в пуле (запрашивается) | не в пуле | `ARMY__04.WRK 0x96` (FS:19 (9727), BL=0x02) |

### `ARMY__05.DAT` (1 ненулевых типов)

| Тип | Размер | WRK | Режим | Статус | Путь в `SkirmishEffects` / `Skirmish*` | Источники запроса |
|---|---|---|---:|---|---|---|
| `0x00` | 32×32 | `0x0313` | 6 | не в пуле (запрашивается) | не в пуле | `ARMY__05.DAT t0+53..56` (LE:1 12DF9 (DAT[+53..56]=0x00)) |

## 5. Команды воспроизведения

```bash
python3 tools/effect_pool_pure_audit.py --game /tmp/game/Program_Executable_Files --write
python3 tools/effect_pool_pure_audit.py --check
python3 -m unittest tests/test_effect_pool_pure.py
```

## Что сделать Claude

1. **Подключить уже перенесённые `OriginalArmy00Effects` (типы `0x1C`, `0x1E`, `0x1F`, `0x20`, `0x21`, `0x22`) в пул:**
   - Файл: [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs), методы `Kind` и `RunScript` (`Pure[0]`).
   - Точное изменение: убрать ранний `return _types.Script(0, type) switch { ..., _ => -1 }` для типов из `Scripts[0]`, заполнить `Pure[0]` нужными индексами `k` (`1, 3, 4, 5, 6, 7`; `k=2` `0x12EC` уже в `StoneTypes`, `k=0` `0x1267` не имеет вызовов в бинаре) и в `RunScript` (`case 0`) вызвать `OriginalArmy00Effects.Run(_world, r, ah, k, parent, parentRel, ebx)`.
   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` и новый unit-тест в `tests/` на создание/шаг `ARMY__00` типов `0x1C/0x1E..0x22` через `Fx.Request`/`Fx.Update`.
2. **Починить проброс трупов в `DeathWorld.Corpse` (`ARMY__01:0x01/0x09`, `ARMY__02:0x09/0x20`, `ARMY__03:0x01..0x06/0x09..0x0F`, `ARMY__05:0x00`):**
   - Файл: [`scripts/Skirmish.cs`](../scripts/Skirmish.cs), метод `DeathWorld.Corpse`, и [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) (`Scripts[1]`, `Scripts[3]`, `Pure`).
   - Точное изменение: в `DeathWorld.Corpse` не отбрасывать `army != 2 || code != OriginalCorpseRules.Corpse` — для типов, которые уже есть в `Pure` (`ARMY__01:0x09`, `ARMY__02:0x09`, `ARMY__02:0x20`), сразу вызывать `battle.Fx.Create(army, code, 0, x, y, actor.Record, actor.Id)`; добавить `ARMY__01:0x01` (`0x102D`, `OriginalBuildingScripts`) и `ARMY__03:0x01..0x06, 0x09..0x0F, 0x14` (`OriginalObjectScripts`) в `Scripts`/`Pure` (или единый путь через пул).
   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` + проверка гибели всадника орды (`ARMY__01:7`), осадной машины/всадника (`ARMY__02:16/21/26`) и магов (`ARMY__03:0/13..23`).
3. **Отскок и застревание стрелы (`ARMY__00:0x07` `0x07FE` и `0x0F` `0x0AEB`):**
   - Файл: [`scripts/Skirmish.cs`](../scripts/Skirmish.cs), метод `StepArrow`, и [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs).
   - Точное изменение: не отбрасывать третий элемент кортежа `OriginalArrowRules.Step(...)`, а при переходе в `7FE`/`AEB` оставлять запись в пуле и шагать `OriginalObjectScripts.Fx7fe`/`FxAeb` (и при `Spark`/`HardSpark` передавать запись в `AddSpark` вместо адаптерного `BattleEffect`).
   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` + промах/отскок стрелы лучника.
4. **Расширить `OriginalEffectTypes` и `SkirmishEffects.Kind` на армии 4 и 5 (`ARMY__04:0x00..0x02`, `ARMY__05:0x00`):**
   - Файлы: [`tools/extract_effect_types.py`](../tools/extract_effect_types.py), [`scripts/OriginalEffectTypes.cs`](../scripts/OriginalEffectTypes.cs), [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs).
   - Точное изменение: извлечь таблицы эффектов `ARMY__04.DAT` (вулкан: `0x00A0/0x00D3/0x010A`, `OriginalVolcanoScript`) и `ARMY__05.DAT` (останки фауны: `0x0313`, `OriginalFauna`), поднять предел армий с `3` до `5` и подключить их в `Scripts`/`Pure`.
   - Чем проверить: `python3 tools/effect_pool_pure_audit.py --check`, `python3 -m unittest tests/test_effect_pool_pure.py` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.
5. **Очарование/блуждание (`ARMY__00:0x1A` `0x1105`) и `ARMY__03:0x14` (`0x340F`):**
   - Файл: [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs).
   - Точное изменение: подключить `OriginalObjectScripts.Fx1105` (вызывается из обработчика предмета `LE:1 120D8` и `ARMY__00.WRK 1185`) и `OriginalObjectScripts.MageFx340f` (вызывается из `ARMY__03.WRK 306F` при смерти мага `300B`).
   - Чем проверить: `python3 tools/effect_pool_pure_audit.py --check` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.
