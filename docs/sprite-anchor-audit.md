# Аудит якорей рисования: порт против оригинала (G5 / G35)

Отчёт сгенерирован автоматически командой `python3 tools/sprite_anchor_audit.py --write`.
Формулы порта извлекаются **напрямую из кода** [SkirmishMain.cs](../scripts/SkirmishMain.cs) (`OriginalAnchor`, `DrawActor`, `DrawBody`, `DrawFlag`, `DrawEffectSprite`) и [OriginalFootsteps.cs](../scripts/OriginalFootsteps.cs) (`Anchor`). Эталон: [OriginalSpriteRenderer.cs](../scripts/OriginalSpriteRenderer.cs), [sprite-renderer.md](sprite-renderer.md), `NORWIND.LE1.asm` (`1D227..1D5C6`), [templates.json](../assets/imported/templates.json), 7-байтовые таблицы типов эффектов [original_effect_types.json](../data/original_effect_types.json) (`ARMY__00..03.DAT`) и 12 сценариев импортированных карт.

## 1. Итог после перевода объектов на `1D3A4` (PR #940, G35)

- **Объекты (`DrawActor` → `OriginalAnchor`):** ``left = X - (W >> 1)`, `top = Y - OBE[+0C] - (H >> 1)` (`OriginalAnchor`, `DrawActor`)`.
  - Проверено пар `(армия, шаблон)` в сценариях 12 карт: **79** (видимых: **70**, скрытых `DAT[40] & 80000h`: 9).
  - Видимых объектов с расхождением (`ΔX ≠ 0` или `ΔY ≠ 0`): **0** из 70 (**все 70/70 совпадают с `1D3A4`, `Δ = 0`**; в том числе ворота `ARMY__02:14` и `ARMY__01:11`, птицы/вороны с `OBE[+0C]`, здания, декорации `ARMY__03` и дракон).
  - Видимых шаблонов с ненулевым `OBE[+0C]` (`Z`) в стартовых сценариях: **1** (`ARMY__02.DAT:14` Z=[10]) — теперь `OriginalAnchor` вычитает `actor.Record[0x0c]` для всех объектов.
- **Эффекты в `DrawBody` и `DrawFlag` (входные данные для следующего среза Claude):** разобрано **44** строк (типов пула эффектов, ям и адаптеров).
  - С расхождением от `1D3A4` (`ΔX ≠ 0` или `ΔY ≠ 0` при типичном `FX[+11]`): **26**.
  - С точным совпадением (`Δ = 0` при целых `Z`): **18**.

## 2. Ключевой вывод по полям DAT/SPR и `FX[+11]` (доказательство из x86)

- **Объекты (`LE:1 1D4EA..1D52D`, `1D3A4`):** `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - OBE[+0C] - (H >> 1)`, где `W = DAT[+01]`, `H = DAT[+02]`. Отдельного поля anchor offset в `DAT`/`SPR` нет; `DAT[+03/+04]` в `1D3A4` не читаются.
- **Эффекты пула (`LE:1 1D403..1D428` в `1D3A4` и `1D59C..1D5C6` в `1D53F`):**
  - `X = dword [FX + 07h]`, `Y = dword [FX + 0Ch]`, `Z = byte [FX + 11h]` (целый старший байт 8.8-высоты `+10h..+11h`);
  - `W = byte [EFF_TYPE + 00h]`, `H = byte [EFF_TYPE + 01h]` из 7-байтовой таблицы типов эффектов в `ARMY__0n.DAT`;
  - `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - (H >> 1) - FX[+11h]`.
- **Как задаётся `FX[+11]` в оригинале:** `9727` (`LE:1 9772`) всегда обнуляет `FX[+11] = 0` до вызова `AH=0`. Далее:
  - **Летящие снаряды и осколки (`0x02, 0x08, 0x09, 0x11, 0x18, 0x1D`, `ARMY__03:0x12`, искры флагов):** стартуют с `0` (смещение ствола `DAT[+60]` уже добавлено к `X/Y` в `9467`/`CAC4`), затем `D6E6` ведёт параболу в `u16(+10h)` (`0 → пик → 0`).
  - **Взрыв катапульты (`ARMY__00:0x0A`, 128×128):** `WRK 099C` (`OriginalCatapultRules.Explode`) явно ставит `FX[+11] = 0x20` (`32 px`).
  - **Пламя (`ARMY__00:0x13/0x14/0x15`):** `WRK 0D01` (`OriginalBurnRules.Ignite`) ставит `FX[+11] = 5` (плюс `rise` на здании), рост `0x13 → 0x14 → 0x15` добавляет `+10` / `+20` (`5 / 15 / 25` + `rise`) — поэтому ручные сдвиги порта `-8 / -19 / -34` удваивают подъём!
  - **Пыль постройки ворот (`ARMY__02:0x07`, `ARMY__01:0x0A`, 7×70):** `WRK 16F4` / `1163` явно ставит `FX[+11] = 0x18` (`24 px`)! Из-за того, что `DrawBody` игнорирует `FX[+11]` и рисует по `H - 16 = 54`, реальная ошибка при `Z = 24` составляет **`+5 px`** (`-54` против `-(35+24) = -59`), а не `-19 px`!
  - **Руины (`Battle.Ruins` / `Battle.PoolRuins`):** `FX[+11] = 0`, но порт всё ещё рисует их через `StructureBottom` (`DAT[4]*16 + 16`), тогда как сами здания уже переведены на `OriginalAnchor` — при разрушении заборы (`+1 px`), конюшни/церкви (`+1 px`) и мельницы (`+4 px`) подпрыгивают вниз.

## 3. Эффекты в `DrawBody` и `DrawFlag`: `W×H` (7-байтовая таблица `DAT`), `FX[+11]` и сдвиг порта

Знак разницы: `Δ = координата_порта − координата_оригинала` при типичном `FX[+11]` (отрицательный `ΔY` — порт рисует **выше** оригинала).

| Эффект | Тип пула / объекта | `W×H` (`DAT`) | `mode` | WRK | Типичный `FX[+11]` | Формула порта (из кода) | `ΔX` | `ΔY` (при тип. `Z`) | Место в `SkirmishMain.cs` | Пояснение |
| --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | --- |
| Искры удара (мягкие) | `ARMY__00.EFF:0x04` | 32×32 | 0 | `0x06FE` | 0 (9727, не меняется) | `X - W/2f`, `Y - H/2f` | 0 | 0 | DrawBody (`Battle.Sparks`) | Игнорирует `FX[+11]` (у искр всегда 0) |
| Искры удара (твёрдые) | `ARMY__00.EFF:0x05` | 32×32 | 4 | `0x0735` | 0 (9727, не меняется) | `X - W/2f`, `Y - H/2f` | 0 | 0 | DrawBody (`Battle.Sparks`) | Игнорирует `FX[+11]` (у искр всегда 0) |
| Пыль сброса груза | `ARMY__02.EFF:0x1A` | 62×62 | 0 | `0x18B8` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - 16)` | 0 | -15 | DrawBody (`Battle.PoolEffects(2, 0x1a, 7)`) | Игнорирует `FX[+11]` (у 0x1A = 0); формула «от ног» |
| Пыль постройки ворот (ARMY__02) | `ARMY__02.EFF:0x07` | 7×70 | 0 | `0x16DD` | 24 (`0x18`, WRK `16F4`: `mov [edi+11h], 0x18`) | `X - W/2f`, `Y - (H - 16)` | -0.5 | +5 | DrawBody (`Battle.PoolEffects(2, 0x1a, 7)`) | Игнорирует `FX[+11]=24`: `-(70-16)=-54` против `-(35+24)=-59` → **+5 px** (при Z=0 было бы -19 px!) |
| След шага (пехота) | `ARMY__00.EFF:0x01` | 32×32 | 0 | `0x054A` | 0 (9727, не меняется) | `X - W/2`, `Y - H/2 - FX[+11]` (int, `OriginalFootsteps.Anchor`) | 0 | 0 | DrawBody (`OriginalFootsteps.Anchor`) | Точно совпадает с `1D3A4` |
| След шага (лошадь) | `ARMY__00.EFF:0x10` | 32×32 | 0 | `0x0B62` | 0 (9727, не меняется) | `X - W/2`, `Y - H/2 - FX[+11]` (int, `OriginalFootsteps.Anchor`) | 0 | 0 | DrawBody (`OriginalFootsteps.Anchor`) | Точно совпадает с `1D3A4` |
| След (крупный) | `ARMY__00.EFF:0x17` | 62×62 | 0 | `0x0FD1` | 0 (9727, не меняется) | `X - W/2`, `Y - H/2 - FX[+11]` (int, `OriginalFootsteps.Anchor`) | 0 | 0 | DrawBody (`OriginalFootsteps.Anchor`) | Точно совпадает с `1D3A4` |
| Флаг здания (ARMY__02) | `ARMY__02.EFF:0x1C` | 49×49 | 6 | `0x18FC` | 0 (9727) | `X - W/2f`, `Y - H/2f - flag[0x11]` | -0.5 | -0.5 | DrawFlag | Высота `flag[0x11]` совпадает; для `49×49` float `/2f` даёт `-0.5 px` |
| Искра/обломок флага (ARMY__02) | `ARMY__02.EFF:0x1D` | 32×32 | 6 | `0x1989` | 0..~25 (дуга `D6E6`, 0 на земле) | `X - W/2f`, `Y - H/2f - flag[0x11]` | 0 | 0 | DrawFlag | Высота `flag[0x11]` совпадает; для `49×49` float `/2f` даёт `-0.5 px` |
| Флаг здания орды (ARMY__01) | `ARMY__01.EFF:0x1D` | 49×49 | 6 | `0x1258` | 0 (9727) | `X - W/2f`, `Y - H/2f - flag[0x11]` | -0.5 | -0.5 | DrawFlag | Высота `flag[0x11]` совпадает; для `49×49` float `/2f` даёт `-0.5 px` |
| Искра/обломок флага орды (ARMY__01) | `ARMY__01.EFF:0x1E` | 32×32 | 6 | `0x12E5` | 0..~25 (дуга `D6E6`, 0 на земле) | `X - W/2f`, `Y - H/2f - flag[0x11]` | 0 | 0 | DrawFlag | Высота `flag[0x11]` совпадает; для `49×49` float `/2f` даёт `-0.5 px` |
| Труп юнита (ARMY__02) | `ARMY__02.EFF:0x01` | 62×62 | 6 | `0x161D` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - 16)` | 0 | -15 | DrawBody (`Battle.Corpses`, `corpse[1] == 2`) | Игнорирует `FX[+11]` (0); сдвиг «от ног» `-15 px` |
| Пятно крови | `ARMY__00.EFF:0x03` | 40×30 | 0 | `0x06C7` | 0 (9727, не меняется) | `X - W/2f`, `Y - H/2f` | 0 | 0 | DrawBody (`Battle.Corpses`, `corpse[1] != 2`) | Игнорирует `FX[+11]` (0); чётные 40×30 → `Δ = 0` |
| Стрелы (`Arrows`) | `ARMY__00.EFF:0x02` | 32×32 | 4 | `0x0593` | 0 на старте/финише, дуга `D6E6`: `0..~16..40` px (пример `Z=16`) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Arrows` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` + дробь `-FX[+10]/256` (`< 1 px`); `9467` уже прибавляет смещение ствола `DAT[+60]` к `X/Y` |
| Камень катапульты | `ARMY__00.EFF:0x08` | 10×10 | 0 | `0x085A` | дуга `D6E6`: `0..~100` px (пример `Z=32`) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Взрыв камня катапульты | `ARMY__00.EFF:0x0A` | 128×128 | 0 | `0x0986` | `32` (`0x20`, WRK `099C`: `mov [edi+11h], 0x20`) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Столб дыма | `ARMY__00.EFF:0x0B` | 64×64 | 0 | `0x09D5` | наследует `+11` огня (`5..35`) + подъём `+33 px` (пример `Z=20`) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Большой взрыв (баллиста/здание) | `ARMY__00.EFF:0x0C` | 128×128 | 0 | `0x0A44` | `0` (9727 / после посадки болта) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Взрыв здания с обломками (`0x0D`) | `ARMY__00.EFF:0x0D` | 128×128 | 0 | `0x0A6C` | `0` (9727) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Взрыв здания с обломками (`0x0E`) | `ARMY__00.EFF:0x0E` | 128×128 | 0 | `0x0AB4` | `0` (9727) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Огненный снаряд | `ARMY__00.EFF:0x11` | 32×32 | 4 | `0x0BAB` | дуга `D6E6`: `0..~30` px (пример `Z=16`) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Дымовой шлейф огн. снаряда | `ARMY__00.EFF:0x12` | 16×16 | 4 | `0x0C8A` | 0 → `+12 px` (`CA7`: `+20=0x1F4`, пример `Z=6`) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Болт баллисты | `ARMY__00.EFF:0x1D` | 62×62 | 4 | `0x12EC` | дуга `D6E6`: `0..~60` px (пример `Z=20`) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -16` | 0 | -16 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Лишний сдвиг `-16 px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`) |
| Пламя малое | `ARMY__00.EFF:0x13` | 26×32 | 0 | `0x0CE3` | 5 (юнит/лес) или `5 + rise` (здание, до ~50) | `X - W/2f`, `Y - H/2f - u16(+10)/256f -8` | 0 | -8 | DrawBody (`Battle.Stones` flames → `DrawEffectSprite`) | Лишний сдвиг `-8 px` поверх `FX[+11]` (оригинал уже хранит высоту пламени 5/15/25+rise в `FX[+11]`!) |
| Пламя среднее | `ARMY__00.EFF:0x14` | 48×70 | 0 | `0x0CE3` | `+10` от малого: 15 (юнит/лес) или `15 + rise` | `X - W/2f`, `Y - H/2f - u16(+10)/256f -19` | 0 | -19 | DrawBody (`Battle.Stones` flames → `DrawEffectSprite`) | Лишний сдвиг `-19 px` поверх `FX[+11]` (оригинал уже хранит высоту пламени 5/15/25+rise в `FX[+11]`!) |
| Пламя большое | `ARMY__00.EFF:0x15` | 68×100 | 0 | `0x0CE3` | `+20` от малого: 25 (юнит/лес) или `25 + rise` | `X - W/2f`, `Y - H/2f - u16(+10)/256f -34` | 0 | -34 | DrawBody (`Battle.Stones` flames → `DrawEffectSprite`) | Лишний сдвиг `-34 px` поверх `FX[+11]` (оригинал уже хранит высоту пламени 5/15/25+rise в `FX[+11]`!) |
| Обломки/доски (`Fragments`) | `ARMY__00.EFF:0x09` | 32×32 | 4 | `0x08DA` | дуга `D6E6`: `0..~25` px (0 на земле) | `X - W/2f`, `Y - H/2f - u16(+10)/256f` | 0 | 0 | DrawBody (`Battle.Fragments` → `DrawEffectSprite`) | Совпадает по центру; субпиксельная дробь `-FX[+10]/256` (`< 1 px`) |
| Камни камнепада (`Rocks`) | `ARMY__00.EFF:0x18` | 16×16 | 0 | `0x1012` | дуга `D6E6` + 3 отскока (`0..~40` px) | `X - 8`, `Y - 8 - u16(+10)/256f` | 0 | 0 | DrawBody (`Battle.Rocks`) | Совпадает по центру (`16/2 = 8`); субпиксельная дробь `-FX[+10]/256` (`< 1 px`) |
| Остатки разбитого кувшина | `ARMY__03.EFF:0x07` | 32×32 | 0 | `0x30A0` | 0 (9727) | `X - 16`, `Y - 16` | 0 | 0 | DrawBody (`Battle.Stones`, `army 3 type 7`) | Игнорирует `FX[+11]` (всегда 0); `Δ = 0` |
| Огонь дракона | `ARMY__03.EFF:0x10` | 171×157 | 4 | `0x324C` | 0 (9727) | `X - W/2f`, `Y - H/2f` | -0.5 | -0.5 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Нечётные W/H: float `/2f` против `>> 1` → `-0.5 px` |
| Падение дракона | `ARMY__03.EFF:0x11` | 200×230 | 0 | `0x333A` | 0 (9727) | `X - W/2f`, `Y - H/2f` | 0 | 0 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Игнорирует `FX[+11]` (всегда 0); `Δ = 0` |
| Осколки огня дракона | `ARMY__03.EFF:0x12` | 32×32 | 0 | `0x336E` | дуга `D6E6`: `0..~30` px (пример `Z=12`) | `X - W/2f`, `Y - H/2f` `- u16(+10)/256f` | 0 | 0 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Субпиксельная дробь `-FX[+10]/256` |
| Анимация дракона | `ARMY__03.EFF:0x13` | 115×165 | 4 | `0x33E0` | 0 (9727) | `X - W/2f`, `Y - H/2f` | -0.5 | -0.5 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Нечётные W/H: float `/2f` против `>> 1` → `-0.5 px` |
| Вспышка/разряд мага (`MageFlashes`) | `ARMY__03.EFF:0x00` | 72×72 | 4 | `0x2E4C` | 0 (9727, не меняется) | `X - 36`, `Y - 52` | 0 | -16 | DrawBody (`Battle.MageFlashes`) | Жёсткий сдвиг `Y - 52` вместо `Y - 36 - FX[+11]` → `-16 px` |
| Руины замка (`PoolRuins` / `Ruins`) | `ARMY__02.EFF:0x22` | 128×127 | 6 | `0x1A8C` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=3`) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Совпадает случайно (`H - (DAT[4]*16+16) == H>>1`) |
| Руины казармы/фермы/лесопилки/завода/лаб. | `ARMY__02.EFF:0x21` | 128×95 | 6 | `0x1A65` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=2`) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Совпадает случайно (`H - (DAT[4]*16+16) == H>>1`) |
| Руины шахты | `ARMY__02.EFF:0x24` | 96×95 | 6 | `0x1AA0` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=2`) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Совпадает случайно (`H - (DAT[4]*16+16) == H>>1`) |
| Руины башни | `ARMY__02.EFF:0x25` | 64×95 | 6 | `0x1AAA` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=2`) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Совпадает случайно (`H - (DAT[4]*16+16) == H>>1`) |
| Руины забора | `ARMY__02.EFF:0x23` | 48×62 | 6 | `0x1A96` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=1`) | 0 | +1 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Здания уже на `1D3A4`, а руины ещё на `StructureBottom` → скачок `+1 px` при обрушении! |
| Руины конюшни/церкви | `ARMY__02.EFF:0x27` | 128×126 | 6 | `0x1AB4` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=3`) | 0 | +1 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Здания уже на `1D3A4`, а руины ещё на `StructureBottom` → скачок `+1 px` при обрушении! |
| Руины мельницы | `ARMY__02.EFF:0x28` | 96×120 | 6 | `0x1ABE` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=3`) | 0 | +4 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Здания уже на `1D3A4`, а руины ещё на `StructureBottom` → скачок `+4 px` при обрушении! |
| Руины здания орды `0x17` (128×110) | `ARMY__01.EFF:0x17` | 128×110 | 6 | `0x11A2` | 0 (9727, не меняется) | `X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]=3`) | 0 | +9 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Здания уже на `1D3A4`, а руины ещё на `StructureBottom` → скачок `+9 px` при обрушении! |
| Ямы-ловушки (объект `OBE` в `DrawBody`) | `ARMY__03.DAT:12, 31 (объект)` | 64×64 | — | `0x07F0 / 0x2B74` | `OBE[+0C] = 0` | `X - W/2f`, `Y - H/2f` | 0 | 0 | DrawBody (`Battle.Pits`) | Точное совпадение (чётные 64×64, `OBE[+0C] = 0`) |
| Синтетические эффекты порта (`Battle.Effects`, адаптер) | `адаптер (не пул `FX`)` | — | — | `—` | — | `From/To -16` px по Y | 0 | -16 | DrawBody (`Battle.Effects`) | Наследие «от ног» (`-16 px`), привязано к `actor.Position` |

## 4. Объекты на 12 импортированных картах (живой разбор `OriginalAnchor` / `DrawActor`)

Все **70** видимых шаблонов объектов на 12 картах (`shifted = 0`, `exact = 70` — все с `Δ = 0` и полным учётом `OBE[+0C]`):

| Файл армии | Шаблон | Имя | `DAT+01×+02` (W×H) | След `DAT+03×+04` | `Structure` | Режим порта (из кода) | `ΔX` (px) | `ΔY` (px) | `Z` в SCN | Карты |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | --- | --- |
| `ARMY__00.DAT` | `15` | Болезнь | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 04 |
| `ARMY__00.DAT` | `28` | Шар прозрения | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 05 |
| `ARMY__00.DAT` | `29` | Кувш. фантома | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,03,05,07,08,09,21 |
| `ARMY__01.DAT` | `1` | Лучник | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `2` | Замок | 128×127 | 4×3 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `3` | Казарма | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `4` | Ферма | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `5` | Мавр | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `6` | Завод | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `7` | Всадник | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `8` | Забор | 48×62 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `9` | Мост | 94×94 | 2×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `10` | Башня | 64×95 | 2×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `12` | Поджигатель | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `13` | Лесопилка | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `15` | Рабочий | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__01.DAT` | `18` | Шатер | 128×127 | 4×3 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 05 |
| `ARMY__01.DAT` | `20` | Закованный воин | 62×62 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,22 |
| `ARMY__01.DAT` | `21` | Тюрьма | 63×63 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 06 |
| `ARMY__02.DAT` | `0` | Ополченец | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,02,04,05,07,08,09,21,22 |
| `ARMY__02.DAT` | `1` | Лучник | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,02,03,04,05,06,08,21 |
| `ARMY__02.DAT` | `2` | Замок | 128×127 | 4×3 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,02,03,04,05,06,07,08,09,21,22 |
| `ARMY__02.DAT` | `3` | Казарма | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,03,04,05,06,08,22 |
| `ARMY__02.DAT` | `4` | Лесопилка | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,03,04,05,06,08,22 |
| `ARMY__02.DAT` | `5` | Забор | 48×62 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,03,04,05,06,08 |
| `ARMY__02.DAT` | `6` | Шахта | 96×95 | 3×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 09 |
| `ARMY__02.DAT` | `7` | Мост | 94×94 | 2×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__02.DAT` | `9` | Ферма | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,02,03,04,05,06,07,08,09,22 |
| `ARMY__02.DAT` | `10` | Рабочий | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01 |
| `ARMY__02.DAT` | `12` | Лаборатория | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 08 |
| `ARMY__02.DAT` | `13` | Башня | 64×95 | 2×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,03,04,05,06,08 |
| `ARMY__02.DAT` | `14` | Ворота | 74×56 | 2×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 10 | 03,05,06,08 |
| `ARMY__02.DAT` | `15` | Завод | 128×95 | 4×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,03,04,05,06,08,22 |
| `ARMY__02.DAT` | `16` | Катапульта | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 05,06,08 |
| `ARMY__02.DAT` | `18` | Рыцарь | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03,05,06,08 |
| `ARMY__02.DAT` | `20` | Предводитель | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,07,09,21 |
| `ARMY__02.DAT` | `21` | Всадник | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03,05 |
| `ARMY__02.DAT` | `22` | Конюшня | 128×126 | 4×3 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03,05,06,08 |
| `ARMY__02.DAT` | `23` | Мельница | 96×120 | 3×3 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03,05,06,08 |
| `ARMY__02.DAT` | `24` | Церковь | 128×126 | 4×3 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__02.DAT` | `26` | Балиста | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 05 |
| `ARMY__03.DAT` | `3` | Фантом | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01 |
| `ARMY__03.DAT` | `4` | Каменное лицо | 32×64 | 1×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 04,05 |
| `ARMY__03.DAT` | `5` | Каменная стена | 64×64 | 2×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03,06,09 |
| `ARMY__03.DAT` | `7` | Живая елка | 128×128 | 2×2 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 05,08,10 |
| `ARMY__03.DAT` | `8` | Ворон | 50×48 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 04,07,08,09 |
| `ARMY__03.DAT` | `9` | Сундук+сирен. | 46×46 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01 |
| `ARMY__03.DAT` | `10` | Cундук+розов. | 46×46 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 09 |
| `ARMY__03.DAT` | `11` | Сундук+шар | 46×46 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 07 |
| `ARMY__03.DAT` | `12` | Яма-Ловушка | 64×64 | 2×2 | да | центр (DrawBody, Battle.Pits) | 0 | 0 | 0 | 01,02,10,22 |
| `ARMY__03.DAT` | `13` | Руфин | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01 |
| `ARMY__03.DAT` | `14` | Онис | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 09 |
| `ARMY__03.DAT` | `15` | Ирвил | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 07 |
| `ARMY__03.DAT` | `16` | Мирон | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 04 |
| `ARMY__03.DAT` | `17` | Магус | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 05 |
| `ARMY__03.DAT` | `18` | Кевин | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 05 |
| `ARMY__03.DAT` | `19` | Гарик | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 06 |
| `ARMY__03.DAT` | `20` | Эфил | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 08 |
| `ARMY__03.DAT` | `21` | Кочет | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,22 |
| `ARMY__03.DAT` | `22` | Фарих | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__03.DAT` | `23` | Закир | 62×62 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 03 |
| `ARMY__03.DAT` | `24` | Рукопись 1 | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01 |
| `ARMY__03.DAT` | `25` | Рукопись 2 | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 07 |
| `ARMY__03.DAT` | `26` | Рукопись 3 | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 09 |
| `ARMY__03.DAT` | `27` | Дракон | 200×230 | 1×2 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 10,21 |
| `ARMY__03.DAT` | `29` | Сундук+птицы | 46×46 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 02,03,04,06,08,21 |
| `ARMY__03.DAT` | `30` | Кувшин+золото | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,02,04,05,06,07,08,09 |
| `ARMY__03.DAT` | `31` | Яма много. | 64×64 | 2×2 | да | центр (DrawBody, Battle.Pits) | 0 | 0 | 0 | 02,03,04,06,08 |
| `ARMY__03.DAT` | `33` | Кувшин+фантом | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,02,04,07,08,09 |
| `ARMY__05.DAT` | `0` | Птица | 32×32 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,05 |

## Что сделать Claude

Следующий срез — перевести эффекты в `DrawBody` и `DrawFlag` на единую целочисленную формулу `1D3A4` (как уже сделано для объектов через `OriginalAnchor` в PR #940):

| Шаг | Файл | Метод | Точное изменение | Чем проверить |
|---:|---|---|---|---|
| 1 | `scripts/SkirmishMain.cs` | добавить `OriginalEffectAnchor(ReadOnlySpan<byte> fx, int width, int height)` | Вернуть `new Vector2((int)BinaryPrimitives.ReadUInt32LittleEndian(fx[7..]) - (width >> 1), (int)BinaryPrimitives.ReadUInt32LittleEndian(fx[0xc..]) - fx[0x11] - (height >> 1))` (точно как `LE:1 1D403..1D428` и `OriginalFootsteps.Anchor`, целый `FX[+11]` без деления `u16(+10)/256f` и без ручных сдвигов). | `python3 tools/sprite_anchor_audit.py --check` (после пересборки отчёта `--write`) |
| 2 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.Arrows`, `Battle.Stones`, `Battle.Fragments`, `Battle.Rocks`, `DrawEffectSprite`) | Убрать сдвиги `- new Vector2(0, 16)` (стрелы, камни, взрывы, дым, огн. снаряд, шлейф, болт) и `- {8, 19, 34}` (пламя `0x13/0x14/0x15` — его высота `5/15/25+rise` уже в `FX[+11]`), заменить вычисление `at` и `DrawEffectSprite` на `OriginalEffectAnchor(fx, f.Width, f.Height)`. | `dotnet run --project tests/Northwind.Tests.csproj -- effects-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- rock-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- building-effect-services` |
| 3 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.PoolEffects(2, 0x1a, 7)`, `Battle.Corpses`, `Battle.MageFlashes`, `Battle.Sparks`, остатки кувшина `3:7`, эффекты дракона `3:10..13`) | Заменить `dustFrame.Height - 16`, `spriteSize.Y - 16`, `new Vector2(36, 52)` и float `size / 2` (нечётные 171×157, 115×165, 7×70) на `OriginalEffectAnchor(fx, f.Width, f.Height)` — это одновременно исправит `FX[+11]=24` пыли ворот (`+5 px`), пыль груза (`-15 px`), трупы (`-15 px`) и вспышку мага (`-16 px`). | `dotnet run --project tests/Northwind.Tests.csproj -- mage-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot` |
| 4 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.Ruins`, `Battle.PoolRuins`) и `DrawFlag` | В `Battle.PoolRuins` заменить `StructureFootprintHeight * 16 + 16` на `OriginalEffectAnchor(ruin, frame.Width, frame.Height)` (и в `Battle.Ruins` заменить `StructureBottom(template)` на `(ruin.Width >> 1, ruin.Height >> 1)`), чтобы убрать скачок заборов (`+1`), конюшен/церквей (`+1`) и мельниц (`+4`); в `DrawFlag` заменить `size / 2` на `OriginalEffectAnchor(flag, f.Width, f.Height)` (убирает `-0.5 px` для флага `49×49`). | `dotnet run --project tests/Northwind.Tests.csproj -- collapse-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- flag-shot` |
| 5 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.Pits`, `Battle.Effects`) | Для `Battle.Pits` вычитать `(pitFrame.Width >> 1, pitFrame.Height >> 1) + (0, pit[0x0c])`; для адаптерного `Battle.Effects` убрать сдвиг `- new Vector2(0, 16)` (или удалить после полной замены пулом эффектов). После всех правок пересобрать `python3 tools/sprite_anchor_audit.py --write` и убедиться, что таблица эффектов показывает `Δ = 0`. | `python3 tools/sprite_anchor_audit.py --write && python3 -m unittest tests/test_sprite_anchor_audit.py -v` |
