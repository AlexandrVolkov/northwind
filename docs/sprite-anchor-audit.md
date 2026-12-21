# Аудит якорей рисования: порт против оригинала (G5 / G35 / G37)

Отчёт сгенерирован автоматически командой `python3 tools/sprite_anchor_audit.py --write`.
Формулы порта извлекаются **напрямую из кода** [SkirmishMain.cs](../scripts/SkirmishMain.cs) (`OriginalAnchor`, `OriginalEffectAnchor`, `DrawActor`, `DrawBody`, `DrawFlag`, `DrawEffectSprite`) и [OriginalFootsteps.cs](../scripts/OriginalFootsteps.cs) (`Anchor`). Эталон: [OriginalSpriteRenderer.cs](../scripts/OriginalSpriteRenderer.cs), [sprite-renderer.md](sprite-renderer.md), `NORWIND.LE1.asm` (`1D227..1D5C6`), [templates.json](../assets/imported/templates.json), 7-байтовые таблицы типов эффектов [original_effect_types.json](../data/original_effect_types.json) (`ARMY__00..03.DAT`) и 12 сценариев импортированных карт.

## 1. Итог после перевода объектов (PR #940) и эффектов пула (PR #945, G37) на `1D3A4`

- **Объекты (`DrawActor` → `OriginalAnchor`):** ``left = X - (W >> 1)`, `top = Y - OBE[+0C] - (H >> 1)` (`OriginalAnchor`, `DrawActor`)`.
  - Проверено пар `(армия, шаблон)` в сценариях 12 карт: **79** (видимых: **70**, скрытых `DAT[40] & 80000h`: 9).
  - Видимых объектов с расхождением (`ΔX ≠ 0` или `ΔY ≠ 0`): **0** из 70 (**все 70/70 совпадают с `1D3A4`, `Δ = 0`**).
  - Видимых шаблонов с ненулевым `OBE[+0C]` (`Z`) в стартовых сценариях: **1** (`ARMY__02.DAT:14` Z=[10]).
- **Эффекты пула и ямы (`DrawBody` / `DrawFlag` → `OriginalEffectAnchor`):** ``left = X - (W >> 1)`, `top = Y - FX[+11] - (H >> 1)` (`OriginalEffectAnchor`, `DrawBody` / `DrawFlag` / `DrawEffectSprite`)`.
  - Проверено типов эффектов пула и ям: **43**.
  - С расхождением от `1D3A4` (`ΔX ≠ 0` или `ΔY ≠ 0` при типичном `FX[+11]`): **0** из 43 (**все 43/43 совпадают с `1D3A4`, `Δ = 0`**).
- **Отдельно (не пул `FX`):** адаптерные `Battle.Effects` и запасные `DrawLine`/`DrawCircle` без кадра в атласе — **3** строки (§3.2).

## 2. Доказательство из x86 (`1D3A4` / `1D53F` и `FX[+11]`)

- **Объекты (`LE:1 1D4EA..1D52D`, `1D3A4`):** `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - OBE[+0C] - (H >> 1)`, где `W = DAT[+01]`, `H = DAT[+02]`. Отдельного поля смещения в `DAT`/`SPR` нет.
- **Эффекты пула (`LE:1 1D403..1D428` в `1D3A4` и `1D59C..1D5C6` в `1D53F`):** `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - (H >> 1) - FX[+11h]`, где `W, H` — первые 2 байта 7-байтовой таблицы типов эффектов `ARMY__0n.DAT`, а `FX[+11h]` — целый старший байт высоты (`9727` обнуляет его до `AH=0`; далее `D6E6` ведёт дугу снарядов, `099C` ставит `0x20` взрыву катапульты, `0D01`/`CE3` ставит `5/15/25+rise` пламени, `16F4`/`1163` ставит `0x18` пыли ворот).

## 3. Эффекты в `DrawBody` и `DrawFlag`

### 3.1. Эффекты пула `FX` и ямы (`W×H` из 7-байтовой таблицы `DAT`, `FX[+11]` и разбор `OriginalEffectAnchor`)

Знак разницы: `Δ = координата_порта − координата_оригинала` при типичном `FX[+11]`.

| Эффект | Тип пула / объекта | `W×H` (`DAT`) | `mode` | WRK | Типичный `FX[+11]` | Формула порта (из кода) | `ΔX` | `ΔY` | Место в `SkirmishMain.cs` | Пояснение |
| --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | --- |
| Искры удара (мягкие) | `ARMY__00.EFF:0x04` | 32×32 | 0 | `0x06FE` | 0 (9727, не меняется) | `OriginalEffectAnchor(record, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.Sparks`) | Точно `1D3A4` (`FX[+11]` учтён) |
| Искры удара (твёрдые) | `ARMY__00.EFF:0x05` | 32×32 | 4 | `0x0735` | 0 (9727, не меняется) | `OriginalEffectAnchor(record, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.Sparks`) | Точно `1D3A4` (`FX[+11]` учтён) |
| Пыль сброса груза | `ARMY__02.EFF:0x1A` | 62×62 | 0 | `0x18B8` | 0 (9727, не меняется) | `OriginalEffectAnchor(cloud, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolEffects(2, 0x1a, 7)`) | Точно `1D3A4`: `>> 1` и `- FX[+11]` |
| Пыль постройки ворот (ARMY__02) | `ARMY__02.EFF:0x07` | 7×70 | 0 | `0x16DD` | 24 (`0x18`, WRK `16F4`: `mov [edi+11h], 0x18`) | `OriginalEffectAnchor(cloud, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolEffects(2, 0x1a, 7)`) | Точно `1D3A4`: `>> 1` и `- FX[+11]` |
| След шага (пехота) | `ARMY__00.EFF:0x01` | 32×32 | 0 | `0x054A` | 0 (9727, не меняется) | `OriginalFootsteps.Anchor` (`X - W/2`, `Y - H/2 - FX[+11]`, int) | 0 | 0 | DrawBody (`OriginalFootsteps.Anchor`) | Точно совпадает с `1D3A4` |
| След шага (лошадь) | `ARMY__00.EFF:0x10` | 32×32 | 0 | `0x0B62` | 0 (9727, не меняется) | `OriginalFootsteps.Anchor` (`X - W/2`, `Y - H/2 - FX[+11]`, int) | 0 | 0 | DrawBody (`OriginalFootsteps.Anchor`) | Точно совпадает с `1D3A4` |
| След (крупный) | `ARMY__00.EFF:0x17` | 62×62 | 0 | `0x0FD1` | 0 (9727, не меняется) | `OriginalFootsteps.Anchor` (`X - W/2`, `Y - H/2 - FX[+11]`, int) | 0 | 0 | DrawBody (`OriginalFootsteps.Anchor`) | Точно совпадает с `1D3A4` |
| Флаг здания (ARMY__02) | `ARMY__02.EFF:0x1C` | 49×49 | 6 | `0x18FC` | 0 (9727) | `OriginalEffectAnchor(flag, W, H)` (1D3A4) | 0 | 0 | DrawFlag | Точно `1D3A4` (вкл. `49×49` через `>> 1` и `FX[+11]`) |
| Искра/обломок флага (ARMY__02) | `ARMY__02.EFF:0x1D` | 32×32 | 6 | `0x1989` | 0..~25 (дуга `D6E6`, пример `Z=10`) | `OriginalEffectAnchor(flag, W, H)` (1D3A4) | 0 | 0 | DrawFlag | Точно `1D3A4` (вкл. `49×49` через `>> 1` и `FX[+11]`) |
| Флаг здания орды (ARMY__01) | `ARMY__01.EFF:0x1D` | 49×49 | 6 | `0x1258` | 0 (9727) | `OriginalEffectAnchor(flag, W, H)` (1D3A4) | 0 | 0 | DrawFlag | Точно `1D3A4` (вкл. `49×49` через `>> 1` и `FX[+11]`) |
| Искра/обломок флага орды (ARMY__01) | `ARMY__01.EFF:0x1E` | 32×32 | 6 | `0x12E5` | 0..~25 (дуга `D6E6`, пример `Z=10`) | `OriginalEffectAnchor(flag, W, H)` (1D3A4) | 0 | 0 | DrawFlag | Точно `1D3A4` (вкл. `49×49` через `>> 1` и `FX[+11]`) |
| Труп юнита (ARMY__02) | `ARMY__02.EFF:0x01` | 62×62 | 6 | `0x161D` | 0 (9727, не меняется) | `OriginalEffectAnchor(corpse, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.Corpses`, `corpse[1] == 2`) | Точно `1D3A4` |
| Пятно крови | `ARMY__00.EFF:0x03` | 40×30 | 0 | `0x06C7` | 0 (9727, не меняется) | `OriginalEffectAnchor(corpse, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.Corpses`, `corpse[1] != 2`) | Точно `1D3A4` |
| Стрелы (`Arrows`, спрайт) | `ARMY__00.EFF:0x02` | 32×32 | 4 | `0x0593` | 0 на старте/финише, дуга `D6E6`: `0..~16..40` px (пример `Z=16`) | `DrawEffectSprite(2, arrow)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Arrows` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Камень катапульты | `ARMY__00.EFF:0x08` | 10×10 | 0 | `0x085A` | дуга `D6E6`: `0..~100` px (пример `Z=32`) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Взрыв камня катапульты | `ARMY__00.EFF:0x0A` | 128×128 | 0 | `0x0986` | `32` (`0x20`, WRK `099C`: `mov [edi+11h], 0x20`) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Столб дыма | `ARMY__00.EFF:0x0B` | 64×64 | 0 | `0x09D5` | наследует `+11` огня (`5..35`) + подъём `+33 px` (пример `Z=20`) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Большой взрыв (баллиста/здание) | `ARMY__00.EFF:0x0C` | 128×128 | 0 | `0x0A44` | `0` (9727 / после посадки болта) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Взрыв здания с обломками (`0x0D`) | `ARMY__00.EFF:0x0D` | 128×128 | 0 | `0x0A6C` | `0` (9727) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Взрыв здания с обломками (`0x0E`) | `ARMY__00.EFF:0x0E` | 128×128 | 0 | `0x0AB4` | `0` (9727) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Огненный снаряд | `ARMY__00.EFF:0x11` | 32×32 | 4 | `0x0BAB` | дуга `D6E6`: `0..~30` px (пример `Z=16`) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Дымовой шлейф огн. снаряда | `ARMY__00.EFF:0x12` | 16×16 | 4 | `0x0C8A` | 0 → `+12 px` (`CA7`: `+20=0x1F4`, пример `Z=6`) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Болт баллисты | `ARMY__00.EFF:0x1D` | 62×62 | 4 | `0x12EC` | дуга `D6E6`: `0..~60` px (пример `Z=20`) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` → `DrawEffectSprite`) | Точно `1D3A4` (целый `FX[+11]`, без `-16`) |
| Пламя малое | `ARMY__00.EFF:0x13` | 26×32 | 0 | `0x0CE3` | 5 (юнит/лес) или `5 + rise` (здание, до ~50) | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` flames → `DrawEffectSprite`) | Точно `1D3A4` (высота `5/15/25+rise` из `FX[+11]`) |
| Пламя среднее | `ARMY__00.EFF:0x14` | 48×70 | 0 | `0x0CE3` | `+10` от малого: 15 (юнит/лес) или `15 + rise` | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` flames → `DrawEffectSprite`) | Точно `1D3A4` (высота `5/15/25+rise` из `FX[+11]`) |
| Пламя большое | `ARMY__00.EFF:0x15` | 68×100 | 0 | `0x0CE3` | `+20` от малого: 25 (юнит/лес) или `25 + rise` | `DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Stones` flames → `DrawEffectSprite`) | Точно `1D3A4` (высота `5/15/25+rise` из `FX[+11]`) |
| Обломки/доски (`Fragments`) | `ARMY__00.EFF:0x09` | 32×32 | 4 | `0x08DA` | дуга `D6E6`: `0..~25` px (пример `Z=12`) | `DrawEffectSprite(9, fragment)` → `OriginalEffectAnchor` | 0 | 0 | DrawBody (`Battle.Fragments`) | Точно `1D3A4` (целый `FX[+11]`) |
| Камни камнепада (`Rocks`) | `ARMY__00.EFF:0x18` | 16×16 | 0 | `0x1012` | дуга `D6E6` + 3 отскока (`0..~40` px, пример `Z=16`) | `OriginalEffectAnchor(rock, 16, 16)` (1D3A4) | 0 | 0 | DrawBody (`Battle.Rocks`) | Точно `1D3A4` (литерал `16×16` совпадает с `DAT`) |
| Остатки разбитого кувшина | `ARMY__03.EFF:0x07` | 32×32 | 0 | `0x30A0` | 0 (9727) | `OriginalEffectAnchor(remains, 32, 32)` (1D3A4) | 0 | 0 | DrawBody (`Battle.Stones`, `army 3 type 7`) | Точно `1D3A4` (литерал `32×32` совпадает с `DAT`) |
| Огонь дракона | `ARMY__03.EFF:0x10` | 171×157 | 4 | `0x324C` | 0 (9727) | `OriginalEffectAnchor(dragonFx, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Точно `1D3A4` (`>> 1` для нечётных 171×157/115×165 и целый `FX[+11]`) |
| Падение дракона | `ARMY__03.EFF:0x11` | 200×230 | 0 | `0x333A` | 0 (9727) | `OriginalEffectAnchor(dragonFx, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Точно `1D3A4` (`>> 1` для нечётных 171×157/115×165 и целый `FX[+11]`) |
| Осколки огня дракона | `ARMY__03.EFF:0x12` | 32×32 | 0 | `0x336E` | дуга `D6E6`: `0..~30` px (пример `Z=12`) | `OriginalEffectAnchor(dragonFx, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Точно `1D3A4` (`>> 1` для нечётных 171×157/115×165 и целый `FX[+11]`) |
| Анимация дракона | `ARMY__03.EFF:0x13` | 115×165 | 4 | `0x33E0` | 0 (9727) | `OriginalEffectAnchor(dragonFx, W, H)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`) | Точно `1D3A4` (`>> 1` для нечётных 171×157/115×165 и целый `FX[+11]`) |
| Вспышка/разряд мага (`MageFlashes`) | `ARMY__03.EFF:0x00` | 72×72 | 4 | `0x2E4C` | 0 (9727, не меняется) | `OriginalEffectAnchor(flash, 72, 72)` (1D3A4) | 0 | 0 | DrawBody (`Battle.MageFlashes`) | Точно `1D3A4` (литерал `72×72` совпадает с `DAT`) |
| Руины замка (`PoolRuins` / `Ruins`) | `ARMY__02.EFF:0x22` | 128×127 | 6 | `0x1A8C` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Руины казармы/фермы/лесопилки/завода/лаб. | `ARMY__02.EFF:0x21` | 128×95 | 6 | `0x1A65` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Руины шахты | `ARMY__02.EFF:0x24` | 96×95 | 6 | `0x1AA0` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Руины башни | `ARMY__02.EFF:0x25` | 64×95 | 6 | `0x1AAA` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Руины забора | `ARMY__02.EFF:0x23` | 48×62 | 6 | `0x1A96` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Руины конюшни/церкви | `ARMY__02.EFF:0x27` | 128×126 | 6 | `0x1AB4` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Руины мельницы | `ARMY__02.EFF:0x28` | 96×120 | 6 | `0x1ABE` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Руины здания орды `0x17` (128×110) | `ARMY__01.EFF:0x17` | 128×110 | 6 | `0x11A2` | 0 (9727, не меняется) | `OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4) | 0 | 0 | DrawBody (`Battle.PoolRuins`, `Battle.Ruins`) | Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении) |
| Ямы-ловушки (объект `OBE` в `DrawBody`) | `ARMY__03.DAT:12, 31 (объект)` | 64×64 | — | `0x07F0 / 0x2B74` | `OBE[+0C] = 0` | `spot - (W >> 1, (H >> 1) + pit[0x0c])` | 0 | 0 | DrawBody (`Battle.Pits`) | Точно `1D3A4` (с учётом `pit[0x0c]`) |

### 3.2. Адаптерные `Battle.Effects` и запасные круги/линии (вне спрайтов пула `FX`)

| Эффект | Источник | Формула порта (из кода) | `ΔY` | Место в `SkirmishMain.cs` | Пояснение |
| --- | --- | --- | ---: | --- | --- |
| Адаптер `Battle.Effects` (лучи/круги, не пул `FX`) | `адаптер (`Battle.Effects`)` | `From/To -16` px по Y | -16 | DrawBody (`Battle.Effects`) | Адаптер вне пула `FX`: рисует линию/круг с прежним сдвигом `-16 px` |
| Запасная линия стрелы (fallback без кадра в атласе) | `fallback (`Battle.Arrows` `DrawLine`)` | `at -16` px (`DrawLine`) | -16 | DrawBody (`Battle.Arrows` fallback) | Выполняется только при отсутствии кадра в `_frames`; сохраняет `-16 px` и `u16(+10)/256f` |
| Запасные круги `Battle.Stones` (fallback без кадра в атласе) | `fallback (`Battle.Stones` `DrawCircle`)` | `at -16` (снаряды/взрывы/искры), `-12` (пламя), `-20` (дым) | -16 | DrawBody (`Battle.Stones` fallback) | Запасные примитивы при отсутствии спрайта в `_frames`; основные спрайты идут через `OriginalEffectAnchor` (`Δ = 0`) |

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
| `ARMY__03.DAT` | `12` | Яма-Ловушка | 64×64 | 2×2 | да | 1D3A4 (DrawBody, Battle.Pits) | 0 | 0 | 0 | 01,02,10,22 |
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
| `ARMY__03.DAT` | `31` | Яма много. | 64×64 | 2×2 | да | 1D3A4 (DrawBody, Battle.Pits) | 0 | 0 | 0 | 02,03,04,06,08 |
| `ARMY__03.DAT` | `33` | Кувшин+фантом | 32×32 | 1×1 | да | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,02,04,07,08,09 |
| `ARMY__05.DAT` | `0` | Птица | 32×32 | 1×1 | нет | OriginalAnchor (1D3A4) | 0 | 0 | 0 | 01,05 |

## Что сделать Claude

Все объекты (70/70) и все спрайты эффектов пула (43/43) уже сведены к `1D3A4` (`Δ = 0`) в PR #940 и PR #945. Из остатков (§3.2) при желании можно подчистить только запасные/адаптерные примитивы:

| Файл | Метод | Точное изменение | Чем проверить |
|---|---|---|---|
| [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) | `DrawBody` (`Battle.Effects`, fallback `Battle.Arrows` и `Battle.Stones`) | Убрать прежние сдвиги `- new Vector2(0, 16)` / `- 12` / `- 20` у `Battle.Effects` и запасных `DrawLine`/`DrawCircle` (вычитая целый `fx[0x11]` вместо `u16(+10)/256f`), затем пересобрать отчёт `--write`. | `dotnet run --project tests/Northwind.Tests.csproj -- effects-shot`; `python3 tools/sprite_anchor_audit.py --check`; `python3 -m unittest tests/test_sprite_anchor_audit.py -v` |
