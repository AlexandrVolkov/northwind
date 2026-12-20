# G21 (C77). Разметка остальных таблиц и буферов `LE:3`

Отчёт и фикстура [le3-tables-audit.json](../tests/fixtures/le3-tables-audit.json) сгенерированы инструментом [le3_tables_audit.py](../tools/le3_tables_audit.py) по подлинному `NORWIND.EXE` (`SHA-256: eb52f043143d763f…`), индексу поправок [le3-references.md](le3-references.md) и экспорту [original_ai.json](../data/original_ai.json). Ранее проверенные группы виджетов из [c77-widgets.md](c77-widgets.md) повторно не разбирались и не изменялись.

## 1. Итоги покрытия `LE:3`

- Размер `LE:3`: **61833** Б.
- Покрытие до G21: **25024** Б (**40.47%**).
- Добавлено **34** неперекрывающихся верифицированных записей `gm-le3-…` (`classification: data`, `status: verified`): **+26124** Б.
- Покрытие после G21: **51148** Б (**82.72%**); перекрытий с существующими записями: **0** (`any_overlap = False`).

## 2. Таблица добавленных регионов `gm-le3-…`

| ID | `LE:3` (правая исключена) | Длина (Б) | Проверка по `NORWIND.EXE` и `LE:1` | Описание |
|---|---|---:|---|---|
| `gm-le3-04f0-pointer-work-fields` | `0x04F0..0x052D` | 61 | OK (all_zero=True, refs=87) | Pointer/build/unit-action working scalars (04F0..052C) |
| `gm-le3-07d4-widget-queue-aux` | `0x07D4..0x07F2` | 30 | OK (nonzero=15/30, refs=21) | Widget queue auxiliary/scratch 30-byte slot (07D4..07F1) |
| `gm-le3-07f2-widget-queue-slots` | `0x07F2..0x0DCE` | 1500 | OK (all_zero=True, refs=7) | Live widget queue buffer (50 slots x 30 bytes = 1500 B) |
| `gm-le3-0dce-widget-queue-end` | `0x0DCE..0x0DD4` | 6 | OK (all_zero=True, refs=22) | Widget queue end pointer and state bytes (0DCE..0DD3) |
| `gm-le3-0dd4-diplomacy-reaction-table` | `0x0DD4..0x0EFB` | 295 | OK (nonzero=52/295, refs=24) | Diplomacy dialog headers and reaction dispatch table (0DD4..0EFA) |
| `gm-le3-3cfc-save-stream-state` | `0x3CFC..0x3D20` | 36 | OK (all_zero=True, refs=38) | Save-file I/O stream handles and cursor state (3CFC..3D1F) |
| `gm-le3-3d45-ai-formations` | `0x3D45..0x3E2D` | 232 | OK (ptrs=['0x3d55', '0x3dab', '0x3dec', '0x0'], ai_json_match=True) | AI squad formation pointer table (3D45) and 3 formation templates (3D55..3E2C) |
| `gm-le3-3e83-region-snapshot-ptrs` | `0x3E83..0x3E8F` | 12 | OK (all_zero=True, refs=21) | Campaign region snapshot table pointer (3E87) and counter (3E83) |
| `gm-le3-4168-demo-playback-state` | `0x4168..0x4190` | 40 | OK (contains_demo1=True, refs=33) | Campaign pause/loop flags (4168..4169), demo filename (demo1   .dem), and playback buffer |
| `gm-le3-4790-heading-step-table` | `0x4790..0x47D0` | 64 | OK (nonzero=60/64, refs=4) | 32-direction (dx, dy) signed byte movement step table (64 B) |
| `gm-le3-47d0-ail3dig-driver-0` | `0x47D0..0x52E4` | 2836 | OK (magic=AIL3DIG\x1a, len=0xB14, refs=3) | Embedded Miles AIL3DIG digital audio driver #1 (0x0B14 = 2836 B) |
| `gm-le3-52e4-ail3dig-driver-1` | `0x52E4..0x5DAF` | 2763 | OK (magic=AIL3DIG\x1a, len=0xACB, refs=3) | Embedded Miles AIL3DIG digital audio driver #2 (0x0ACB = 2763 B) |
| `gm-le3-5daf-ail3dig-driver-2` | `0x5DAF..0x69E4` | 3125 | OK (magic=AIL3DIG\x1a, len=0xC35, refs=3) | Embedded Miles AIL3DIG digital audio driver #3 (0x0C35 = 3125 B) |
| `gm-le3-69e4-audio-dispatch-table` | `0x69E4..0x6A49` | 101 | OK (nonzero=42/101, refs=39) | Audio driver function dispatch table and initial vectors (69E4..6A48, 101 B) |
| `gm-le3-6ba7-mapfx-and-sfx-config` | `0x6BA7..0x6BF9` | 82 | OK (map_fx=b'MAP_1.FX\x00', refs=12) | MAP_1.FX sound bank filename (6BC6) and SFX stream config (6BA7..6BF8, 82 B) |
| `gm-le3-6bf9-mixer-channel-state` | `0x6BF9..0x70A6` | 1197 | OK (all_zero=True, refs=158) | Audio mixer channel descriptors and ambient weight tables (6BF9..70A5) |
| `gm-le3-70a6-sfx-voice-slots` | `0x70A6..0x9086` | 8160 | OK (all_zero=True, refs=4) | Active SFX voice pool (255 slots x 32 bytes = 8160 B) |
| `gm-le3-908d-game-and-audio-settings` | `0x908D..0x91AE` | 289 | OK (908D..908F=01fd0d, 19xFF=False) | Game speed/volume/audio settings and save header default bytes (908D..91AD) |
| `gm-le3-993c-palette-scale-table` | `0x993C..0x9980` | 68 | OK (nonzero=63/68, refs=23) | 68-byte linear intensity/palette scale table (993C..997F) |
| `gm-le3-9f75-smacker-and-ui-globals` | `0x9F75..0xA0AC` | 311 | OK (refs=364) | Smacker video decoder state (9F75..9FA0) and main/campaign UI state globals (9FA1..A0AB) |
| `gm-le3-a0ac-save-slot-directory` | `0xA0AC..0xACBC` | 3088 | OK (all_zero=True, refs=2) | Save-game slot directory cache scanned by 19676 (A0AC..ACBB, 3088 B) |
| `gm-le3-b50e-hotseat-player-roster` | `0xB50E..0xB528` | 26 | OK (nonzero=18/26, refs=63) | Campaign/hotseat player roster and selection state (B50E..B527) |
| `gm-le3-b8ba-turn-banner-and-startup-spr` | `0xB8BA..0xB8E6` | 44 | OK (startup_spr=True, refs=58) | Turn-banner CP866 string, startup.spr filename, and campaign screen pointers (B8BA..B8E5) |
| `gm-le3-c94f-region-stat-labels` | `0xC94F..0xCA0E` | 191 | OK (nonzero=156/191, refs=27) | Campaign region-screen CP866 stat labels (C94F..CA0D, 191 B) |
| `gm-le3-d949-victory-screen-entries` | `0xD949..0xDA75` | 300 | OK (nonzero=72/300, refs=4) | Campaign summary/statistics table (20 entries x 15 bytes = 300 B) |
| `gm-le3-da75-stats-screen-widgets` | `0xDA75..0xDDDC` | 871 | OK (nonzero=393/871, refs=73) | Campaign statistics/end-screen widget records and pointers (DA75..DDDB, 871 B) |
| `gm-le3-ecfc-ai-pre-participant-vars` | `0xECFC..0xED20` | 36 | OK (refs=28) | AI pre-participant scratch globals (ECFC..ED1F, 36 B) |
| `gm-le3-ed24-ai-squad-cursor` | `0xED24..0xED2C` | 8 | OK (refs=44) | AI active squad pointer and state cursor (ED24..ED2B, 8 B) |
| `gm-le3-ed31-ai-coord-scratch` | `0xED31..0xED43` | 18 | OK (refs=42) | AI coordinate and distance scratch fields (ED31..ED42, 18 B) |
| `gm-le3-f02e-ai-squad-messages` | `0xF02E..0xF06A` | 60 | OK (ai_json_match=True (60B)) | AI squad diplomacy message ID table (60 B, SquadMessagesHex) |
| `gm-le3-f06a-ai-squad-jump-tables` | `0xF06A..0xF0E6` | 124 | OK (first6=['0x1ed77', '0x1ed78', '0x1ed87', '0x1ee02', '0x1ef26', '0x1efcc'], refs=72) | AI squad step/state LE:1 handler pointer tables and scratch vars (F06A..F0E5, 124 B) |
| `gm-le3-f0e6-ai-army-classes` | `0xF0E6..0xF0EB` | 5 | OK (ai_json_match=True (e8d8fbf9f8)) | AI military request-7 army classes (5 B, ArmyClassesHex) |
| `gm-le3-f0f8-ai-fortifications` | `0xF0F8..0xF149` | 81 | OK (ai_json_match=True (81B)) | AI fortification build pattern table (81 B, Fortifications) |
| `gm-le3-f149-ai-build-scratch` | `0xF149..0xF189` | 64 | OK (all_zero=True, refs=11) | AI fortification/build placement scratch buffer (F149..F188, 64 B) |

## 3. Команды воспроизведения

```sh
python3 tools/le3_tables_audit.py --game "$NORTHWIND_GAME" --write-fixture --write-doc --write-annotations
python3 tools/assembly_database.py sync && python3 tools/assembly_database.py report
NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_le3_tables_audit.py -v
```
