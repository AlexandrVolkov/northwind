# C96. Вызовы генераторов случайных чисел

Всего мест вызова — 144. В 256 кадрах C93 с поселением расходы по входам составили [252, 4, 0].
В tests/fixtures/rng-sequence.json каждый кадр содержит вызовы в порядке исполнения.
Поля записи — модуль, адрес CALL, вход LE:1, индекс до чтения и результат. Адреса в JSON десятичные.

9E41, 9E55 и 9E69 читают по одному байту DS:297E через индексы 19EB, 19EC и 19ED.
Инкремент байтовый, после FF следует 00. 2B15 и 2B1F связывают FS:109 и FS:10D с первыми двумя входами.
2559, 255E и 2563 задают начальные индексы. FB56, FB5E читают первые два, FD1C и FD24 восстанавливают их.
Эти обращения не расходуют случайных чисел.

Каждая строка расходует один байт при достижении CALL. Для повторов расход равен числу проходов.
Указаны прямые входы в базовый блок CALL и условие прохода по порядку инструкций.
Условие со знаком перехода относится к входу в блок, «иначе» означает проход мимо перехода.
Это не полный набор условий от начала кадра. Звёздочка обозначает адрес только линейного разбора.
Проверка байтов ищет E8 rel32 и вызовы через постоянные смещения FS. Динамические копии указателей не исключены.

## LE:1 (71)

| CALL | Вход | Байт | Участок | Локальный путь |
|---|---|---|---|---|
| `88B0` | 9E41 | 1 | Unit action 881B (idler wander) | 8881 je 0x887b, иначе |
| `88B9` | 9E55 | 1 | Unit action 881B (idler wander) | 8881 je 0x887b, иначе |
| `8E17` | 9E41 | 1 | Request a move to a random map cell | 8E15 je 0x8e3b, иначе |
| `8E25` | 9E55 | 1 | Request a move to a random map cell | 8E15 je 0x8e3b, иначе |
| `908B` | 9E41 | 1 | Free place beside an object for a new object (FS:16B): random start direction, counter-clockwise turns, placement check AC63 | вход 9064 |
| `911F` | 9E41 | 1 | Common worker animation update prefix | живой объект, DAT+40h & 10h = 0 (90EF, 90FF) |
| `9192` | 9E55 | 1 | Unit prefix: death dispatch, regeneration, bleeding, rest, flee, wound voice, experience, terrain death | счётчик [19EA] равен нулю (9189) |
| `9A53` | 9E41 | 1 | Missile aim scatter by distance and experience | по порядку от 9A3D / 9A3B jb → 9A3F |
| `9A70` | 9E55 | 1 | Missile aim scatter by distance and experience | по порядку от 9A6E / 9A6C jb → 9A70 |
| `9F0B` | 9E41 | 1 | Wind vector, direction and random acceleration | 9F09 jne 0x9f37, иначе |
| `9F21` | 9E55 | 1 | Wind vector, direction and random acceleration | по порядку от 9F1A / 9F18 je → 9F1C |
| `A391` | 9E41 | 1 | Object looks for a free neighbour cell (A38A) | вход A38A |
| `A46D` | 9E41 | 1 | Wounded object may raise an effect (A444) | A46B jne 0xa47d, иначе |
| `B515` | 9E41 | 1 | Remove one random ore mark and replace its surface | B50E je 0xb5aa, иначе |
| `B5AB` | 9E41 | 1 | Turn the unit by one step (B5AB) | вход B5AB |
| `BE75` | 9E41 | 1 | Random effect when the health fell by a quarter (BE6F) | вход BE6F |
| `BFF1` | 9E41 | 1 | Apply a hit: attack minus defence or a small chance of one point | BFEF ja 0xc00d, иначе |
| `CCE5` | 9E41 | 1 | Laboratory research executor: pick an item, pay per 256 updates, complete the item | CCDD je 0xcd71, иначе |
| `CECE` | 9E41 | 1 | Random tile with the same descriptor class bits (CE9D) | CECA jne → CECE |
| `D77F` | 9E41 | 1 | Random point around an object for an effect (D77A) | вход D77A |
| `D78B` | 9E55 | 1 | Random point around an object for an effect (D77A) | вход D77A |
| `E7B6` | 9E69 | 1 | Menu of the messages of a settlement (E717) | по порядку от E7AD / E7AB jne → E7B4 |
| `E8D6` | 9E69 | 1 | List window of the messages (E81A) | E8B6 jne 0xe92f, иначе |
| `E97C` | 9E69 | 1 | List window of the messages (E81A) | E96A jne 0xe9d9, иначе |
| `EA3A` | 9E69 | 1 | Answer window of a message (E9F0) | EA0C ja → EA14 |
| `EA7A` | 9E69 | 1 | Answer window of a message (E9F0) | по порядку от EA59 / EAD5 jne → EA5B |
| `F6EF` | 9E69 | 1 | Message to the players: records in the queue, text, effects (F629) | по порядку от F6E6 / F6E4 je → F6ED |
| `10B06` | 9E41 | 1 | Free-spot search: random points in growing squares, AC63 on each | по порядку от 10B03 / 10B6A jne → 10B05 |
| `10B1D` | 9E55 | 1 | Free-spot search: random points in growing squares, AC63 on each | по порядку от 10B03 / 10B6A jne → 10B05 |
| `11729` | 9E41 | 1 | Participant for the tribute settlement and its unit (116BA) | 11716 je 0x116f5, иначе |
| `11737` | 9E55 | 1 | Participant for the tribute settlement and its unit (116BA) | 11716 je 0x116f5, иначе |
| `1190D` | 9E41 | 1 | Tribute check of the participants (1188F) | 1190B jle 0x11924, иначе |
| `11972` | 9E41 | 1 | Horde camp (Teymur): timer, tent founding, feeding, respawn, alert | 11970 je 0x11984, иначе |
| `11B61` | 9E41 | 1 | Wild spark of the map: ten random cells of terrain class 3 (11B4E) | по порядку от 11B5B / 11BDC jne → 11B60 |
| `11B6E` | 9E55 | 1 | Wild spark of the map: ten random cells of terrain class 3 (11B4E) | по порядку от 11B5B / 11BDC jne → 11B60 |
| `11EEC*` | 9E41 | 1 | Item handlers 1, 2 (cargo, +100 gold/wood) and 34 (jug gold 5000 + 32·random) | 11EE9 je → 11EEC |
| `11F9F` | 9E69 | 1 | Curses of Rufin (units flee), Onis (experience 0) and Irvil (-100 gold): 10000-update timers, effect every 256 updates | 11F9D jne 0x11fad, иначе |
| `14188` | 9E69 | 1 | Procedures translated from the original instructions (xlate_x86.py) | 14177 jae 0x141b4, иначе |
| `1B521` | 9E41 | 1 | Procedures translated from the original instructions (xlate_x86.py) | 1B51F jne 0x1b56a, иначе |
| `1EB68*` | 9E41 | 1 | SetCharacter: copy AI character record into the participant AI block | вход 1EB68 |
| `1EB75*` | 9E55 | 1 | SetCharacter: copy AI character record into the participant AI block | вход 1EB68 |
| `1EBEF` | 9E41 | 1 | Random explored cell for AI patrol | вход 1EBEF |
| `1EBFC` | 9E55 | 1 | Random explored cell for AI patrol | вход 1EBEF |
| `1F3A2*` | 9E41 | 1 | AI squad states 0..3 and the state loop | по порядку от 1F39D / 1F39B jne → 1F3A2 |
| `206F4` | 9E41 | 1 | Random idle member of a squad | вход 206D5 |
| `20C23` | 9E41 | 1 | AI garrison: unit orders, building guards, hostile buildings, patrols, wandering | 20C1D jne 0x20cc1, иначе |
| `20C98` | 9E41 | 1 | AI garrison: unit orders, building guards, hostile buildings, patrols, wandering | 20C88 jbe 0x20cba, иначе / 20C68 je → 20C8A / 20C73 jb → 20C8A / 20C78 ja → 20C8A / 20C83 jb → 20C8A |
| `20CA1` | 9E55 | 1 | AI garrison: unit orders, building guards, hostile buildings, patrols, wandering | 20C88 jbe 0x20cba, иначе / 20C68 je → 20C8A / 20C73 jb → 20C8A / 20C78 ja → 20C8A / 20C83 jb → 20C8A |
| `20D7E` | 9E69 | 1 | AI garrison: unit orders, building guards, hostile buildings, patrols, wandering | 20DC7 jne → 20D7E |
| `20D9E` | 9E41 | 1 | AI garrison: unit orders, building guards, hostile buildings, patrols, wandering | 20D9C jne 0x20dc2, иначе |
| `20DAC` | 9E55 | 1 | AI garrison: unit orders, building guards, hostile buildings, patrols, wandering | 20D9C jne 0x20dc2, иначе |
| `2110C` | 9E41 | 1 | AI military requests (list +1AB, modes 1..10) | по порядку от 210DE / 2114D je → 210E3 / 21170 je → 210E3 |
| `213F8` | 9E41 | 1 | AI military requests (list +1AB, modes 1..10) | по порядку от 213F6 / 2141A jne → 213F8 |
| `21510` | 9E41 | 1 | AI raid targets: random building, nearest mine | 2150E jle 0x21545, иначе |
| `22594` | 9E41 | 1 | Random seen grove cell around the squad centre | по порядку от 22591 / 22610 jne → 22593 |
| `225AC` | 9E55 | 1 | Random seen grove cell around the squad centre | 225AA jae 0x2260d, иначе |
| `2263F` | 9E41 | 1 | Random seen ore cell around the home for a mine | по порядку от 22636 / 22686 jne → 2263D |
| `22648` | 9E55 | 1 | Random seen ore cell around the home for a mine | по порядку от 22636 / 22686 jne → 2263D |
| `22A06` | 9E41 | 1 | AI order executor (list +34F, modes 1..10) | 229F2 ja 0x22e18, иначе |
| `22A0F` | 9E55 | 1 | AI order executor (list +34F, modes 1..10) | 229F2 ja 0x22e18, иначе |
| `22A6D` | 9E41 | 1 | AI order executor (list +34F, modes 1..10) | 22A67 ja 0x22e18, иначе |
| `22A7E` | 9E55 | 1 | AI order executor (list +34F, modes 1..10) | 22A67 ja 0x22e18, иначе |
| `22ACD` | 9E41 | 1 | AI order executor (list +34F, modes 1..10) | 22AB8 je 0x22afa, иначе |
| `22BFA` | 9E41 | 1 | AI order executor (list +34F, modes 1..10) | 22BF4 ja 0x22e18, иначе |
| `22C0E` | 9E55 | 1 | AI order executor (list +34F, modes 1..10) | по порядку от 22C0A / 22C08 jns → 22C0C |
| `22C1C` | 9E41 | 1 | AI order executor (list +34F, modes 1..10) | по порядку от 22C0A / 22C08 jns → 22C0C |
| `22E66` | 9E41 | 1 | Random open template of a DAT class | 22E62 je 0x22e82, иначе |
| `22F4D` | 9E41 | 1 | Producer of a template (WRK AH=6 tables) | 22F4B je 0x22f73, иначе |
| `235B0` | 9E41 | 1 | AI turn tail: castle rebuild and class C08h order | 23599 je 0x23613, иначе |
| `235BA` | 9E55 | 1 | AI turn tail: castle rebuild and class C08h order | 23599 je 0x23613, иначе |
| `23D43` | 9E41 | 1 | AI development step: laboratory and request list | заявка типа 2, найдена запись дерева и +2 ≠ 0 (23D3D) |

## ARMY__00.WRK (15)

| CALL | Вход | Байт | Участок | Локальный путь |
|---|---|---|---|---|
| `3D` | 9E41 | 1 | Camp (template 0): the direction from the middle of the map and a random time | по порядку от 35 / 33 jmp → 37 |
| `607` | 9E41 | 1 | Arrow effect: launch, flight, early and arrival hits | 601 je 0x689, иначе |
| `703` | 9E41 | 1 | Effect kind 4: a spark (8 frames) | 701 je 0x71f, иначе |
| `810` | 9E41 | 1 | Effect kind 7: smoke | 801 je 0x824, иначе |
| `8DF` | 9E41 | 1 | Effect kind 9: a flame that plays 9 frames and goes out | 8DD je 0x90d, иначе |
| `C19` | 9E41 | 1 | Fire shot effect (type 11h) | C17 je 0xc23, иначе |
| `C5C` | 9E41 | 1 | Fire shot effect (type 11h) | по порядку от C58 / C39 jle → C5C |
| `1017` | 9E41 | 1 | Effect kind 18h: a burst of 5 frames | 1015 je 0x104c, иначе |
| `1131` | 9E41 | 1 | Wandering charm: follows a target and makes it wander (with the table of eight steps) | 1122 jne 0x118c, иначе |
| `11BA` | 9E55 | 1 | Wandering charm: follows a target and makes it wander (with the table of eight steps) | 11B8 jne 0x121a, иначе |
| `11D7` | 9E41 | 1 | Wandering charm: follows a target and makes it wander (with the table of eight steps) | 11CB je → 11D7 |
| `11E1` | 9E41 | 1 | Wandering charm: follows a target and makes it wander (with the table of eight steps) | 11DF jne 0x1201, иначе |
| `11EC` | 9E55 | 1 | Wandering charm: follows a target and makes it wander (with the table of eight steps) | 11DF jne 0x1201, иначе |
| `1328` | 9E55 | 1 | Ballista bolt effect (type 1Dh) | по порядку от 1325 / 1379 jne → 1327 |
| `1340` | 9E41 | 1 | Ballista bolt effect (type 1Dh) | 133C ja 0x1376, иначе |

## ARMY__01.WRK (8)

| CALL | Вход | Байт | Участок | Локальный путь |
|---|---|---|---|---|
| `26` | 9E41 | 1 | Standard unit script (swordsman): init, step, voice | 2 je → 16 |
| `A5` | 9E41 | 1 | Standard unit script (archer): init, step, voice | 81 je → 95 |
| `516` | 9E41 | 1 | Standard unit script (horseman): init, step, voice | 4F2 je → 506 |
| `AA6` | 9E41 | 1 | Worker (peasant): init, step, voice, AH=7 takes the cargo | A79 je → A92 |
| `B79` | 9E41 | 1 | Worker carrying cargo 3: init, step, effect 1Bh | B51 je → B65 |
| `C46` | 9E41 | 1 | Worker carrying cargo 1/2: init, step, effect 1Ch | C1E je → C32 |
| `E0D` | 9E41 | 1 | Creature spawner DEF and the breeders F64, FD1 (up to FD1+5C): init, step, creation FS:187/FS:45/FS:19B, hand-over FS:75 | DF1 je → DF9 |
| `1091` | 9E41 | 1 | Debris effect 102D (frame 221h) | 108F je 0x10ec, иначе |

## ARMY__02.WRK (11)

| CALL | Вход | Байт | Участок | Локальный путь |
|---|---|---|---|---|
| `26` | 9E41 | 1 | Standard unit script (militiaman): init, step, voice | 2 je → 16 |
| `A5` | 9E41 | 1 | Standard unit script (archer): init, step, voice | 81 je → 95 |
| `829` | 9E41 | 1 | Worker (peasant): init, step, voice, table AH=6, AH=7 takes the cargo | 7F7 je → 815 |
| `92E` | 9E41 | 1 | Worker carrying cargo 3: init, step, effect 1Ah | 900 je → 91A |
| `A1D` | 9E41 | 1 | Ore worker handler header, init and action table | 9EF je → A09 |
| `FCA` | 9E41 | 1 | Unit script F86: init, voice, visitor test, death effects 16h..18h, step | F88 je → FBA |
| `112A` | 9E41 | 1 | Leader (template 20): init, step with FS:13E, voice, table, continuation | 10F3 je → 111A |
| `11DA` | 9E41 | 1 | Standard unit script (horseman): init, step, voice | 11B6 je → 11CA |
| `14A6` | 9E41 | 1 | Ballista (template 26): as the catapult with two kinds of debris | 1464 je → 1496 |
| `1574` | 9E41 | 1 | Unit script 154E: participant scan for kinds 5/0Ah/0Bh/10h, effect 8Bh | 1550 je → 1564 |
| `1681` | 9E41 | 1 | Unit corpse effect (type 1) | 167F je 0x16dc, иначе |

## ARMY__03.WRK (32)

| CALL | Вход | Байт | Участок | Локальный путь |
|---|---|---|---|---|
| `36` | 9E41 | 1 | First mage (templates 0, 22, 23): init, voice and the plain step | 2 je → 1A |
| `19B` | 9E55 | 1 | Rockfall trap (template 2) | 190 je → 19B |
| `1C9` | 9E41 | 1 | Rockfall trap (template 2) | 1C3 je 0x211, иначе |
| `1E0` | 9E55 | 1 | Rockfall trap (template 2) | 1C3 je 0x211, иначе |
| `23C` | 9E41 | 1 | Phantom script: init (visible, life counter, appearing by the reversed vanishing action) and the life-counter continuation | 214 je → 21C |
| `2E4` | 9E55 | 1 | Stone face (template 4) | 2DE jne 0x37c, иначе |
| `31E` | 9E41 | 1 | Stone face (template 4) | 314 je 0x3f7, иначе |
| `338` | 9E55 | 1 | Stone face (template 4) | 314 je 0x3f7, иначе |
| `40D` | 9E41 | 1 | Stone wall (template 5) | 3FA je → 402 |
| `922` | 9E41 | 1 | Quest script of the mage Rufin: init, voice, the speeches to every participant and the answers in the queue, the territory scan | 8EE je → 906 |
| `DF5` | 9E41 | 1 | Quest script of the hermit Onis (template 14): init, voice, speeches and answers, the territory scan | DC1 je → DD9 |
| `12CD` | 9E41 | 1 | Quest script of the hermit Irvil (template 15) | 1299 je → 12B1 |
| `16FE` | 9E41 | 1 | Quest script of the hermit Miron (template 16): answers every update, grudge timer, threats, a phantom at a free spot once in 256 updates | 16CA je → 16E2 |
| `19A4` | 9E41 | 1 | Quest script of the hermit Miron (template 16): answers every update, grudge timer, threats, a phantom at a free spot once in 256 updates | 1999 jne 0x19fc, иначе |
| `19BB` | 9E55 | 1 | Quest script of the hermit Miron (template 16): answers every update, grudge timer, threats, a phantom at a free spot once in 256 updates | 1999 jne 0x19fc, иначе |
| `1AA4` | 9E41 | 1 | Script of the hermit Magus (template 17) | 1A70 je → 1A88 |
| `1DA8` | 9E41 | 1 | Script of the hermit Kevin (template 18) | 1D74 je → 1D8C |
| `1F6F` | 9E41 | 1 | Script of the hermit Garik (template 19) | 1F3B je → 1F53 |
| `2147` | 9E41 | 1 | Script of the hermit Efil (template 20) | 2113 je → 212B |
| `23CF` | 9E41 | 1 | Script of the hermit Efil (template 20) | 23C4 jne 0x2427, иначе |
| `23E6` | 9E55 | 1 | Script of the hermit Efil (template 20) | 23C4 jne 0x2427, иначе |
| `24CF` | 9E41 | 1 | Script of the hermit Kochet (template 21): thanks, the take-over of thirty units (FS:75, FS:193) | 249B je → 24B3 |
| `2BD1` | 9E41 | 1 | Phantom 32 (template 32): init and the standard step | 2BA9 je → 2BB1 |
| `2EDA` | 9E41 | 1 | Mage discharge, effect type 0 of ARMY__03: the flash and the choice of the following effect (blast, fire, phantom) | 2ED8 je 0x2f1c, иначе |
| `302E` | 9E41 | 1 | Mage spray (300B) and its prelude 307F | 302C jne 0x307e, иначе |
| `3046` | 9E55 | 1 | Mage spray (300B) and its prelude 307F | 3044 jae 0x3076, иначе |
| `305E` | 9E55 | 1 | Mage spray (300B) and its prelude 307F | 305C jae 0x3076, иначе |
| `3289` | 9E41 | 1 | Mage explosion 324C (kind 10h): fragments and the 6x6 field of strikes | по порядку от 3274 / 32C2 jne → 3276 |
| `3296` | 9E55 | 1 | Mage explosion 324C (kind 10h): fragments and the 6x6 field of strikes | по порядку от 3274 / 32C2 jne → 3276 |
| `32F1` | 9E41 | 1 | Mage explosion 324C (kind 10h): fragments and the 6x6 field of strikes | 32EF je 0x3319, иначе |
| `32FB` | 9E55 | 1 | Mage explosion 324C (kind 10h): fragments and the 6x6 field of strikes | 32F9 jne 0x3319, иначе |
| `337C` | 9E41 | 1 | Mage effect script 336E | 3371 je 0x3398, иначе |

## ARMY__04.WRK (4)

| CALL | Вход | Байт | Участок | Локальный путь |
|---|---|---|---|---|
| `A` | 9E41 | 1 | Volcano script: pause, countdown and eruption effects | 2 je → A / 3F je → A |
| `29` | 9E41 | 1 | Volcano script: pause, countdown and eruption effects | 27 jne 0x9f, иначе |
| `41` | 9E55 | 1 | Volcano script: pause, countdown and eruption effects | 3F je 0xa, иначе |
| `10F` | 9E41 | 1 | VolcanoScript | 10D je 0x13d, иначе |

## ARMY__05.WRK (3)

| CALL | Вход | Байт | Участок | Локальный путь |
|---|---|---|---|---|
| `F8` | 9E41 | 1 | Wolf script with the hunting handler 13F | EC je → F4 |
| `1B6` | 9E41 | 1 | Bear script: death sound of the killer, hunting handler 239 | 1AA je → 1B2 |
| `2B0` | 9E41 | 1 | Second wolf: wound effect handler 2F7 | 2A4 je → 2AC |

## Звуки и счётчик `[19ED]` (`9E69`, G129)

Единственный звуковой вызов `9E69` — `LE:1 14188` внутри `1416B` (пропускается при `[0x9091] == 0`, берёт `1` байт на звук).

| Вызов `1416B` | Функция / место | Когда | Байт `[19ED]` | Строка порта |
| --- | --- | --- | ---: | --- |
| `A43C` | `A416` (звук объекта в клетке) | Эффект/действие объекта | 1 | `SkirmishMessageWindow.cs:63` / `OriginalSoundBank.Choose` (не двигает `[19ED]`) |
| `A4A1` | `A47E` (звук со смещёнными полями) | Эффект/действие объекта | 1 | то же |
| `A4BA` | `A4A9` (щелчки, UI, уведомления) | Клик, окно сообщения | 1 | то же |
| `A4D7` | `A4C2` (звук центра отряда ИИ) | Ход отряда ИИ | 1 | то же |
| `148ED`, `14902`, `14917`, `1492C`, `14941`, `14956` | `14838` (фоновые/событийные звуки) | Фон кадра при `[9091]!=0` | 1 | не двигает `[19ED]` |
| `1CC14`, `1CC47` | Звуки сцен/интерфейса | Переходы и события | 1 | не двигает `[19ED]` |

**Влияние `[19ED]` на бой:** помимо `14188` и формулировок окон (`E7B6..F6EF`), `[19ED]` читается только в двух игровых проверках `LE:1`: **`11F9F`** (бегство рабочего) и **`20D7E`** (гарнизон ИИ). Поэтому в оригинале выключение звука меняет фазу `[19ED]` для `11F9F`/`20D7E`, но **не влияет** на `[19EB]` (`9E41`) и `[19EC]` (`9E55`). В порте разделение `[19ED]` (`SkirmishMessageWindow.cs:9-10`) исключает влияние кликов/звука на детерминизм боя.

## Расход `[19ED]` по кадрам и сдвиг на 1 байт (G147)

Измерения исполнены в Unicorn инструментом [`tools/rng_19ed_audit.py`](../tools/rng_19ed_audit.py) → [`tests/fixtures/rng-19ed.json`](../tests/fixtures/rng-19ed.json) (`NORWIND.EXE` `sha256` `eb52f043143d…`, реальные банки `ARMY__00..05.FX` и `WORK.FX`, настоящий `1416B..141B4` и `1E7EA`).

### 1. Расход `[19ED]` на снимках `war1`, `map1-1`, `map9` (250 обновлений)

| Снимок (`sha1`) | Режим `[9091]` | Всего байт `[19ED]` | Средн./обн. | Макс./обн. | Обн. с расходом | Разбивка по событиям | Итоговый `[19EB..19ED]` |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| `v16/war1-300.json` (`a16a50d90b…`) | звук выкл (`0`) | 0 | 0.000 | 0 | 0 | *(нет)* | `[194, 37, 0]` |
| `v16/war1-300.json` (`a16a50d90b…`) | звук вкл (`1`) | 59 | 0.236 | 3 | 46 | `14188:A416_object_sound`: 13, `14188:A47E_effect_sound`: 46 | `[194, 37, 59]` |
| `v17/map1-1.json` (`592f7abb37…`) | звук выкл (`0`) | 0 | 0.000 | 0 | 0 | *(нет)* | `[161, 78, 0]` |
| `v17/map1-1.json` (`592f7abb37…`) | звук вкл (`1`) | 112 | 0.448 | 4 | 89 | `14188:A416_object_sound`: 15, `14188:A47E_effect_sound`: 96, `14188:A4C2_ai_squad_sound`: 1 | `[161, 78, 112]` |
| `v16/map9-9000.json` (`54e7e739c6…`) | звук выкл (`0`) | 69 | 0.276 | 69 | 1 | `20D7E:ai_garrison`: 69 | `[194, 202, 69]` |
| `v16/map9-9000.json` (`54e7e739c6…`) | звук вкл (`1`) | 231 | 0.924 | 70 | 127 | `14188:A416_object_sound`: 54, `14188:A47E_effect_sound`: 106, `14188:A4C2_ai_squad_sound`: 2, `20D7E:ai_garrison`: 69 | `[194, 202, 231]` |

- **Влияние включения звука `[9091] = 1` на сами 250 обновлений:** `war1`: мир=совпал, `[19EB/EC]`=совпали, `map1-1`: мир=совпал, `[19EB/EC]`=совпали, `map9`: мир=разошёлся, `[19EB/EC]`=совпали.
- В бою (`war1`) главный потребитель `[19ED]` при включённом звуке — **`14188`** через `A416` (звуки юнитов/ударов/выстрелов) и `A47E` (эффекты); при выключенном звуке (`[9091] = 0`) в обычном проходе `42BB + 96CD + 1E7EA` расход идёт только от **`20D7E`** (раз в 2048 шагов ИИ) и `F6EF` (появление сообщений).

### 2. Сдвиг `[19ED]` на 1 байт в `11F9F` (бегство рабочего) и `20D7E` (гарнизон ИИ, 16 юнитов)

Проверены 16 начальных индексов `s` против `(s + 1) & 0xFF` в живом Unicorn (`LE:1 11F80..11FB4` и `LE:1 20D62..20DCF` над реальной таблицей `DS:297E`):
- **`11F9F` (проклятие Руфина — бегство, шанс 1/4, `8E0E` берёт `[19EB]`+`[19EC]`):** состав бегущих юнитов изменился в **16/16** случаев; число взятых байт `[19EB]`/`[19EC]` сдвинулось в **11/16** случаев.
- **`20D7E` (гарнизон ИИ — случайный выход, шанс 1/8, `20D9E`/`20DAC` берут `[19EB]`+`[19EC]`):** состав вышедших юнитов изменился в **13/16** случаев; число взятых байт `[19EB]`/`[19EC]` сдвинулось в **8/16** случаев.

| `s → s+1` | `11F9F`: бегут (`s` / `s+1`) | `11F9F`: сменили решение | `11F9F`: Δ`[19EB]` | `20D7E`: идут (`s` / `s+1`) | `20D7E`: сменили решение | `20D7E`: Δ`[19EB]` |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| `0 → 1` | `6 / 5` | 7 | -1 | `4 / 3` | 5 | -1 |
| `1 → 2` | `5 / 4` | 7 | -1 | `3 / 2` | 5 | -1 |
| `2 → 3` | `4 / 5` | 7 | +1 | `2 / 3` | 5 | +1 |
| `7 → 8` | `4 / 5` | 7 | +1 | `3 / 4` | 7 | +1 |
| `15 → 16` | `3 / 4` | 7 | +1 | `2 / 3` | 5 | +1 |
| `31 → 32` | `10 / 9` | 7 | -1 | `3 / 2` | 5 | -1 |
| `42 → 43` | `8 / 7` | 9 | -1 | `5 / 5` | 8 | +0 |
| `64 → 65` | `2 / 2` | 4 | +0 | `0 / 0` | 0 | +0 |
| `99 → 100` | `4 / 3` | 5 | -1 | `1 / 1` | 2 | +0 |
| `127 → 128` | `3 / 2` | 5 | -1 | `1 / 1` | 2 | +0 |
| `128 → 129` | `2 / 2` | 4 | +0 | `1 / 1` | 2 | +0 |
| `160 → 161` | `4 / 5` | 9 | +1 | `3 / 4` | 7 | +1 |
| `192 → 193` | `2 / 2` | 4 | +0 | `0 / 0` | 0 | +0 |
| `211 → 212` | `5 / 5` | 8 | +0 | `0 / 0` | 0 | +0 |
| `240 → 241` | `4 / 5` | 7 | +1 | `2 / 3` | 3 | +1 |
| `255 → 0` | `6 / 6` | 8 | +0 | `4 / 4` | 6 | +0 |

### 3. Ответ для порта: нужен ли точный счёт `[19ED]` или достаточно любого

- **Для игры пользователя — достаточно любого** детерминированного счётчика (точный подсчёт всех звуковых/UI вызовов `14188` и кликов `A4A9` **не нужен**): в самом оригинале выключение звука (`[9091]=0`) или лишний клик по интерфейсу уже сдвигает `[19ED]` на десятки байт, а визуально для игрока «бежит каждый 4-й» (`11F9F`) и «выходит каждый 8-й» (`20D7E`) статистически неразличимы. В порте `Skirmish.SoundRandom` (`scripts/Skirmish.cs`) и `SkirmishAi.Random3` (`scripts/SkirmishAi.cs`) делят `_aiRandom3`, а `SkirmishAmbient.AmbientSounds` его не трогает — для игрока это полностью достаточно.
- **Для побитовой сверки с оригиналом (Oracle / `--ai`):** нужен **точный счёт `[19ED]`** (либо синхронная фиксация `[9091]=0`, как в `compare_soak_with_original.py`), потому что сдвиг `[19ED]` даже на 1 байт меняет число срабатываний `11F9F` и `20D7E`, которые **напрямую берут байты из главных рядов боя `[19EB]` и `[19EC]`** (`8E17`/`8E25`, `20D9E`/`20DAC`) и тем самым уводят всю дальнейшую партию.
