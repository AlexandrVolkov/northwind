# Конец миссии и кампании: все пути `[1EC6]` и судьба роста регионов (G142)

Оракул Unicorn: [`tools/mission_outcomes_audit.py`](../tools/mission_outcomes_audit.py) → [`tests/fixtures/mission-outcomes.json`](../tests/fixtures/mission-outcomes.json).

## Итог

- В `NORWIND.EXE` (`LE:1`, `sha256=eb52f043143d763f…`) программно найдено **16** инструкций записи в `[1EC6]` (все 13 из задания G142 плюс 3 сброса/установки в экранах меню `19C7D`, `19CCC`, `1BD90`).
- Единственный вызов `FS:1A3` (`LE:1 11D2E`) во всех файлах `ARMY__00..05.WRK` — **`ARMY__00.WRK:0x3E9`** (шаблон 24 «Выход» карты 10, `mov al, 3`).
- **Единственный достижимый путь победы кампании (`[1EC6] = 3`) в оригинале — выход `ARMY__00:24` на карте 10.** Процедуры `10BD4`, `10ECE` и `110C8` (`11148`) имеют **0 прямых вызовов** и **0 указателей** во всём `NORWIND.EXE` (`prev_byte = 0xC3` `ret`).
- Исполнено в Unicorn: **24** случаев записей в `[1EC6]` + **8** ветвей диспетчера `3221..3302` + **2** прогона таблицы регионов `10CA0 → 10BD4 → 10E19/10FDE → 11CC9 → 1A14E` (**34** случаев всего).
- **Что изменилось для игрока, когда из порта убрали рост регионов (`10BD4` / `110C8`, прежний `CampaignState.Advance`, 26.12):**
  1. Исчезнет ложная победа по 7 регионам (`110C8` мертва в EXE — победа станет только через карту 10, как в оригинале).
  2. Враждующие армии на уже посещённых картах перестанут молча нести потери через `10E19 → 10FDE` при возвращении (без `10BD4` разность `[esi+19E9] - [edi+11]` всегда `0`, в оригинале `10FDE` никогда не вызывается).
  3. На карте кампании (`1A14E..1A60A`) и в диалоге Магуса (`11CC9`, `FS:18B`) **ничего не сломается и не изменится**: оба проверяют только порог `+17 > 1999` (`0x7CF`), а `10BD4` увеличивает `+17` лишь тем, у кого уже `> 1999`.

## 1. Все записи в `[1EC6]` в `NORWIND.LE1` (исполнено в Unicorn)

| Случай | Адрес записи | Вход | `[1EC6]` до → после | Вызовы | Что произошло |
|---|---|---|---|---|---|
| `W01_3198_loop_init` | `0x3198` | `0x3198` | `0x55` → `0x00` | — | mission loop entry resets [1EC6]=0 before 319F |
| `W02a_453C_leader_dies` | `0x453C` | `0x44C0` | `0x00` → `0x00` | `0xA320, 0xEDD5` | dead leader: clears [1974], marks EPI=FF, EDD5(0Eh), [1EC6] stays 0 |
| `W02b_453C_defeat_19ea0` | `0x453C` | `0x44C0` | `0x00` → `0x02` | — | no leader, [1CAD]=-1, [19EA]=0 -> [1EC6]=2 (defeat) |
| `W02c_453C_wait_19ea1` | `0x453C` | `0x44C0` | `0x00` → `0x00` | — | no leader, [1CAD]=-1, [19EA]=1 -> waits, [1EC6]=0 |
| `W03a_9CDF_turn_switch` | `0x9CDF` | `0x9C94` | `0x00` → `0x04` | — | hot-seat [1CAD]=1->0: player 0->1, reload [1CAD]=600, [1EC6]=4 |
| `W03b_9CDF_timer_ticks` | `0x9CDF` | `0x9C94` | `0x00` → `0x00` | — | hot-seat [1CAD]=5->4: stays in mission, [1EC6]=0 |
| `W04_FCA6_load_11h` | `0xFCA6` | `0xFC9C` | `0x01` → `0x00` | — | FC63 reads map index into [1EC5]=7 and clears [1EC6]=0 |
| `W05a_1006D_quickload_ok` | `0x1006D` | `0x10032` | `0x00` → `0x05` | `int21:ah=0x41, int21:ah=0x56, 0xC7AB` | F3 (10032): DOS rename .bak->.sav succeeds -> C7AB + [1EC6]=5 |
| `W05b_1006D_quickload_fail` | `0x1006D` | `0x10032` | `0x00` → `0x00` | `int21:ah=0x41, int21:ah=0x56` | F3 (10032): DOS rename fails (CF=1) -> skips C7AB, [1EC6]=0 |
| `W06_10756_border_leave` | `0x10756` | `0x1073D` | `0x00` → `0x01` | `0xF967` | 103EC halves participant resources (200,150,80)->(100,75,40), clears inventory, sets [1EC6]=1 |
| `W07_11087_catchup_reset` | `0x11087` | `0x11087` | `0x07` → `0x00` | `0x42BB, 0x96CD, 0xD3E5, 0x1E7EA, 0x9BF9, 0x42BB, 0x96CD, 0xD3E5, 0x1E7EA, 0x9BF9` | 11087 resets [1EC6]=0, mutes [9091] during 2 fast-forward steps, restores [9091]=1 |
| `W08a_11148_regions_win` | `0x11148` | `0x110C8` | `0x00` → `0x03` | — | 110C8 (dead in EXE): 7 clear regions + region2 pop=1999 -> [1EC6]=3 |
| `W08b_11148_regions_blocked` | `0x11148` | `0x110C8` | `0x00` → `0x00` | — | 110C8 (dead in EXE): region2 pop=2000 -> [1EC6]=0 |
| `W09a_11316_menu_quit_yes` | `0x11316` | `0x11305` | `0x00` → `0xFF` | `0x111C5` | 11305: menu button 15Eh confirmed (ZF=1) -> EAX=0Ah, [1EC6]=FFh |
| `W09b_11316_menu_quit_no` | `0x11316` | `0x11305` | `0x00` → `0x00` | `0x111C5` | 11305: menu button 15Eh not pressed (ZF=0) -> [1EC6]=0 |
| `W10a_115FE_demo_key_abort` | `0x115FE` | `0x115F4` | `0x00` → `0xFF` | — | 115F4: demo mode key [1C35]=1 -> [1EC6]=FFh |
| `W10b_115FE_demo_no_key` | `0x115FE` | `0x115F4` | `0x00` → `0x00` | — | 115F4: demo mode key [1C35]=0 -> [1EC6]=0 |
| `W11a_11D2E_map10_exit_win` | `0x11D2E` | `ARMY__00.WRK:0x3A9` | `0x00` → `0x03` | `FS:14B, FS:1A3->0x11D2E` | ARMY__00.WRK 3A9 (template 24) area!=0 -> FS:1A3 -> LE1:11D2E sets [1EC6]=3 |
| `W11b_11D2E_map10_exit_empty` | `0x11D2E` | `ARMY__00.WRK:0x3A9` | `0x00` → `0x00` | `FS:14B` | ARMY__00.WRK 3A9 (template 24) area==0 -> skips FS:1A3, [1EC6]=0 |
| `W12_18834_menu_demo_reset` | `0x18834` | `0x18810` | `0x02` → `0x00` | `0x14CFA, 0x3C39` | 18810 demo launch resets [1CB1]=-1, [1CAD]=0, [1EC6]=0 |
| `W13_19953_dialog_confirm_reset` | `0x19953` | `0x19941` | `0x04` → `0x00` | — | 19941 when [9FCD]=1 clears [1EC6]=0 and [A0A7]=FFh |
| `W14_19C7D_victory_screen` | `0x19C7D` | `0x19C6E` | `0x03` → `0x00` | `0x1CE9A` | 19C6E with [1EC6]=3 calls 1CE9A (victory screen) and resets [1EC6]=0 |
| `W15_19CCC_defeat_screen` | `0x19CCC` | `0x19C6E` | `0x02` → `0x00` | `0x14CFA, 0x3C39, 0x1CC83, 0x3DF2, 0x1CBF7, 0x19CD5, 0x14201` | 19C6E with [1EC6]=2 shows defeat screen (1CC83/1CBF7/19CD5) and resets [1EC6]=0 |
| `W16_1BD90_slot_launch_hotseat` | `0x1BD90` | `0x1BD6A` | `0x00` → `0x04` | `0xF9B7, 0xF967` | 1BD6A loads hero [1972]=2, writes 99h header, sets [1EC6]=4 |

## 2. Диспетчер конца кадра `LE:1 3221..3302` (исполнено в Unicorn)

| `[1EC6]` | Сценарий | Куда уходит | Последовательность вызовов | Запись `FA79` |
|---|---|---|---|---|
| `0x00` | `D_00_continue_mission` | `0x319F` | — | — |
| `0x01` | `D_01_map_transition` | `0x316F` | `0x3C61 → 0x15501 → 0x14201 → 0xFAB4 → 0x371B → 0x3321` | — |
| `0x02` | `D_02_defeat` | `RET` | `0x3C61 → 0xFEC6 → 0x14201 → 0x371B → 0x37A8 → 0x15450 → 0x11460` | — |
| `0x03` | `D_03_campaign_victory` | `RET` | `0xFA79 → 0xF967 → 0x3C61 → 0xFEC6 → 0x14201 → 0x371B → 0x37A8 → 0x15450 → 0x11460` | `0x66` |
| `0x04` | `D_04_hotseat_turn_end` | `RET` | `0x3C61 → 0x14201 → 0xFEC6 → 0x371B → 0x37A8 → 0x15450` | — |
| `0x05` | `D_05_quickload_bak` | `0x30E7` | `0x14201 → 0x371B → 0x37A8` | — |
| `0xFF` | `D_FF_quit_to_menu` | `RET` | `0x3C61 → 0xFEC6 → 0x14201 → 0x371B → 0x37A8 → 0x15450 → 0x11460` | — |
| `0x06` | `D_06_unknown_fallback` | `0x319F` | — | — |

## 3. Соответствие значений `[1EC6]` коду порта и проверкам `tests/` (по коду `main`)

| `[1EC6]` | Писатели `LE:1` | Символ порта (проверен в `scripts/`) | Покрытие в `tests/` |
|---|---|---|---|
| `0x00` | 3198, FCA6, 11087, 18834, 19953, 19C7D, 19CCC | `Skirmish.Outcome` (`scripts/Skirmish.cs`) | покрыто (`CampaignStartChecks`, `CampaignRevisitSceneChecks`) |
| `0x01` | 10756 (`103EC`) | `SkirmishMain.CheckBorderCrossing` (`scripts/SkirmishMain.cs`) | покрыто (`CampaignRevisitSceneChecks`, `CampaignFinishChecks`) |
| `0x02` | 453C (`44C0`) | `Skirmish.CheckLeader` (`scripts/SkirmishMessages.cs`) | частично: нет сквозного теста `CheckLeader → LeaveForDefeat → 19C6E` с `FEC6` и меню |
| `0x03` | 11D2E (`ARMY__00.WRK:3E9`), 11148 (`110C8`, 0 вызовов) | `SkirmishMain.CampaignWon` (`scripts/SkirmishMain.cs`) | покрыто (`FaunaChecks.LevelExitChecks`, `MenuChecks`, `CampaignEndingChecks`); лишний вызов `110C8` убран 26.12 |
| `0x04` | 9CDF (`9C57`), 1BD90 (`1BD6A`) | `OriginalMissionRules.TickTurn` (`scripts/OriginalMissionRules.cs`) | нет сценового теста горячего стула (в `SkirmishMain` горячий стул не подключён) |
| `0x05` | 1006D (`10032`) | `SkirmishMain.LoadGame` (`scripts/SkirmishMain.cs`) | в порте клавиши `F8`/`F9` грузят свой журнал, а не `.bak` через `30E7`; нет теста F3/10032 |
| `0xFF` | 11316 (`11305`), 115FE (`115F4`) | `SkirmishMain.ExitMission` (`scripts/SkirmishMain.cs`) | нет сквозного теста выхода из миссии в меню (и `ExitMission` сейчас не вызывает `FEC6` для записи слота `99h`, в отличие от `32DB`) |

## 4. Читатели населения и армий регионов (`[3E87]`): с `10BD4` против без `10BD4` (исполнено в Unicorn)

Все ссылки на `[3E87]` в `LE:1` (11 шт.): `0x3500`, `0x3684`, `0x9DBF`, `0xFF29`, `0xFFC6`, `0x10BF7`, `0x10CBA`, `0x10E4E`, `0x110CA`, `0x1112B`, `0x11CD2`. Прямые вызовы `10BD4`: **0**, `10ECE`: **0**, `110C8`: **0** (перед всеми тремя стоит `0xC3` `ret`).

| Режим | Шагов `10BD4` | `+17` игрока 0 | `+17` врага 3 | `+11` врага 3 | `10E19` зовёт `10FDE`? | Потери `10FDE` | `11CC9` (Магус) | `1A14E` зелёный квадрат |
|---|---:|---:|---:|---:|---|---:|---:|---|
| `without_10bd4_original_exe` | 0 | 5000 | 3000 | 10000 | нет | 0 | 0 | нет |
| `with_10bd4_current_port` | 10 | 5100 | 3100 | 0 | да | 10000 | 0 | нет |

### Кто читает `[3E87]` / `[AFB8]` и что меняется без `10BD4`

- **`10CA0` (`FAB4`, `9D94`)**: пишет снимок текущей миссии в `[3E87]` (в том числе `+11` сила армии `[esi+19E9]` и `+17` население `[esi+19F1]`). Нужна карте кампании и Магусу — **оставлять**.
- **`10E19` → `10E82..10E8D` → `10FDE`**: сравнивает сохранённую силу `[esi+19E9]` с `[edi+11]` в регионе. Без `10BD4` они всегда равны, потери `= 0`, `10FDE` никогда не вызывается (а второй её вызывающий `10ECE` тоже мёртвый код).
- **`11CC9` (`FS:18B`, Магус на карте 5 `ARMY__03.WRK 1B2F/1B8B`)**: считает регионы без врага с `+17 > 0x7CF` (`1999`). `10BD4` меняет `+17` только если оно уже `> 0x7CF` (`cmp [esi+17], 7CFh; jbe`), поэтому результат `11CC9` **не меняется**.
- **Карта кампании (`1A14E`, `1A40B`, `1A553`, `1A60A`)**: проверяет `+17 > 0x7CF` (не меняется) и показывает `+1B` (солдаты), `+1C` (свободные люди), `+4B/+4F/+53` (запасы) и статистику `+5A..+6C` — поля `+11` и `+17` на экране не рисуются.

## 5. Недостающие проверки в `tests/`

1. **Сквозное поражение (`[1EC6] = 2`)**: сейчас `LeaderFeedbackChecks` проверяет только `OriginalMissionRules.CheckLeader` изолированно; нет сценового теста `CheckLeader → LeaveForDefeat → FEC6 → 19C6E` (возврат в меню и экран поражения).
2. **Выход из миссии в главное меню (`[1EC6] = 0xFF`, `11305`)**: нет теста, что выход из миссии пишет слот `FEC6` и возвращает в меню без экрана победы/поражения.
3. **Ложная победа по регионам (`110C8`)**: проверено 26.12 — `campaign-map-scene`, B22: свободные регионы не заканчивают кампанию, чужие армии не растут. Отдельного теста, что возврат на карту не урезает армии через `10FDE`, нет.
4. **Быстрая перезагрузка `F3` (`[1EC6] = 5`, `10032`) и горячий стул (`[1EC6] = 4`, `9CDF`)**: в порте не подключены к сцене (`SkirmishMain` использует `F8`/`F9` для журналов); если не планируются, зафиксировать явно.

<!-- G153:START -->

## 6. Сохранения обычной игры: оригинал (`9D39`, `32DB → FEC6`, `10005`, `10032`) против порта (G153)

Оракул Unicorn: [`tools/saves_in_play_audit.py`](../tools/saves_in_play_audit.py) → [`tests/fixtures/saves-in-play.json`](../tests/fixtures/saves-in-play.json) (**14 случаев**, живое исполнение `LE:1 9D39`, `9D04`, `3221..3302 → FEC6`, `10005`, `10032` и `C7AB` над виртуальной ФС DOS `int 21h`; SHA-256 `NORWIND.EXE`: `eb52f043143d763f…`), тест [`tests/test_saves_in_play.py`](../tests/test_saves_in_play.py). Сверялось с текущим `main` ([`docs/saves-in-play.md`](saves-in-play.md), [`scripts/SkirmishCheckpoints.cs`](../scripts/SkirmishCheckpoints.cs), [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs), [`scripts/OriginalMenus.cs`](../scripts/OriginalMenus.cs)).

### Таблица: действие игрока → оригинал → порт

| Случай | Действие игрока | Оригинал (исполнено в Unicorn) | Порт (`main`, символ) | Итог сверки |
| --- | --- | --- | --- | --- |
| `C01_autosave_4096` | Автосохранение каждые 4096 шагов `[1CA9]` | `9D39 → FEC6`: Пишет `save\game_00 .sav` (`0x11` + `0x99` + регионы `[3E87]`); `.bak` не трогает | `SkirmishMain.Checkpoint`: При смене `Battle.MessageTime >> 12` сдвигает `auto → auto1..auto3` и пишет `auto_NN.sav` (молча, при `WorthKeeping`) | Совпадает по периодичности; порт хранит 4 файла вместо 1 |
| `C02_autosave_skip_4095` | Обычный кадр (`[1CA9] = 4095`, не кратно 4096) | `9D39..9D43`: `test [1CA9], 0xFFF` != 0 → `FEC6` не вызывается, 0 операций DOS | `SkirmishMain.ProcessBody`: `Battle.MessageTime >> 12 == time >> 12` → `Checkpoint()` не вызывается | Совпадает |
| `C03_quit_to_menu_ff` | Выход из миссии в главное меню (`[1EC6] = FFh`) | `322E → 32DB → FEC6`: `3C61` → `FEC6` пишет `game_00 .sav` (`0x11` + `0x99`) → `14201`/`371B`/`37A8`/`15450`/`11460` → выход в меню | `SkirmishMain.ExitMission`: Вызывает `Checkpoint()` (пишет `auto_NN.sav`, если `WorthKeeping`) и `FadeOut` в `menus.tscn`; при закрытии окна `NotificationWMCloseRequest` также зовёт `Checkpoint()` | Совпадает |
| `C04_defeat_original_mode` | Гибель предводителя при выключенном возврате (`[1EC6] = 2`) | `3244 → 32DB → FEC6`: `32DB → FEC6` **перезаписывает** `game_00 .sav` состоянием поражения (`EPI[slot] = FFh`, `0x11` + `0x99`); далее экран `19C6E` | `SkirmishMain.LeaveForDefeat`: `ReturnOnDeath = false`: `CampaignLeaderLost()` пишет `FFh` в `campaign_NN.sav`, `ExitMission()` → `Checkpoint()` **не перезаписывает** `auto_NN.sav` (`WorthKeeping` ложно при `!Hero.Alive`); экран поражения `OriginalMenus.Screen.Defeat` | Отличие: в порте в слоте сундука остаётся живое до-смертное `auto_NN.sav` (в оригинале слот перезаписан поражением) |
| `C05_defeat_return_5min` | Гибель предводителя в обычной игре порта (~10 мин игры) | `3244 → 32DB → FEC6`: Конец кампании (`[1EC6] = 2 → FEC6` + экран поражения `19C6E`) | `SkirmishMain.ReturnFromDeath`: `ReturnOnDeath = true`: `ReturnPoint()` выбирает `auto2_00.sav` (возраст `324.4 с` — ближе всех к 300 с), герой жив, `EPI` не стирается | Исключение по просьбе пользователя (возврат ~5 мин, не ошибка) |
| `C06_defeat_after_autosave` | Гибель предводителя сразу (5 с) после автосохранения | `3244 → 32DB → FEC6`: Конец кампании, `FEC6` перезаписывает `game_00 .sav` поражением | `SkirmishMain.ReturnPoint`: `ReturnPoint()` пропускает свежий `auto_00.sav` (5 с) и выбирает `auto3_00.sav` (`342.6 с`), т. к. `|age − 300|` минимален; если автосохранение одно — грузит его | Корректно защищает от петли гибели сразу после свежего автосохранения |
| `C07_defeat_after_transition` | Гибель предводителя сразу (5 с) после перехода на другую карту | `3244 → 32DB → FEC6`: После `3271 FAB4 → 3321` гибель на новой карте ведёт в `32DB → FEC6` (поражение) | `SkirmishMain.ReturnPoint`: `Arrive`/`ComeBack` пишут `auto_00.sav` новой карты (5 с), но по сквозному `Campaign.Counter` `ReturnPoint()` откатывает на `auto3_00.sav` (карта `1`, `342.9 с` назад) | Корректно возвращает на предыдущую карту вместо петли на входе |
| `C08_victory_map10` | Победа на выходе карты 10 (`[1EC6] = 3`) | `3251 → 32AA → 32DB → FEC6`: `FA79(0x66)` + `F967` → `32DB → FEC6` пишет `0x66`, `0x11` и `0x99` в `game_00 .sav`, затем экран победы `1CE9A` | `SkirmishMain.CampaignWon`: `WriteVictory` (`0x66`) + `Campaign.Write` (`0x99`) в `campaign_NN.sav` → `ExitMission()` (пропускает `Checkpoint()` при `Campaign.State == 3`) → `OriginalMenus.Screen.Victory` | Совпадает по экрану победы; `auto_NN.sav` сохраняет предфинальную точку |
| `C09_f2_save_backup` | Клавиша `F2` (точка возврата в `.bak`) | `9D68 → 10005`: `C7AB` (`.sav → .bak`), затем `DS:2B8` меняется на `.bak`, `FEC6` пишет `0x11` + `0x99` в `game_00 .bak`, имя возвращается в `.sav`; сам `.sav` не меняется | `SkirmishMain.SaveBackup`: Пишет `bak_NN.sav` (`SaveGame(BackupPath, "Точка возврата")`), `auto_NN.sav` не трогает, выводит строку уведомления (примечание: не проверяет `Hero.Alive` / `WorthKeeping`) | Совпадает (мелкое отличие: `SaveBackup` не проверяет `WorthKeeping`) |
| `C10_f3_load_backup_ok` | Клавиша `F3` при наличии `.bak` | `9D77 → 10032 → 3296 → 30E7`: `AH=41h` удаляет `.sav`, `AH=56h` переименовывает `.bak → .sav`, `C7AB` копирует `.sav → .bak` (точку можно грузить повторно), `[1EC6] = 5 → 3296 → 30E7` перезагружает карту | `SkirmishMain.LoadBackup`: `LoadGame(bak_NN.sav)` + `ShiftCheckpoints()` + копия `bak_NN.sav → auto_NN.sav` (`bak` остаётся для повторных `F3`), уведомление | Совпадает |
| `C11_f3_load_backup_missing` | Клавиша `F3`, когда файла `.bak` нет | `9D77 → 10032`: **Ошибка оригинала:** `10048` (`AH=41h`) **удаляет `game_00 .sav` до проверки `.bak`**, затем `10062` (`AH=56h`) возвращает `CF=1`, `[1EC6]` остаётся `0`, но `.sav` на диске уже стёрт! | `SkirmishMain.LoadBackup`: Сначала проверяет `if (!File.Exists(BackupPath))` → выходит с уведомлением «Точки возврата нет», `auto_NN.sav` остаётся цел | Порт безопаснее оригинала (не стирает `auto_NN.sav` при отсутствии `bak`) |
| `C12_f10_save_slot` | Клавиша `F10` в обычной игре | `9D04 → C7AB → FEC6`: Скан-код `0x44`: `C7AB` копирует прежний `game_00 .sav` в `.bak`, затем `FEC6` перезаписывает `game_00 .sav` (`0x11` + `0x99`) | `SkirmishMain.SaveBySlotKey`: При `WorthKeeping`: копирует прежний `auto_NN.sav` в `bak_NN.sav`, вызывает `Checkpoint()` и показывает «Игра сохранена.» | Совпадает |
| `C13_slot_list_continue` | Список слотов в сундуке и продолжение партии | `FEC6 → 0x99 (слот) / FF4A`: Сундук показывает сохранённую партию из `game_00 .sav` (запись `0x99`, имя игрока); `.bak` в списке не виден; клик продолжает с последнего `FEC6` | `OriginalMenus.SlotSave`: Слева «Новая игра», справа «Загрузить: `<Title>`» (`ReadSlotTitles`) для новейшего из `game_NN.sav` (`F5`) и `auto_NN.sav`; `bak_NN.sav` скрыт; клик справа продолжает с выбранного файла | Уточнение: в списке слотов показывается заголовок (`Автосохранение`/`Сохранение`), а не имя героя из `0x99` |
| `C14_new_campaign_clears_slot` | Начало новой кампании в занятом слоте | `1BD6A → F9B7(0x99)`: Запись нового слота пересоздаёт `game_00 .sav` с новой записью `0x99` | `SkirmishMain.Checkpoint`: Новая кампания (`SkirmishMain.cs`) удаляет `auto_NN..auto3_NN.sav`, `campaign_NN.sav` и `bak_NN.sav`, оставляя ручное `game_NN.sav` (`F5`), затем вызывает `Checkpoint()` на старте | Отличие: старое ручное `game_NN.sav` (`F5`) остаётся (после старта свежий `auto_NN.sav` новее его, но `F9` загрузит старую кампанию, если игрок нажмёт `F9` до `F5`) |

### Ключевые наблюдения по итогам сверки

1. **Возврат на ~5 минут назад после гибели предводителя (`ReturnOnDeath = true`)** — осознанное исключение по просьбе пользователя, а не ошибка. Проверка формулы [`SkirmishMain.ReturnPoint`](../scripts/SkirmishCheckpoints.cs) подтверждает корректное поведение в обоих крайних случаях:
   - **Сразу (5 с) после автосохранения (`C06`):** свежий `auto_00.sav` (5 с) пропускается, выбирается более старый файл с минимальным `|возраст − 300 с|` (например `auto3_00.sav`, 342,6 с), а если автосохранение единственное — грузится оно.
   - **Сразу (5 с) после перехода на другую карту (`C07`):** `Arrive`/`ComeBack` сразу пишут `auto_00.sav` новой карты, но сквозной счётчик `Campaign.Counter` позволяет `ReturnPoint()` вернуть игрока на предыдущую карту (342,9 с назад), не запирая в петле гибели у края входа.
2. **Отличие при выключенном возврате (`ReturnOnDeath = false`, `C04`):** в оригинале `3244 → 32DB → FEC6` перезаписывает `game_00 .sav` записью поражения (`EPI = FFh`), а в порте `WorthKeeping` запрещает `Checkpoint()` при `!Hero.Alive` — поэтому `auto_NN.sav` сохраняет живую предсмертную точку и остаётся доступным в списке слотов сундука (`OriginalMenus.SlotSave`).
3. **Защита от бага оригинала на `F3` без `.bak` (`C11`):** в оригинале `LE:1 10048` (`int 21h AH=41h`) удаляет `game_00 .sav` **до** переименования `.bak → .sav` (`10062`), из-за чего `F3` без `.bak` молча стирает текущий `.sav` с диска. Порт (`SkirmishMain.LoadBackup`) сначала проверяет `File.Exists(BackupPath)` и не теряет `auto_NN.sav`.
4. **Мелкие несовпадения в готовом коде (на усмотрение автора):**
   - [`SkirmishMain.SaveBackup`](../scripts/SkirmishCheckpoints.cs) (`F2`) не проверяет `WorthKeeping` (в отличие от `Checkpoint` и `SaveBySlotKey`), поэтому технически позволяет сохранить `.bak` после окончания партии.
   - Новая кампания в занятом слоте (`C14`) очищает `auto..auto3`, `campaign` и `bak`, но оставляет старый ручной `game_NN.sav` (`F5`) — если нажать `F9` раньше `F5`, загрузится прошлая кампания того же слота.
   - В списке слотов сундука ([`OriginalMenus.ReadSlotTitles`](../scripts/OriginalMenus.cs)) показывается заголовок файла (`Автосохранение`/`Сохранение`), а не имя героя из записи `0x99`.

<!-- G153:END -->
