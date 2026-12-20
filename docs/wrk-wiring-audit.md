# G11. Шаблоны WRK: перенесено, но не подключено к схватке

Отчёт сгенерирован автоматически инструментом [wrk_wiring_audit.py](../tools/wrk_wiring_audit.py) по [templates.json](../assets/imported/templates.json), [annotations.json](../data/reverse_engineering/annotations.json), 12 импортированным картам (логика G1 [scenario_load_audit.py](../tools/scenario_load_audit.py)) и сканированию вызовов в `scripts/Skirmish*.cs` (кроме тестов).

## 1. Сводка

- Всего шаблонов в `ARMY__00..05.DAT`: **123** (все 123 имеют пометку `ported` в `annotations.json`).
  - `подключён` (прямой вызов WRK-перевода в `scripts/Skirmish*.cs`): **91**
  - `частично` (ведётся через `BrainHandlers` / обёртку / иной скрипт без полного WRK): **21**
  - `не подключён` (перевод есть в `Original*.cs`, но в `scripts/Skirmish*.cs` не вызывается): **11**
- **Кандидаты на ближайшие срезы (встречаются на 12 импортированных картах):**
  - Полностью не подключены на картах: **3** шаблонов.
  - Подключены частично (без WRK-обёртки или с подменой скрипта) на картах: **15** шаблонов.
  - Не подключены и отсутствуют на 12 картах: **8** шаблонов.

## 2. Кандидаты на ближайшие срезы (встречаются на импортированных картах)

### 2.1. Полностью не подключённые шаблоны на картах

| Армия:шаблон | Имя | Вход WRK | Пометка `annotations.json` | Объектов на картах (загр. G1) | Карты | Пояснение |
|---|---|---|---|---:|---|---|
| `ARMY__01.DAT:15` | Рабочий | `0x0A77` | `army__01-worker-a77` (`ported`) | 5 (5) | 3 | Рабочий орды (A77): OriginalObjectScripts.Worker не вызывается; OreLed/WorkerLed ограничены ARMY__02.DAT |
| `ARMY__01.DAT:20` | Закованный воин | `0x0F64` | `army__01-shackled-f64` (`ported`) | 2 (0) | 2, 22 | Закованный воин (F64): Shackled не вызывается (и не загружается в G1) |
| `ARMY__01.DAT:21` | Тюрьма | `0x0FD1` | `army__01-spawner-def` (`ported`) | 1 (0) | 6 | Тюрьма (FD1, k=28): k>=20 не шагается в SkirmishBuildingScripts (и не загружается в G1) |

### 2.2. Частично подключённые шаблоны на картах (подмена скрипта / без WRK-обёртки)

| Армия:шаблон | Имя | Вход WRK | Пометка `annotations.json` | Объектов на картах (загр. G1) | Карты | Пояснение |
|---|---|---|---|---:|---|---|
| `ARMY__00.DAT:0` | Лагерь | `0x0000` | `army00-camp-0` (`ported`) | 44 (44) | 1, 2, 3, 4, 5, 6, 7, 8, 9, 22 | CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён |
| `ARMY__01.DAT:1` | Лучник | `0x007F` | `army__01-unit-script-7f` (`ported`) | 27 (27) | 3 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:5` | Мавр | `0x0000` | `army__01-unit-script-0` (`ported`) | 10 (10) | 3 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:7` | Всадник | `0x04F0` | `army__01-unit-script-4f0` (`ported`) | 6 (6) | 3 | Через BrainHandlers (CavalryUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:12` | Поджигатель | `0x007F` | `army__01-unit-script-7f` (`ported`) | 12 (12) | 3 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__02.DAT:0` | Ополченец | `0x0000` | `army__02-unit-script-0` (`ported`) | 128 (128) | 1, 2, 4, 5, 7, 8, 9, 21, 22 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:1` | Лучник | `0x007F` | `army__02-unit-script-7f` (`ported`) | 125 (125) | 1, 2, 3, 4, 5, 6, 8, 21 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:14` | Ворота | `0x0D85` | `wrk2-gate-d85` (`ported`) | 12 (12) | 3, 5, 6, 8 | Ворота: SkirmishGates / SkirmishBuildingScripts (k=5/15 исключены из общего цикла стройки) |
| `ARMY__02.DAT:16` | Катапульта | `0x0F86` | `army__02-unit-f86` (`ported`) | 17 (17) | 5, 6, 8 | Через BrainHandlers (CavalryUnitHandlers); Siege / k=20 не вызывается |
| `ARMY__02.DAT:18` | Рыцарь | `0x0000` | `army__02-unit-script-0` (`ported`) | 46 (46) | 3, 5, 6, 8 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:20` | Предводитель | `0x10F1` | `army__02-leader-10f1` (`ported`) | 4 (4) | 1, 7, 9, 21 | Через BrainHandlers (StandardUnitHandlers); Leader / LeaderContinuation не вызывается |
| `ARMY__02.DAT:21` | Всадник | `0x11B4` | `army__02-unit-script-11b4` (`ported`) | 13 (13) | 3, 5 | Через BrainHandlers (CavalryUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:26` | Балиста | `0x1462` | `army02-ballista-1462` (`ported`) | 4 (4) | 5 | Через BrainHandlers (CavalryUnitHandlers); Siege / k=21 не вызывается |
| `ARMY__03.DAT:8` | Ворон | `0x06BA` | `army03-raven-6ba` (`ported`) | 11 (11) | 4, 7, 8, 9 | SkirmishBirds / BirdHandlers ведёт ворона (12B29/12AE1/12BA3); WRK-обёртка OriginalObjectScripts.Raven не вызывается |
| `ARMY__03.DAT:33` | Кувшин+фантом | `0x2C6D` | `army03-jugphantom-2c6d` (`ported`) | 6 (6) | 1, 2, 4, 7, 8, 9 | Кандидат: JugPhantom (спавн фантома) не вызывается; SkirmishContainers обрабатывает как обычный кувшин |

### 2.3. Не подключённые шаблоны, отсутствующие на 12 импортированных картах

| Армия:шаблон | Имя | Вход WRK | Пометка `annotations.json` | Пояснение |
|---|---|---|---|---|
| `ARMY__00.DAT:23` | Выключатель2 | `0x0371` | `army00-switch2-371` (`ported`) | Switch2 не вызывается в Skirmish*.cs |
| `ARMY__01.DAT:16` | Рабочий | `0x0B4F` | `army__01-worker-b4f` (`ported`) | Носильщик орды (B4F): не подключён |
| `ARMY__01.DAT:17` | Рабочий | `0x0C1C` | `army__01-worker-c1c` (`ported`) | Носильщик орды (C1C): не подключён |
| `ARMY__02.DAT:19` | Яма-Ловушка | `0x1078` | `army__02-unit-1078` (`ported`) | Шаблон ARMY__02 1078 (k=22): не подключён |
| `ARMY__03.DAT:6` | Голова рыцаря | `0x0522` | `army03-head-522` (`ported`) | Голова рыцаря (522): OriginalObjectScripts.Head не вызывается |
| `ARMY__03.DAT:32` | Фантом | `0x2BA7` | `army03-phantom32-2ba7` (`ported`) | Скрытый фантом (2BA7): Phantom32 не вызывается |
| `ARMY__03.DAT:35` | Говорящ. лицо | `0x2D52` | `army03-faceb-2d52` (`ported`) | Говорящее лицо (2D52): FaceB не вызывается |
| `ARMY__04.DAT:0` | Вулкан | `0x0000` | `army04-volcano-0` (`ported`) | Вулкан (ARMY__04:0): OriginalVolcano / OriginalVolcanoScript не вызывается |

## 3. Полный реестр всех 123 шаблонов `ARMY__00..05.DAT`

| Армия:шаблон | Имя | Вход WRK | Пометка (`status`) | Статус в схватке | На картах | Пояснение |
|---|---|---|---|---|---:|---|
| `ARMY__00.DAT:0` | Лагерь | `0x0000` | `army00-camp-0` (`ported`) | **частично** | 44 | CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён |
| `ARMY__00.DAT:1` | Выключатель | `0x0052` | `army00-switch-52` (`ported`) | **подключён** | 0 | SkirmishCampaign.TickSwitches → RunSwitch |
| `ARMY__00.DAT:2` | Посох Руфина | `0x0086` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:3` | Посох Ониса | `0x00F1` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:4` | Посох Мирона | `0x00FB` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:5` | Посох Кочета | `0x0105` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:6` | Посох Ирвила | `0x010F` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:7` | Посох Магуса | `0x0120` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:8` | Посох Кевина | `0x0131` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:9` | Посох Гарикa | `0x0142` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:10` | Посох Эфила | `0x0153` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:11` | Синий камень | `0x0164` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:12` | Сиреневый | `0x01F2` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:13` | Розовый | `0x0203` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:14` | Хруст.шар | `0x0214` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:15` | Болезнь | `0x029B` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 1 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:16` | Рукопись 001 | `0x0311` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:17` | Рукопись 010 | `0x0311` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:18` | Рукопись 011 | `0x0311` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:19` | Рукопись 100 | `0x0311` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:20` | Рукопись 101 | `0x0311` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:21` | Рукопись 110 | `0x0311` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:22` | Рукопись 111 | `0x0311` | `army00-staffs-stones-ball-disease-manuscripts-86` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:23` | Выключатель2 | `0x0371` | `army00-switch2-371` (`ported`) | **не подключён** | 0 | Switch2 не вызывается в Skirmish*.cs |
| `ARMY__00.DAT:24` | Выход | `0x03A9` | `army00-exit-3a9` (`ported`) | **подключён** | 2 | SkirmishRockfall → Exit (#927) |
| `ARMY__00.DAT:25` | Красная молния | `0x03F0` | `army00-lightnings-vision-ball-jug-3f0` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:26` | Зеленая молния | `0x046A` | `army00-lightnings-vision-ball-jug-3f0` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:27` | Голубая молния | `0x0477` | `army00-lightnings-vision-ball-jug-3f0` (`ported`) | **подключён** | 0 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:28` | Шар прозрения | `0x0488` | `army00-lightnings-vision-ball-jug-3f0` (`ported`) | **подключён** | 1 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__00.DAT:29` | Кувш. фантома | `0x0499` | `army00-lightnings-vision-ball-jug-3f0` (`ported`) | **подключён** | 7 | SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem |
| `ARMY__01.DAT:0` | Мечник | `0x0000` | `army__01-unit-script-0` (`ported`) | **частично** | 0 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:1` | Лучник | `0x007F` | `army__01-unit-script-7f` (`ported`) | **частично** | 27 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:2` | Замок | `0x00FE` | `army__01-building-fe` (`ported`) | **подключён** | 1 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:3` | Казарма | `0x024D` | `army__01-building-24d` (`ported`) | **подключён** | 1 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:4` | Ферма | `0x0354` | `army__01-building-354` (`ported`) | **подключён** | 7 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:5` | Мавр | `0x0000` | `army__01-unit-script-0` (`ported`) | **частично** | 10 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:6` | Завод | `0x03ED` | `army__01-building-3ed` (`ported`) | **подключён** | 1 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:7` | Всадник | `0x04F0` | `army__01-unit-script-4f0` (`ported`) | **частично** | 6 | Через BrainHandlers (CavalryUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:8` | Забор | `0x0569` | `army__01-fenceA-569` (`ported`) | **подключён** | 98 | SkirmishBuildingScripts.LineScripts → Fence |
| `ARMY__01.DAT:9` | Мост | `0x061E` | `army__01-fenceA-569` (`ported`) | **подключён** | 2 | SkirmishBuildingScripts.LineScripts → Fence |
| `ARMY__01.DAT:10` | Башня | `0x06D4` | `army__01-building-6d4` (`ported`) | **подключён** | 44 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:11` | Ворота | `0x07A0` | `army__01-building-7a0` (`ported`) | **частично** | 0 | Ворота: SkirmishGates / SkirmishBuildingScripts (k=5/15 исключены из общего цикла стройки) |
| `ARMY__01.DAT:12` | Поджигатель | `0x007F` | `army__01-unit-script-7f` (`ported`) | **частично** | 12 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка OriginalObjectScripts.Run не вызывается |
| `ARMY__01.DAT:13` | Лесопилка | `0x0896` | `army__01-building-896` (`ported`) | **подключён** | 1 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:14` | Конюшня | `0x0986` | `army__01-building-986` (`ported`) | **подключён** | 0 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:15` | Рабочий | `0x0A77` | `army__01-worker-a77` (`ported`) | **не подключён** | 5 | Рабочий орды (A77): OriginalObjectScripts.Worker не вызывается; OreLed/WorkerLed ограничены ARMY__02.DAT |
| `ARMY__01.DAT:16` | Рабочий | `0x0B4F` | `army__01-worker-b4f` (`ported`) | **не подключён** | 0 | Носильщик орды (B4F): не подключён |
| `ARMY__01.DAT:17` | Рабочий | `0x0C1C` | `army__01-worker-c1c` (`ported`) | **не подключён** | 0 | Носильщик орды (C1C): не подключён |
| `ARMY__01.DAT:18` | Шатер | `0x0CE3` | `army__01-building-ce3` (`ported`) | **подключён** | 1 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__01.DAT:19` | Заговоренный | `0x0DEF` | `army__01-spawner-def` (`ported`) | **частично** | 0 | Через BrainHandlers (CavalryUnitHandlers); скрипт спавнера DEF (k=26) не шагается |
| `ARMY__01.DAT:20` | Закованный воин | `0x0F64` | `army__01-shackled-f64` (`ported`) | **не подключён** | 2 | Закованный воин (F64): Shackled не вызывается (и не загружается в G1) |
| `ARMY__01.DAT:21` | Тюрьма | `0x0FD1` | `army__01-spawner-def` (`ported`) | **не подключён** | 1 | Тюрьма (FD1, k=28): k>=20 не шагается в SkirmishBuildingScripts (и не загружается в G1) |
| `ARMY__02.DAT:0` | Ополченец | `0x0000` | `army__02-unit-script-0` (`ported`) | **частично** | 128 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:1` | Лучник | `0x007F` | `army__02-unit-script-7f` (`ported`) | **частично** | 125 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:2` | Замок | `0x00FE` | `army__02-building-fe` (`ported`) | **подключён** | 18 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:3` | Казарма | `0x0263` | `army__02-building-263` (`ported`) | **подключён** | 10 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:4` | Лесопилка | `0x0354` | `army__02-building-354` (`ported`) | **подключён** | 11 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:5` | Забор | `0x0454` | `army__02-fenceB1-454` (`ported`) | **подключён** | 485 | SkirmishBuildingScripts.LineScripts → Fence |
| `ARMY__02.DAT:6` | Шахта | `0x0524` | `mine-event-dispatch` (`ported`) | **подключён** | 1 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:7` | Мост | `0x06A1` | `army__02-fenceB2-6a1` (`ported`) | **подключён** | 12 | SkirmishBuildingScripts.LineScripts → Fence |
| `ARMY__02.DAT:8` | Рабочий | `0x09ED` | `ore-worker-dispatch` (`ported`) | **подключён** | 0 | SkirmishActionWorld (OreCarrierHandlers + OriginalOreRules) |
| `ARMY__02.DAT:9` | Ферма | `0x0756` | `farm-event-and-counter` (`ported`) | **подключён** | 98 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:10` | Рабочий | `0x07F5` | `army__02-worker-7f5` (`ported`) | **подключён** | 1 | SkirmishActionWorld (WorkerHandlers + Worker2 AH=0) |
| `ARMY__02.DAT:11` | Рабочий | `0x08FE` | `army__02-worker-8fe` (`ported`) | **подключён** | 0 | SkirmishActionWorld (CarrierHandlers + OriginalCarrierRules) |
| `ARMY__02.DAT:12` | Лаборатория | `0x0ACE` | `wrk2-lab-ace` (`ported`) | **подключён** | 2 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:13` | Башня | `0x0CB9` | `army__02-building-cb9` (`ported`) | **подключён** | 86 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:14` | Ворота | `0x0D85` | `wrk2-gate-d85` (`ported`) | **частично** | 12 | Ворота: SkirmishGates / SkirmishBuildingScripts (k=5/15 исключены из общего цикла стройки) |
| `ARMY__02.DAT:15` | Завод | `0x0E7B` | `army__02-building-e7b` (`ported`) | **подключён** | 10 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:16` | Катапульта | `0x0F86` | `army__02-unit-f86` (`ported`) | **частично** | 17 | Через BrainHandlers (CavalryUnitHandlers); Siege / k=20 не вызывается |
| `ARMY__02.DAT:17` | Поджигатель | `0x007F` | `army__02-unit-script-7f` (`ported`) | **частично** | 0 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:18` | Рыцарь | `0x0000` | `army__02-unit-script-0` (`ported`) | **частично** | 46 | Через BrainHandlers (StandardUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:19` | Яма-Ловушка | `0x1078` | `army__02-unit-1078` (`ported`) | **не подключён** | 0 | Шаблон ARMY__02 1078 (k=22): не подключён |
| `ARMY__02.DAT:20` | Предводитель | `0x10F1` | `army__02-leader-10f1` (`ported`) | **частично** | 4 | Через BrainHandlers (StandardUnitHandlers); Leader / LeaderContinuation не вызывается |
| `ARMY__02.DAT:21` | Всадник | `0x11B4` | `army__02-unit-script-11b4` (`ported`) | **частично** | 13 | Через BrainHandlers (CavalryUnitHandlers); WRK-обёртка AH=0/1/2 не вызывается |
| `ARMY__02.DAT:22` | Конюшня | `0x122D` | `army__02-building-122d` (`ported`) | **подключён** | 4 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:23` | Мельница | `0x131E` | `army__02-building-131e` (`ported`) | **подключён** | 11 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:24` | Церковь | `0x137A` | `army__02-building-131e` (`ported`) | **подключён** | 1 | SkirmishBuildingScripts → OriginalBuildingScripts.Run (по KindOf) |
| `ARMY__02.DAT:25` | Забор | `0x13D6` | `army__02-fenceB3-13d6` (`ported`) | **подключён** | 0 | SkirmishBuildingScripts.LineScripts → Fence |
| `ARMY__02.DAT:26` | Балиста | `0x1462` | `army02-ballista-1462` (`ported`) | **частично** | 4 | Через BrainHandlers (CavalryUnitHandlers); Siege / k=21 не вызывается |
| `ARMY__02.DAT:27` | Непобедимый | `0x154E` | `army__02-script-154e` (`ported`) | **частично** | 0 | Через BrainHandlers (CavalryUnitHandlers); Unit154E (k=23) не вызывается |
| `ARMY__03.DAT:0` | Маг | `0x0000` | `army03-mage0-0` (`ported`) | **подключён** | 0 | SkirmishRufin / SkirmishScenery → OriginalMage0.Step |
| `ARMY__03.DAT:1` | Кувшин | `0x00E4` | `wrk3-jug-e4` (`ported`) | **подключён** | 0 | SkirmishContainers → OriginalContainer.Step |
| `ARMY__03.DAT:2` | Камнепад | `0x0189` | `army03-rockfall-189` (`ported`) | **подключён** | 14 | SkirmishRockfall → Rockfall |
| `ARMY__03.DAT:3` | Фантом | `0x0212` | `wrk3-phantom-212` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalPhantom (но слот 0 карты 1 не грузится по G1) |
| `ARMY__03.DAT:4` | Каменное лицо | `0x02B9` | `army03-face-2b9` (`ported`) | **подключён** | 4 | SkirmishRockfall → Face |
| `ARMY__03.DAT:5` | Каменная стена | `0x03F8` | `army03-wall-3f8` (`ported`) | **подключён** | 16 | SkirmishRockfall → Wall |
| `ARMY__03.DAT:6` | Голова рыцаря | `0x0522` | `army03-head-522` (`ported`) | **не подключён** | 0 | Голова рыцаря (522): OriginalObjectScripts.Head не вызывается |
| `ARMY__03.DAT:7` | Живая елка | `0x0624` | `army03-tree-624` (`ported`) | **подключён** | 27 | SkirmishRockfall → Tree |
| `ARMY__03.DAT:8` | Ворон | `0x06BA` | `army03-raven-6ba` (`ported`) | **частично** | 11 | SkirmishBirds / BirdHandlers ведёт ворона (12B29/12AE1/12BA3); WRK-обёртка OriginalObjectScripts.Raven не вызывается |
| `ARMY__03.DAT:9` | Сундук+сирен. | `0x071A` | `wrk3-chest-71a` (`ported`) | **подключён** | 1 | SkirmishContainers → OriginalContainer.Step |
| `ARMY__03.DAT:10` | Cундук+розов. | `0x07CE` | `wrk3-chest-71a` (`ported`) | **подключён** | 1 | SkirmishContainers → OriginalContainer.Step |
| `ARMY__03.DAT:11` | Сундук+шар | `0x07DF` | `wrk3-chest-71a` (`ported`) | **подключён** | 1 | SkirmishContainers → OriginalContainer.Step |
| `ARMY__03.DAT:12` | Яма-Ловушка | `0x07F0` | `pit-trap-wrk-7f0` (`ported`) | **подключён** | 27 | SkirmishPits → OriginalPit.Step |
| `ARMY__03.DAT:13` | Руфин | `0x08EC` | `wrk3-rufin-8ec` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalRufin.Step |
| `ARMY__03.DAT:14` | Онис | `0x0DBF` | `army03-onis-dbf` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalOnis.Step |
| `ARMY__03.DAT:15` | Ирвил | `0x1297` | `army03-irvil-1297` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalIrvil.Step |
| `ARMY__03.DAT:16` | Мирон | `0x16C8` | `army03-miron-16c8` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalMiron.Step |
| `ARMY__03.DAT:17` | Магус | `0x1A6E` | `army03-magus-1a6e` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalMagus.Step |
| `ARMY__03.DAT:18` | Кевин | `0x1D72` | `army03-kevin-1d72` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalKevin.Step |
| `ARMY__03.DAT:19` | Гарик | `0x1F39` | `army03-garik-1f39` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalGarik.Step |
| `ARMY__03.DAT:20` | Эфил | `0x2111` | `army03-efil-2111` (`ported`) | **подключён** | 1 | SkirmishRufin → OriginalEfil.Step |
| `ARMY__03.DAT:21` | Кочет | `0x2499` | `army03-kochet-2499` (`ported`) | **подключён** | 2 | SkirmishRufin → OriginalKochet.Step |
| `ARMY__03.DAT:22` | Фарих | `0x0000` | `army03-mage0-0` (`ported`) | **подключён** | 1 | SkirmishRufin / SkirmishScenery → OriginalMage0.Step |
| `ARMY__03.DAT:23` | Закир | `0x0000` | `army03-mage0-0` (`ported`) | **подключён** | 1 | SkirmishRufin / SkirmishScenery → OriginalMage0.Step |
| `ARMY__03.DAT:24` | Рукопись 1 | `0x2710` | `army03-manuscripts-2710` (`ported`) | **подключён** | 1 | SkirmishActionWorld → Manuscript |
| `ARMY__03.DAT:25` | Рукопись 2 | `0x2780` | `army03-manuscripts-2710` (`ported`) | **подключён** | 1 | SkirmishActionWorld → Manuscript |
| `ARMY__03.DAT:26` | Рукопись 3 | `0x278D` | `army03-manuscripts-2710` (`ported`) | **подключён** | 1 | SkirmishActionWorld → Manuscript |
| `ARMY__03.DAT:27` | Дракон | `0x279A` | `army03-dragon-279a` (`ported`) | **подключён** | 2 | SkirmishRockfall → Dragon |
| `ARMY__03.DAT:28` | Генератор | `0x29F1` | `army03-generator-29f1` (`ported`) | **подключён** | 13 | SkirmishBirds → Generator |
| `ARMY__03.DAT:29` | Сундук+птицы | `0x2A6B` | `army03-chest-2a6b` (`ported`) | **подключён** | 10 | SkirmishRockfall → Chest |
| `ARMY__03.DAT:30` | Кувшин+золото | `0x2B63` | `army__03-rest-2b63` (`ported`) | **подключён** | 12 | SkirmishContainers / SkirmishPits → OriginalArmy03Effects |
| `ARMY__03.DAT:31` | Яма много. | `0x2B74` | `army__03-rest-2b63` (`ported`) | **подключён** | 55 | SkirmishPits → OriginalArmy03Effects |
| `ARMY__03.DAT:32` | Фантом | `0x2BA7` | `army03-phantom32-2ba7` (`ported`) | **не подключён** | 0 | Скрытый фантом (2BA7): Phantom32 не вызывается |
| `ARMY__03.DAT:33` | Кувшин+фантом | `0x2C6D` | `army03-jugphantom-2c6d` (`ported`) | **частично** | 6 | Кандидат: JugPhantom (спавн фантома) не вызывается; SkirmishContainers обрабатывает как обычный кувшин |
| `ARMY__03.DAT:34` | Говорящее | `0x2D08` | `army03-talking-2d08` (`ported`) | **подключён** | 1 | SkirmishRockfall → Talking |
| `ARMY__03.DAT:35` | Говорящ. лицо | `0x2D52` | `army03-faceb-2d52` (`ported`) | **не подключён** | 0 | Говорящее лицо (2D52): FaceB не вызывается |
| `ARMY__03.DAT:36` | Камнепад | `0x2E19` | `army03-rockfallq-2e19` (`ported`) | **частично** | 0 | SkirmishRockfall грузит 36, но по default вызывает Rockfall вместо RockfallQuest |
| `ARMY__04.DAT:0` | Вулкан | `0x0000` | `army04-volcano-0` (`ported`) | **не подключён** | 0 | Вулкан (ARMY__04:0): OriginalVolcano / OriginalVolcanoScript не вызывается |
| `ARMY__05.DAT:0` | Птица | `0x0000` | `army05-bird-0` (`ported`) | **подключён** | 10 | SkirmishActionWorld.BirdHandlers (12B29/12AE1/12BA3) |
| `ARMY__05.DAT:1` | Генерат. птиц | `0x0070` | `army05-generator-70` (`ported`) | **подключён** | 63 | SkirmishBirds → OriginalFauna.Generator (WRK 70 AH=1) |
| `ARMY__05.DAT:2` | Волк | `0x00EA` | `army05-wolf-ea` (`ported`) | **подключён** | 218 | SkirmishActionWorld.WolfHandlers → OriginalFauna.Hunt |
| `ARMY__05.DAT:3` | Медведь | `0x01A8` | `army05-bear-1a8` (`ported`) | **подключён** | 52 | SkirmishActionWorld.WolfHandlers → OriginalFauna.Hunt |
| `ARMY__05.DAT:4` | Волк | `0x02A2` | `army05-wolf-2a2` (`ported`) | **подключён** | 69 | SkirmishActionWorld.SecondWolfHandlers → OriginalFauna.Hunt |

## 4. Команды воспроизведения

```sh
python3 tools/wrk_wiring_audit.py --write
python3 -m unittest tests/test_wrk_wiring_audit.py -v
```
