# Аудит целостности пометок покрытия (G3)

Отчёт сгенерирован автоматически командой `python3 tools/audit_annotations.py --write`.
Источник: `data/reverse_engineering/annotations.json` (правило объединения статусов — `tools/assembly_database.py:29`, минимум по шкале `unreviewed < partial < verified < ported`).

## Итог

- Всего пометок в `annotations.json`: **2005**
- **Правило 1** (несуществующие пути в `evidence` / `implementation`): **0**
- **Правило 2** (`ported`-код без `implementation` или без теста/фикстуры в `evidence`): **0**
- **Правило 3** (фикстуры `tests/fixtures/*.json` из `evidence`, не используемые ни одним тестом): **8** из 426
- **Правило 4** (пересечения пометок с разными статусами): **171 пар**
  - Потери `ported` из-за перекрытия `partial` (уникальные байты объединения): **4154 Б** (`ARMY__01.WRK`: 24 Б, `ARMY__02.WRK`: 36 Б, `ARMY__03.WRK`: 6 Б, `ARMY__05.WRK`: 12 Б, `LE:1`: 4076 Б)
  - Потери `ported` из-за перекрытия `verified` (уникальные байты объединения): **320 Б** (`LE:1`: 320 Б)
- **Правило 5** (кандидаты «not wired into the skirmish»): **16 пометок**, суммарно **1851 Б**

## Правило 1: пути в `evidence` и `implementation`

Нарушений нет: все пути существуют.

## Правило 2: `ported`-код с `implementation` и тестом/фикстурой

Нарушений нет: у каждой `ported`-пометки кода указаны `implementation` и тест/фикстура в `evidence`.

## Правило 3: неиспользуемые фикстуры `tests/fixtures/*.json`

| Фикстура | Пометки в `annotations.json` |
| --- | --- |
| `tests/fixtures/c81-partial-audit.json` | `gm-c81-063cb-health-gauge`, `gm-c81-06ec1-single-panel`, `gm-c81-08227-action-dispatch`, `gm-c81-0878d-vanish-action`, `gm-c81-0b72d-group-panel-filter` |
| `tests/fixtures/le3-remaining-7gaps.json` | `gm-le3-019be-dip-types-145-152`, `gm-le3-0b8e6-campaign-screen-widgets` |
| `tests/fixtures/le3-strings-remaining.json` | `gm-le3-00000-ui-flag-word`, `gm-le3-00004-ui-flag-byte`, `gm-le3-0000e-ui-state-dword`, `gm-le3-0004c-sound-ui-bytes`, `gm-le3-00438-strings-count-squad`, `gm-le3-004b7-string-turn-transition`, `gm-le3-0079a-army03-obe-and-globals`, `gm-le3-01ffd-strings-alliance`, `gm-le3-0312a-string-peace-forest`, `gm-le3-03237-string-peace-kalach`, `gm-le3-0396d-strings-campaign-events`, `gm-le3-03b4e-string-choose-nation`, `gm-le3-03b84-string-their-offers`, `gm-le3-03bbb-string-our-offers`, `gm-le3-03bf3-string-send-reply`, `gm-le3-03cd1-runtime-globals`, `gm-le3-03d20-runtime-globals`, `gm-le3-04515-strings-item-names`, `gm-le3-09086-audio-runtime-bytes`, `gm-le3-0992e-intro-smk`, `gm-le3-09a80-video-handle`, `gm-le3-09a98-video-runtime-state`, `gm-le3-09b22-video-viewport-state`, `gm-le3-09b36-video-loop-state`, `gm-le3-09b41-video-word-fields`, `gm-le3-0acbc-case-swap-lut`, `gm-le3-0af69-hotseat-setup-state`, `gm-le3-0b528-setup-strings-and-ff-pad`, `gm-le3-0e26b-victory-pad-10`, `gm-le3-0e36b-victory-pad-11`, `gm-le3-0e46b-victory-pad-12`, `gm-le3-0e577-victory-pad-13`, `gm-le3-0e677-victory-pad-14`, `gm-le3-0e78e-victory-pad-15`, `gm-le3-0e88e-victory-pad-16`, `gm-le3-0e98e-victory-pad-17`, `gm-le3-0ea8e-victory-pad-18`, `gm-le3-0eb8e-victory-pad-19`, `gm-le3-0f0eb-ai-fort-ptrs` |
| `tests/fixtures/le3-tables-audit.json` | `gm-le3-04f0-pointer-work-fields`, `gm-le3-07d4-widget-queue-aux`, `gm-le3-07f2-widget-queue-slots`, `gm-le3-0dce-widget-queue-end`, `gm-le3-0dd4-diplomacy-reaction-table`, `gm-le3-3cfc-save-stream-state`, `gm-le3-3d45-ai-formations`, `gm-le3-3e83-region-snapshot-ptrs`, `gm-le3-4168-demo-playback-state`, `gm-le3-4790-heading-step-table`, `gm-le3-47d0-ail3dig-driver-0`, `gm-le3-52e4-ail3dig-driver-1`, `gm-le3-5daf-ail3dig-driver-2`, `gm-le3-69e4-audio-dispatch-table`, `gm-le3-6ba7-mapfx-and-sfx-config`, `gm-le3-6bf9-mixer-channel-state`, `gm-le3-70a6-sfx-voice-slots`, `gm-le3-908d-game-and-audio-settings`, `gm-le3-993c-palette-scale-table`, `gm-le3-9f75-smacker-and-ui-globals`, `gm-le3-a0ac-save-slot-directory`, `gm-le3-b50e-hotseat-player-roster`, `gm-le3-b8ba-turn-banner-and-startup-spr`, `gm-le3-c94f-region-stat-labels`, `gm-le3-d949-victory-screen-entries`, `gm-le3-da75-stats-screen-widgets`, `gm-le3-ecfc-ai-pre-participant-vars`, `gm-le3-ed24-ai-squad-cursor`, `gm-le3-ed31-ai-coord-scratch`, `gm-le3-f02e-ai-squad-messages`, `gm-le3-f06a-ai-squad-jump-tables`, `gm-le3-f0e6-ai-army-classes`, `gm-le3-f0f8-ai-fortifications`, `gm-le3-f149-ai-build-scratch` |
| `tests/fixtures/world-step-forest.json` | `gm-c81-08585-forestry-work`, `gm-c81-09210-motion-dispatch` |
| `tests/fixtures/world-step-militia.json` | `gm-c81-08227-action-dispatch`, `gm-c81-090e9-unit-vitals` |
| `tests/fixtures/world-step-mine-workers.json` | `gm-c81-08f70-worker-approach` |
| `tests/fixtures/world-step-squad-combat.json` | `gm-c81-093ad-strike-init`, `gm-c81-0945c-strike-effect-args` |

## Правило 4: пересечения пометок с разными статусами

### Сводка по пометкам, снижающим `ported`

| Модуль | Пометка | Статус | Перекрытых байт `ported` |
| --- | --- | --- | ---: |
| `LE:1` | `route-search-state-machine` | `partial` | 1321 |
| `LE:1` | `cx-c101-real-map-read` | `partial` | 611 |
| `LE:1` | `cx-c101-empty-world-init` | `partial` | 454 |
| `LE:1` | `gm-c81-09210-motion-dispatch` | `verified` | 236 |
| `LE:1` | `worker-animation-dispatch` | `partial` | 236 |
| `LE:1` | `gm-c81-08f70-worker-approach` | `verified` | 191 |
| `LE:1` | `worker-approach` | `partial` | 191 |
| `LE:1` | `route-prepare` | `partial` | 162 |
| `LE:1` | `gm-c81-0878d-vanish-action` | `verified` | 142 |
| `LE:1` | `le1-vanish-action-878d` | `partial` | 142 |
| `LE:1` | `gm-c81-093ad-strike-init` | `verified` | 124 |
| `LE:1` | `worker-strike-init` | `partial` | 124 |
| `LE:1` | `cx-c27-watcom-runtime-banner` | `verified` | 120 |
| `LE:1` | `cx-c101-full-map-load` | `partial` | 90 |
| `LE:1` | `gm-c81-06ec1-single-panel` | `verified` | 87 |
| `LE:1` | `single-command-panel` | `partial` | 87 |
| `LE:1` | `forestry-work` | `partial` | 71 |
| `LE:1` | `gm-c81-08585-forestry-work` | `verified` | 71 |
| `LE:1` | `gm-c81-0945c-strike-effect-args` | `verified` | 60 |
| `LE:1` | `timing-418a` | `verified` | 60 |
| `LE:1` | `worker-strike-effect-args` | `partial` | 60 |
| `LE:1` | `gm-c81-090e9-unit-vitals` | `verified` | 59 |
| `LE:1` | `worker-common-update` | `partial` | 59 |
| `LE:1` | `gm-c81-0b72d-group-panel-filter` | `verified` | 55 |
| `LE:1` | `group-command-panel-filter` | `partial` | 55 |
| `LE:1` | `gm-c81-063cb-health-gauge` | `verified` | 44 |
| `LE:1` | `health-gauge-color` | `partial` | 44 |
| `LE:1` | `gm-c81-08227-action-dispatch` | `verified` | 40 |
| `LE:1` | `worker-action-dispatch` | `partial` | 40 |
| `LE:1` | `cx-c27-digits-14ab` | `verified` | 37 |
| `LE:1` | `cx-c27-digits-1547` | `verified` | 37 |
| `LE:1` | `timing-41c6` | `verified` | 37 |
| `LE:1` | `cx-c42-pad-2473` | `verified` | 13 |
| `LE:1` | `cx-c42-pad-3` | `verified` | 13 |
| `LE:1` | `cx-c75-12fce` | `partial` | 7 |
| `LE:1` | `cx-c75-1430d` | `partial` | 7 |
| `LE:1` | `cx-c75-1449a` | `partial` | 7 |
| `LE:1` | `cx-c75-176d5` | `partial` | 7 |
| `LE:1` | `cx-c75-176f3` | `partial` | 7 |
| `LE:1` | `cx-c75-1ed5f` | `partial` | 7 |
| `LE:1` | `cx-c75-1f0b3` | `partial` | 7 |
| `LE:1` | `cx-c75-4930` | `partial` | 7 |
| `ARMY__01.WRK` | `cx-c76-01-557` | `partial` | 6 |
| `ARMY__01.WRK` | `cx-c76-01-67` | `partial` | 6 |
| `ARMY__01.WRK` | `cx-c76-01-e6` | `partial` | 6 |
| `ARMY__01.WRK` | `cx-c76-01-f52` | `partial` | 6 |
| `ARMY__02.WRK` | `cx-c76-02-1066` | `partial` | 6 |
| `ARMY__02.WRK` | `cx-c76-02-121b` | `partial` | 6 |
| `ARMY__02.WRK` | `cx-c76-02-153c` | `partial` | 6 |
| `ARMY__02.WRK` | `cx-c76-02-160b` | `partial` | 6 |
| `ARMY__02.WRK` | `cx-c76-02-67` | `partial` | 6 |
| `ARMY__02.WRK` | `cx-c76-02-e6` | `partial` | 6 |
| `ARMY__03.WRK` | `cx-c76-03-708` | `partial` | 6 |
| `ARMY__05.WRK` | `cx-c76-05-2f1` | `partial` | 6 |
| `ARMY__05.WRK` | `cx-c76-05-5e` | `partial` | 6 |
| `LE:1` | `cx-c27-exit-658` | `verified` | 6 |
| `LE:1` | `cx-c75-112de` | `partial` | 6 |
| `LE:1` | `cx-c75-123f9` | `partial` | 6 |
| `LE:1` | `cx-c75-1242a` | `partial` | 6 |
| `LE:1` | `cx-c75-12462` | `partial` | 6 |
| `LE:1` | `cx-c75-1256` | `partial` | 6 |
| `LE:1` | `cx-c75-125c` | `partial` | 6 |
| `LE:1` | `cx-c75-126e` | `partial` | 6 |
| `LE:1` | `cx-c75-1274` | `partial` | 6 |
| `LE:1` | `cx-c75-134bc` | `partial` | 6 |
| `LE:1` | `cx-c75-134cb` | `partial` | 6 |
| `LE:1` | `cx-c75-134ec` | `partial` | 6 |
| `LE:1` | `cx-c75-1422c` | `partial` | 6 |
| `LE:1` | `cx-c75-176be` | `partial` | 6 |
| `LE:1` | `cx-c75-1771a` | `partial` | 6 |
| `LE:1` | `cx-c75-17744` | `partial` | 6 |
| `LE:1` | `cx-c75-1774f` | `partial` | 6 |
| `LE:1` | `cx-c75-1775d` | `partial` | 6 |
| `LE:1` | `cx-c75-1776b` | `partial` | 6 |
| `LE:1` | `cx-c75-17779` | `partial` | 6 |
| `LE:1` | `cx-c75-17797` | `partial` | 6 |
| `LE:1` | `cx-c75-177bd` | `partial` | 6 |
| `LE:1` | `cx-c75-41de` | `partial` | 6 |
| `LE:1` | `cx-c75-4346` | `partial` | 6 |
| `LE:1` | `cx-c75-8255` | `partial` | 6 |
| `LE:1` | `cx-c75-970a` | `partial` | 6 |
| `LE:1` | `cx-c75-97a6` | `partial` | 6 |
| `LE:1` | `cx-c75-a866` | `partial` | 6 |
| `LE:1` | `cx-c75-af7d` | `partial` | 6 |
| `LE:1` | `cx-c75-c8c1` | `partial` | 6 |
| `LE:1` | `cx-c75-d17` | `partial` | 6 |
| `LE:1` | `cx-c75-d196` | `partial` | 6 |
| `LE:1` | `cx-c75-d1b4` | `partial` | 6 |
| `LE:1` | `cx-c75-d3d2` | `partial` | 6 |
| `LE:1` | `cx-c75-824` | `partial` | 4 |
| `LE:1` | `cx-c75-8e6` | `partial` | 4 |
| `LE:1` | `cx-c75-8ff` | `partial` | 4 |
| `LE:1` | `cx-c75-91d` | `partial` | 4 |
| `LE:1` | `cx-c75-948` | `partial` | 4 |
| `LE:1` | `cx-c75-97b` | `partial` | 4 |
| `LE:1` | `cx-c75-99c` | `partial` | 4 |
| `LE:1` | `cx-c75-9bb` | `partial` | 4 |
| `LE:1` | `cx-c75-9f4` | `partial` | 4 |
| `LE:1` | `cx-c75-123b6` | `partial` | 3 |
| `LE:1` | `cx-c75-12542` | `partial` | 3 |
| `LE:1` | `cx-c75-18ecb` | `partial` | 3 |
| `LE:1` | `cx-c75-1905b` | `partial` | 3 |
| `LE:1` | `cx-c75-1a8bf` | `partial` | 3 |
| `LE:1` | `cx-c75-1a8cc` | `partial` | 3 |
| `LE:1` | `cx-c75-1b5a3` | `partial` | 3 |
| `LE:1` | `cx-c75-1c6ef` | `partial` | 3 |
| `LE:1` | `cx-c75-df1e` | `partial` | 3 |
| `LE:1` | `cx-c75-e561` | `partial` | 3 |
| `LE:1` | `cx-c75-ee2a` | `partial` | 3 |
| `LE:1` | `cx-c75-16a84` | `partial` | 2 |
| `LE:1` | `cx-c75-5e7` | `partial` | 2 |
| `LE:1` | `cx-c75-637` | `partial` | 2 |
| `LE:1` | `cx-c42-pad-11bdf` | `verified` | 1 |
| `LE:1` | `cx-c42-pad-1cb` | `verified` | 1 |
| `LE:1` | `cx-c42-pad-5a9` | `verified` | 1 |

### Все пары пересечений разных статусов

| Модуль | Адрес пересечения | Байт | Пометка A | Пометка B | Потеря `ported` от `partial` |
| --- | --- | ---: | --- | --- | ---: |
| `ARMY__01.WRK` | `0x67..0x6d` | 6 | `army__01-unit-script-0` (`ported`) | `cx-c76-01-67` (`partial`) | 6 |
| `ARMY__01.WRK` | `0xe6..0xec` | 6 | `army__01-unit-script-7f` (`ported`) | `cx-c76-01-e6` (`partial`) | 6 |
| `ARMY__01.WRK` | `0x557..0x55d` | 6 | `army__01-unit-script-4f0` (`ported`) | `cx-c76-01-557` (`partial`) | 6 |
| `ARMY__01.WRK` | `0xf52..0xf58` | 6 | `army__01-spawner-def` (`ported`) | `cx-c76-01-f52` (`partial`) | 6 |
| `ARMY__02.WRK` | `0x67..0x6d` | 6 | `army__02-unit-script-0` (`ported`) | `cx-c76-02-67` (`partial`) | 6 |
| `ARMY__02.WRK` | `0xe6..0xec` | 6 | `army__02-unit-script-7f` (`ported`) | `cx-c76-02-e6` (`partial`) | 6 |
| `ARMY__02.WRK` | `0x1066..0x106c` | 6 | `army02-catapult-f86` (`ported`) | `cx-c76-02-1066` (`partial`) | 6 |
| `ARMY__02.WRK` | `0x121b..0x1221` | 6 | `army__02-unit-script-11b4` (`ported`) | `cx-c76-02-121b` (`partial`) | 6 |
| `ARMY__02.WRK` | `0x153c..0x1542` | 6 | `army02-ballista-1462` (`ported`) | `cx-c76-02-153c` (`partial`) | 6 |
| `ARMY__02.WRK` | `0x153c..0x1542` | 6 | `army__02-unit-1462` (`ported`) | `cx-c76-02-153c` (`partial`) | 6 |
| `ARMY__02.WRK` | `0x160b..0x1611` | 6 | `army__02-script-154e` (`ported`) | `cx-c76-02-160b` (`partial`) | 6 |
| `ARMY__03.WRK` | `0x708..0x70e` | 6 | `cx-c60-705` (`ported`) | `cx-c76-03-708` (`partial`) | 6 |
| `ARMY__05.WRK` | `0x5e..0x64` | 6 | `army05-bird-0` (`ported`) | `cx-c76-05-5e` (`partial`) | 6 |
| `ARMY__05.WRK` | `0x2f1..0x2f7` | 6 | `army05-wolf-2a2` (`ported`) | `cx-c76-05-2f1` (`partial`) | 6 |
| `LE:1` | `0x3..0x10` | 13 | `cx-c42-pad-3` (`verified`) | `cx-c59-3` (`ported`) | 0 |
| `LE:1` | `0x1cb..0x1cc` | 1 | `cx-c42-pad-1cb` (`verified`) | `cx-c59-1cb` (`ported`) | 0 |
| `LE:1` | `0x1ce..0x246` | 120 | `cx-c27-watcom-runtime-banner` (`verified`) | `cx-c59-1ce` (`ported`) | 0 |
| `LE:1` | `0x5a9..0x5aa` | 1 | `cx-c42-pad-5a9` (`verified`) | `cx-c59-5a9` (`ported`) | 0 |
| `LE:1` | `0x5e7..0x5e9` | 2 | `cx-c34-5aa` (`ported`) | `cx-c75-5e7` (`partial`) | 2 |
| `LE:1` | `0x637..0x639` | 2 | `le1-block-g05a9-5f5` (`ported`) | `cx-c75-637` (`partial`) | 2 |
| `LE:1` | `0x658..0x65e` | 6 | `cx-c27-exit-658` (`verified`) | `cx-c59-658` (`ported`) | 0 |
| `LE:1` | `0x824..0x828` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-824` (`partial`) | 4 |
| `LE:1` | `0x8e6..0x8ea` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-8e6` (`partial`) | 4 |
| `LE:1` | `0x8ff..0x903` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-8ff` (`partial`) | 4 |
| `LE:1` | `0x91d..0x921` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-91d` (`partial`) | 4 |
| `LE:1` | `0x948..0x94c` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-948` (`partial`) | 4 |
| `LE:1` | `0x97b..0x97f` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-97b` (`partial`) | 4 |
| `LE:1` | `0x99c..0x9a0` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-99c` (`partial`) | 4 |
| `LE:1` | `0x9bb..0x9bf` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-9bb` (`partial`) | 4 |
| `LE:1` | `0x9f4..0x9f8` | 4 | `le1-block-g0785-785` (`ported`) | `cx-c75-9f4` (`partial`) | 4 |
| `LE:1` | `0xd17..0xd1d` | 6 | `cx-c75-d17` (`partial`) | `le1-block-g0d17-d17` (`ported`) | 6 |
| `LE:1` | `0x1256..0x125c` | 6 | `le1-block-gb94-1253` (`ported`) | `cx-c75-1256` (`partial`) | 6 |
| `LE:1` | `0x125c..0x1262` | 6 | `le1-block-gb94-1253` (`ported`) | `cx-c75-125c` (`partial`) | 6 |
| `LE:1` | `0x126e..0x1274` | 6 | `cx-c42-126b` (`ported`) | `cx-c75-126e` (`partial`) | 6 |
| `LE:1` | `0x1274..0x127a` | 6 | `cx-c42-126b` (`ported`) | `cx-c75-1274` (`partial`) | 6 |
| `LE:1` | `0x126e..0x1274` | 6 | `le1-block-g126c` (`ported`) | `cx-c75-126e` (`partial`) | 6 |
| `LE:1` | `0x1274..0x127a` | 6 | `le1-block-g126c` (`ported`) | `cx-c75-1274` (`partial`) | 6 |
| `LE:1` | `0x14ab..0x14d0` | 37 | `cx-c27-digits-14ab` (`verified`) | `cx-c59-14ab` (`ported`) | 0 |
| `LE:1` | `0x1547..0x156c` | 37 | `cx-c27-digits-1547` (`verified`) | `cx-c59-1547` (`ported`) | 0 |
| `LE:1` | `0x2473..0x2480` | 13 | `cx-c42-pad-2473` (`verified`) | `cx-c59-2473` (`ported`) | 0 |
| `LE:1` | `0x2480..0x2481` | 1 | `cx-c42-2480` (`ported`) | `cx-c101-empty-world-init` (`partial`) | 1 |
| `LE:1` | `0x2481..0x2646` | 453 | `cx-c101-empty-world-init` (`partial`) | `le1-block-g2481-2481` (`ported`) | 453 |
| `LE:1` | `0x2d9e..0x2df8` | 90 | `le1-block-rest-2cda` (`ported`) | `cx-c101-full-map-load` (`partial`) | 90 |
| `LE:1` | `0x418a..0x41c6` | 60 | `le1-block-g40c4-418a` (`ported`) | `timing-418a` (`verified`) | 0 |
| `LE:1` | `0x41c6..0x41eb` | 37 | `timing-41c6` (`verified`) | `cx-c42-41c6` (`ported`) | 0 |
| `LE:1` | `0x41de..0x41e4` | 6 | `timing-41c6` (`verified`) | `cx-c75-41de` (`partial`) | 0 |
| `LE:1` | `0x41de..0x41e4` | 6 | `cx-c42-41c6` (`ported`) | `cx-c75-41de` (`partial`) | 6 |
| `LE:1` | `0x4346..0x434c` | 6 | `le1-object-cycle-42bb` (`ported`) | `cx-c75-4346` (`partial`) | 6 |
| `LE:1` | `0x4346..0x434c` | 6 | `update-traversal` (`ported`) | `cx-c75-4346` (`partial`) | 6 |
| `LE:1` | `0x4346..0x434c` | 6 | `wrk-callback-dispatch` (`ported`) | `cx-c75-4346` (`partial`) | 6 |
| `LE:1` | `0x4930..0x4937` | 7 | `le1-minimap-486d` (`ported`) | `cx-c75-4930` (`partial`) | 7 |
| `LE:1` | `0x63cb..0x63f7` | 44 | `gm-c81-063cb-health-gauge` (`verified`) | `health-gauge-color` (`partial`) | 0 |
| `LE:1` | `0x63cb..0x63f7` | 44 | `gm-c81-063cb-health-gauge` (`verified`) | `le1-ui-health-63cb` (`ported`) | 0 |
| `LE:1` | `0x63cb..0x63f7` | 44 | `health-gauge-color` (`partial`) | `le1-ui-health-63cb` (`ported`) | 44 |
| `LE:1` | `0x6ec1..0x6f18` | 87 | `gm-c81-06ec1-single-panel` (`verified`) | `le1-unit-actions-6ec1` (`ported`) | 0 |
| `LE:1` | `0x6ec1..0x6f18` | 87 | `gm-c81-06ec1-single-panel` (`verified`) | `single-command-panel` (`partial`) | 0 |
| `LE:1` | `0x6ec1..0x6f18` | 87 | `le1-unit-actions-6ec1` (`ported`) | `single-command-panel` (`partial`) | 87 |
| `LE:1` | `0x73f5..0x7497` | 162 | `cx-c81-73f5` (`ported`) | `route-prepare` (`partial`) | 162 |
| `LE:1` | `0x73f5..0x7497` | 162 | `route-prepare` (`partial`) | `le1-block-g73f5-73f5` (`ported`) | 162 |
| `LE:1` | `0x7497..0x79c0` | 1321 | `le1-block-g73f5-73f5` (`ported`) | `route-search-state-machine` (`partial`) | 1321 |
| `LE:1` | `0x8227..0x824f` | 40 | `gm-c81-08227-action-dispatch` (`verified`) | `worker-action-dispatch` (`partial`) | 0 |
| `LE:1` | `0x8227..0x824f` | 40 | `gm-c81-08227-action-dispatch` (`verified`) | `le1-unit-actions-8227` (`ported`) | 0 |
| `LE:1` | `0x8227..0x824f` | 40 | `worker-action-dispatch` (`partial`) | `le1-unit-actions-8227` (`ported`) | 40 |
| `LE:1` | `0x8255..0x825b` | 6 | `le1-unit-actions-8227` (`ported`) | `cx-c75-8255` (`partial`) | 6 |
| `LE:1` | `0x8585..0x85cc` | 71 | `le1-unit-actions-84aa` (`ported`) | `forestry-work` (`partial`) | 71 |
| `LE:1` | `0x8585..0x85cc` | 71 | `le1-unit-actions-84aa` (`ported`) | `gm-c81-08585-forestry-work` (`verified`) | 0 |
| `LE:1` | `0x8585..0x85cc` | 71 | `forestry-work` (`partial`) | `gm-c81-08585-forestry-work` (`verified`) | 0 |
| `LE:1` | `0x8585..0x85cc` | 71 | `forestry-work` (`partial`) | `cx-c71-harvest` (`ported`) | 71 |
| `LE:1` | `0x8585..0x85cc` | 71 | `gm-c81-08585-forestry-work` (`verified`) | `cx-c71-harvest` (`ported`) | 0 |
| `LE:1` | `0x878d..0x881b` | 142 | `gm-c81-0878d-vanish-action` (`verified`) | `le1-unit-actions-878d` (`ported`) | 0 |
| `LE:1` | `0x878d..0x881b` | 142 | `gm-c81-0878d-vanish-action` (`verified`) | `le1-vanish-action-878d` (`partial`) | 0 |
| `LE:1` | `0x878d..0x881b` | 142 | `le1-unit-actions-878d` (`ported`) | `le1-vanish-action-878d` (`partial`) | 142 |
| `LE:1` | `0x8f70..0x902f` | 191 | `cx-c71-approach` (`ported`) | `gm-c81-08f70-worker-approach` (`verified`) | 0 |
| `LE:1` | `0x8f70..0x902f` | 191 | `cx-c71-approach` (`ported`) | `worker-approach` (`partial`) | 191 |
| `LE:1` | `0x8f70..0x902f` | 191 | `gm-c81-08f70-worker-approach` (`verified`) | `le1-unit-actions-8f70` (`ported`) | 0 |
| `LE:1` | `0x8f70..0x902f` | 191 | `gm-c81-08f70-worker-approach` (`verified`) | `worker-approach` (`partial`) | 0 |
| `LE:1` | `0x8f70..0x902f` | 191 | `le1-unit-actions-8f70` (`ported`) | `worker-approach` (`partial`) | 191 |
| `LE:1` | `0x90e9..0x9124` | 59 | `gm-c81-090e9-unit-vitals` (`verified`) | `worker-common-update` (`partial`) | 0 |
| `LE:1` | `0x90e9..0x9124` | 59 | `gm-c81-090e9-unit-vitals` (`verified`) | `cx-c71-vitals` (`ported`) | 0 |
| `LE:1` | `0x90e9..0x9124` | 59 | `gm-c81-090e9-unit-vitals` (`verified`) | `unit-vitals-prefix` (`ported`) | 0 |
| `LE:1` | `0x90e9..0x9124` | 59 | `worker-common-update` (`partial`) | `cx-c71-vitals` (`ported`) | 59 |
| `LE:1` | `0x90e9..0x9124` | 59 | `worker-common-update` (`partial`) | `unit-vitals-prefix` (`ported`) | 59 |
| `LE:1` | `0x9210..0x92fc` | 236 | `cx-c71-dispatch` (`ported`) | `gm-c81-09210-motion-dispatch` (`verified`) | 0 |
| `LE:1` | `0x9210..0x92fc` | 236 | `cx-c71-dispatch` (`ported`) | `worker-animation-dispatch` (`partial`) | 236 |
| `LE:1` | `0x9210..0x92fc` | 236 | `gm-c81-09210-motion-dispatch` (`verified`) | `worker-animation-dispatch` (`partial`) | 0 |
| `LE:1` | `0x9210..0x92fc` | 236 | `gm-c81-09210-motion-dispatch` (`verified`) | `le1-unit-motion-9210` (`ported`) | 0 |
| `LE:1` | `0x9210..0x92fc` | 236 | `worker-animation-dispatch` (`partial`) | `le1-unit-motion-9210` (`ported`) | 236 |
| `LE:1` | `0x93ad..0x9429` | 124 | `le1-unit-motion-9210` (`ported`) | `gm-c81-093ad-strike-init` (`verified`) | 0 |
| `LE:1` | `0x93ad..0x9429` | 124 | `le1-unit-motion-9210` (`ported`) | `worker-strike-init` (`partial`) | 124 |
| `LE:1` | `0x945c..0x9498` | 60 | `le1-unit-motion-9210` (`ported`) | `gm-c81-0945c-strike-effect-args` (`verified`) | 0 |
| `LE:1` | `0x945c..0x9498` | 60 | `le1-unit-motion-9210` (`ported`) | `worker-strike-effect-args` (`partial`) | 60 |
| `LE:1` | `0x93ad..0x9429` | 124 | `cx-c71-swing` (`ported`) | `gm-c81-093ad-strike-init` (`verified`) | 0 |
| `LE:1` | `0x93ad..0x9429` | 124 | `cx-c71-swing` (`ported`) | `worker-strike-init` (`partial`) | 124 |
| `LE:1` | `0x93ad..0x9429` | 124 | `gm-c81-093ad-strike-init` (`verified`) | `worker-strike-init` (`partial`) | 0 |
| `LE:1` | `0x93df..0x9406` | 39 | `gm-c81-093ad-strike-init` (`verified`) | `swing-object-target` (`ported`) | 0 |
| `LE:1` | `0x93df..0x9406` | 39 | `worker-strike-init` (`partial`) | `swing-object-target` (`ported`) | 39 |
| `LE:1` | `0x945c..0x9498` | 60 | `cx-c71-impact` (`ported`) | `gm-c81-0945c-strike-effect-args` (`verified`) | 0 |
| `LE:1` | `0x945c..0x9498` | 60 | `cx-c71-impact` (`ported`) | `worker-strike-effect-args` (`partial`) | 60 |
| `LE:1` | `0x945c..0x9498` | 60 | `gm-c81-0945c-strike-effect-args` (`verified`) | `worker-strike-effect-args` (`partial`) | 0 |
| `LE:1` | `0x970a..0x9710` | 6 | `le1-effect-pool-96cd` (`ported`) | `cx-c75-970a` (`partial`) | 6 |
| `LE:1` | `0x97a6..0x97ac` | 6 | `le1-effect-pool-96cd` (`ported`) | `cx-c75-97a6` (`partial`) | 6 |
| `LE:1` | `0xa866..0xa86c` | 6 | `castle-create-outer` (`ported`) | `cx-c75-a866` (`partial`) | 6 |
| `LE:1` | `0xa866..0xa86c` | 6 | `le1-object-allocator-a758` (`ported`) | `cx-c75-a866` (`partial`) | 6 |
| `LE:1` | `0xaf7d..0xaf83` | 6 | `build-check-af07` (`ported`) | `cx-c75-af7d` (`partial`) | 6 |
| `LE:1` | `0xb72d..0xb764` | 55 | `le1-unit-actions-b6f1` (`ported`) | `gm-c81-0b72d-group-panel-filter` (`verified`) | 0 |
| `LE:1` | `0xb72d..0xb764` | 55 | `le1-unit-actions-b6f1` (`ported`) | `group-command-panel-filter` (`partial`) | 55 |
| `LE:1` | `0xb72d..0xb764` | 55 | `gm-c81-0b72d-group-panel-filter` (`verified`) | `group-command-panel-filter` (`partial`) | 0 |
| `LE:1` | `0xc8c1..0xc8c7` | 6 | `building-dispatch` (`ported`) | `cx-c75-c8c1` (`partial`) | 6 |
| `LE:1` | `0xd196..0xd19c` | 6 | `le1-unit-actions-d182` (`ported`) | `cx-c75-d196` (`partial`) | 6 |
| `LE:1` | `0xd1b4..0xd1ba` | 6 | `le1-unit-actions-d182` (`ported`) | `cx-c75-d1b4` (`partial`) | 6 |
| `LE:1` | `0xd3d2..0xd3d8` | 6 | `site-check-d363` (`ported`) | `cx-c75-d3d2` (`partial`) | 6 |
| `LE:1` | `0xdf1e..0xdf21` | 3 | `le1-msg-put-dee4` (`ported`) | `cx-c75-df1e` (`partial`) | 3 |
| `LE:1` | `0xe561..0xe564` | 3 | `cx-c34-e559` (`ported`) | `cx-c75-e561` (`partial`) | 3 |
| `LE:1` | `0xee2a..0xee2d` | 3 | `diplomacy-edd5` (`ported`) | `cx-c75-ee2a` (`partial`) | 3 |
| `LE:1` | `0xee2a..0xee2d` | 3 | `le1-message-send-edd5` (`ported`) | `cx-c75-ee2a` (`partial`) | 3 |
| `LE:1` | `0xfc63..0xfec6` | 611 | `cx-c101-real-map-read` (`partial`) | `le1-block-save-fc63` (`ported`) | 611 |
| `LE:1` | `0x112de..0x112e4` | 6 | `le1-block-g112c3-112c3` (`ported`) | `cx-c75-112de` (`partial`) | 6 |
| `LE:1` | `0x11bdf..0x11be0` | 1 | `cx-c42-pad-11bdf` (`verified`) | `cx-c59-11bdf` (`ported`) | 0 |
| `LE:1` | `0x123b6..0x123b9` | 3 | `items-update-12383` (`ported`) | `cx-c75-123b6` (`partial`) | 3 |
| `LE:1` | `0x123f9..0x123ff` | 6 | `worker-grant-timber` (`ported`) | `cx-c75-123f9` (`partial`) | 6 |
| `LE:1` | `0x123f9..0x123ff` | 6 | `le1-block-g123d3-123d3` (`ported`) | `cx-c75-123f9` (`partial`) | 6 |
| `LE:1` | `0x1242a..0x12430` | 6 | `visitor-service-12406` (`ported`) | `cx-c75-1242a` (`partial`) | 6 |
| `LE:1` | `0x12462..0x12468` | 6 | `goods-credit-dispatch` (`ported`) | `cx-c75-12462` (`partial`) | 6 |
| `LE:1` | `0x12462..0x12468` | 6 | `items-pickup-1243a` (`ported`) | `cx-c75-12462` (`partial`) | 6 |
| `LE:1` | `0x12542..0x12545` | 3 | `items-use-124fd` (`ported`) | `cx-c75-12542` (`partial`) | 3 |
| `LE:1` | `0x12fce..0x12fd5` | 7 | `le1-load-dialog-12e57` (`ported`) | `cx-c75-12fce` (`partial`) | 7 |
| `LE:1` | `0x134bc..0x134c2` | 6 | `le1-block-pixel-1346c` (`ported`) | `cx-c75-134bc` (`partial`) | 6 |
| `LE:1` | `0x134cb..0x134d1` | 6 | `le1-block-pixel-1346c` (`ported`) | `cx-c75-134cb` (`partial`) | 6 |
| `LE:1` | `0x134ec..0x134f2` | 6 | `le1-block-pixel-1346c` (`ported`) | `cx-c75-134ec` (`partial`) | 6 |
| `LE:1` | `0x1422c..0x14232` | 6 | `cx-c42-14223` (`ported`) | `cx-c75-1422c` (`partial`) | 6 |
| `LE:1` | `0x1430d..0x14314` | 7 | `cx-mixer-14279` (`ported`) | `cx-c75-1430d` (`partial`) | 7 |
| `LE:1` | `0x1449a..0x144a1` | 7 | `le1-block-pixel-1446a` (`ported`) | `cx-c75-1449a` (`partial`) | 7 |
| `LE:1` | `0x1449a..0x144a1` | 7 | `cx-mixer-1446a` (`ported`) | `cx-c75-1449a` (`partial`) | 7 |
| `LE:1` | `0x16a84..0x16a86` | 2 | `cx-c34-169bf` (`ported`) | `cx-c75-16a84` (`partial`) | 2 |
| `LE:1` | `0x176be..0x176c4` | 6 | `cx-c75-176be` (`partial`) | `cx-block16-pixel-caller` (`ported`) | 6 |
| `LE:1` | `0x176be..0x176c4` | 6 | `cx-c75-176be` (`partial`) | `cx-c27-loop-176be` (`ported`) | 6 |
| `LE:1` | `0x176bf..0x176c4` | 5 | `cx-c75-176be` (`partial`) | `le1-block-g176bf` (`ported`) | 5 |
| `LE:1` | `0x176d5..0x176dc` | 7 | `cx-block16-pixel-caller` (`ported`) | `cx-c75-176d5` (`partial`) | 7 |
| `LE:1` | `0x176f3..0x176fa` | 7 | `cx-block16-pixel-caller` (`ported`) | `cx-c75-176f3` (`partial`) | 7 |
| `LE:1` | `0x1771a..0x17720` | 6 | `cx-block16-pixel-caller` (`ported`) | `cx-c75-1771a` (`partial`) | 6 |
| `LE:1` | `0x17744..0x1774a` | 6 | `cx-block16-pixel-caller` (`ported`) | `cx-c75-17744` (`partial`) | 6 |
| `LE:1` | `0x176d5..0x176dc` | 7 | `cx-c27-loop-176be` (`ported`) | `cx-c75-176d5` (`partial`) | 7 |
| `LE:1` | `0x176f3..0x176fa` | 7 | `cx-c27-loop-176be` (`ported`) | `cx-c75-176f3` (`partial`) | 7 |
| `LE:1` | `0x1771a..0x17720` | 6 | `cx-c27-loop-176be` (`ported`) | `cx-c75-1771a` (`partial`) | 6 |
| `LE:1` | `0x17744..0x1774a` | 6 | `cx-c27-loop-176be` (`ported`) | `cx-c75-17744` (`partial`) | 6 |
| `LE:1` | `0x176d5..0x176dc` | 7 | `le1-block-g176bf` (`ported`) | `cx-c75-176d5` (`partial`) | 7 |
| `LE:1` | `0x176f3..0x176fa` | 7 | `le1-block-g176bf` (`ported`) | `cx-c75-176f3` (`partial`) | 7 |
| `LE:1` | `0x1771a..0x17720` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-1771a` (`partial`) | 6 |
| `LE:1` | `0x17744..0x1774a` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-17744` (`partial`) | 6 |
| `LE:1` | `0x1774f..0x17755` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-1774f` (`partial`) | 6 |
| `LE:1` | `0x1775d..0x17763` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-1775d` (`partial`) | 6 |
| `LE:1` | `0x1776b..0x17771` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-1776b` (`partial`) | 6 |
| `LE:1` | `0x17779..0x1777f` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-17779` (`partial`) | 6 |
| `LE:1` | `0x17797..0x1779d` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-17797` (`partial`) | 6 |
| `LE:1` | `0x177bd..0x177c3` | 6 | `le1-block-g176bf` (`ported`) | `cx-c75-177bd` (`partial`) | 6 |
| `LE:1` | `0x1774f..0x17755` | 6 | `cx-c75-1774f` (`partial`) | `cx-c27-loop-1774f` (`ported`) | 6 |
| `LE:1` | `0x1775d..0x17763` | 6 | `cx-c27-loop-1774f` (`ported`) | `cx-c75-1775d` (`partial`) | 6 |
| `LE:1` | `0x1776b..0x17771` | 6 | `cx-c27-loop-1774f` (`ported`) | `cx-c75-1776b` (`partial`) | 6 |
| `LE:1` | `0x17779..0x1777f` | 6 | `cx-c27-loop-1774f` (`ported`) | `cx-c75-17779` (`partial`) | 6 |
| `LE:1` | `0x17797..0x1779d` | 6 | `cx-c27-loop-1774f` (`ported`) | `cx-c75-17797` (`partial`) | 6 |
| `LE:1` | `0x177bd..0x177c3` | 6 | `cx-c27-loop-1774f` (`ported`) | `cx-c75-177bd` (`partial`) | 6 |
| `LE:1` | `0x17797..0x1779d` | 6 | `cx-block16-direct-row-step` (`ported`) | `cx-c75-17797` (`partial`) | 6 |
| `LE:1` | `0x177bd..0x177c3` | 6 | `cx-block16-direct-row-step` (`ported`) | `cx-c75-177bd` (`partial`) | 6 |
| `LE:1` | `0x18ecb..0x18ece` | 3 | `cx-c34-18ec5` (`ported`) | `cx-c75-18ecb` (`partial`) | 3 |
| `LE:1` | `0x1905b..0x1905e` | 3 | `le1-block-pixel-18f16` (`ported`) | `cx-c75-1905b` (`partial`) | 3 |
| `LE:1` | `0x1a8bf..0x1a8c2` | 3 | `le1-block-g1a553-1a88d` (`ported`) | `cx-c75-1a8bf` (`partial`) | 3 |
| `LE:1` | `0x1a8cc..0x1a8cf` | 3 | `le1-block-g1a553-1a88d` (`ported`) | `cx-c75-1a8cc` (`partial`) | 3 |
| `LE:1` | `0x1b5a3..0x1b5a6` | 3 | `le1-campaign-widgets-1b588` (`ported`) | `cx-c75-1b5a3` (`partial`) | 3 |
| `LE:1` | `0x1c6ef..0x1c6f2` | 3 | `le1-block-pixel-1c5d0` (`ported`) | `cx-c75-1c6ef` (`partial`) | 3 |
| `LE:1` | `0x1ed5f..0x1ed66` | 7 | `ai-squad-steps` (`ported`) | `cx-c75-1ed5f` (`partial`) | 7 |
| `LE:1` | `0x1f0b3..0x1f0ba` | 7 | `ai-squad-states` (`ported`) | `cx-c75-1f0b3` (`partial`) | 7 |

## Правило 5: кандидаты на подключение (`not wired into the skirmish`)

| Пометка | Модуль | Адрес | Байт | Статус | Реализация | Примечание (`limitations`) |
| --- | --- | --- | ---: | --- | --- | --- |
| `army00-fx1105-1105` | `ARMY__00.WRK` | `0x1105..0x1267` | 354 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; EDI of the update is assumed to be the effect itself; not wired into the skirmish |
| `army00-fx8da-8da` | `ARMY__00.WRK` | `0x8da..0x986` | 172 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services (11, A1, A5, A9, AD, 35, 19) are recorded stubs in the check; not wired into the skirmish |
| `army00-fx1012-1012` | `ARMY__00.WRK` | `0x1012..0x10b3` | 161 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army03-mblast-2f75` | `ARMY__03.WRK` | `0x2f75..0x300b` | 150 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army03-mspray-300b` | `ARMY__03.WRK` | `0x300b..0x30a0` | 149 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army03-mspray2-3118` | `ARMY__03.WRK` | `0x3118..0x319c` | 132 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army00-fxaeb-aeb` | `ARMY__00.WRK` | `0xaeb..0xb62` | 119 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services (11, A1, A5, A9, AD, 35, 19) are recorded stubs in the check; not wired into the skirmish |
| `army03-m31e7-31e7` | `ARMY__03.WRK` | `0x31e7..0x324c` | 101 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army03-m340f-340f` | `ARMY__03.WRK` | `0x340f..0x3464` | 85 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army00-fx10b3-10b3` | `ARMY__00.WRK` | `0x10b3..0x1105` | 82 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; EDI of the update is assumed to be the effect itself; not wired into the skirmish |
| `army03-mclear-319c` | `ARMY__03.WRK` | `0x319c..0x31e7` | 75 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army00-fxa6c-a6c` | `ARMY__00.WRK` | `0xa6c..0xab4` | 72 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services (11, A1, A5, A9, AD, 35, 19) are recorded stubs in the check; not wired into the skirmish |
| `army00-switch2-371` | `ARMY__00.WRK` | `0x371..0x3a9` | 56 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army00-fxab4-ab4` | `ARMY__00.WRK` | `0xab4..0xaeb` | 55 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services (11, A1, A5, A9, AD, 35, 19) are recorded stubs in the check; not wired into the skirmish |
| `army03-m30a0-30a0` | `ARMY__03.WRK` | `0x30a0..0x30d1` | 49 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
| `army03-m2f4e-2f4e` | `ARMY__03.WRK` | `0x2f4e..0x2f75` | 39 | `ported` | `scripts/OriginalObjectScripts.cs` | FS services are recorded stubs in the check; not wired into the skirmish |
