# G48: Доказательства для 29 недостающих типов эффектов пула

Продолжение [G43 (`effect-pool-pure.md`)](effect-pool-pure.md). Таблица сгенерирована инструментом
[`tools/missing_pool_effects_evidence.py`](../tools/missing_pool_effects_evidence.py) по оригинальным
`ARMY__00..05.DAT`, `ARMY__00..05.WRK`, фикстуре G43 и сценариям `assets/imported/maps/*/scenario.json`.

Всего запрашиваемых, но отсутствующих в `Pure` / `Skirmish*` типов: **29** (все имеют пометку `ported` в `annotations.json`).

## 1. Сводная таблица (готова к подключению)

| Армия | Тип | DAT-смещение | Сырые 7 Б | W×H | Режим | WRK | Кадры (`+3`) | FS-службы | Вызывающие адреса | Аргументы | Карты (G1/`scenario.json`) | Цель C# |
|---|---|---|---|---|---:|---|---|---|---|---|---|---|
| `ARMY__00` | `0x07` | `0x143D` | `2020fe07000004` | 32×32 | 4 | `0x07FE` (92 Б) | `0x39`, `0x48` | `FS:109`, `FS:A5`, `FS:AD` | `ARMY__00.WRK 0x67E` | внутри `ARMY__00.WRK 0x67E` (`je 0x07FE`): продолжение полёта стрелы `593` при отскоке (без нового `9727`) | 2, 3, 4, 5, 6, 8, 21 | `OriginalObjectScripts.Fx7fe` |
| `ARMY__00` | `0x0F` | `0x1475` | `2020eb0a000000` | 32×32 | 0 | `0x0AEB` (119 Б) | — | `FS:A1` | `ARMY__00.WRK 0x684` | внутри `ARMY__00.WRK 0x684` (`jmp 0x0AEB`): продолжение стрелы `593` при попадании/застревании в цели | 2, 3, 4, 5, 6, 8, 21 | `OriginalObjectScripts.FxAeb` |
| `ARMY__00` | `0x19` | `0x14BB` | `0000b310000001` | 0×0 | 1 | `0x10B3` (82 Б) | — | `FS:119`, `FS:35` | `ARMY__03.DAT t8+70`; `ARMY__05.DAT t0+70` | `LE:1 948B`: `AL=army`, `BL=DAT[+70]=0x99`, `BH=[esi+27h]`, `ECX/EDX=pos+offset`, `stack=(esi, [esi+28h], [esi+2Ah])` | 4, 5, 7, 8, 9 | `OriginalObjectScripts.Fx10b3` |
| `ARMY__00` | `0x1A` | `0x14C2` | `00000511000001` | 0×0 | 1 | `0x1105` (354 Б) | — | `FS:109`, `FS:10D`, `FS:11`, `FS:19` | `LE:1 0x120D8`; `ARMY__00.WRK 0x1185` | `LE:1 120D8` (предмет): `AL=army`, `BL=0x9A`, `BH=[eax+0Dh]&3`, `stack=(eax)`; `WRK 0x1185`: `BL=0x9A` | 2, 4, 5, 6, 7, 8, 9 | `OriginalObjectScripts.Fx1105` |
| `ARMY__00` | `0x1C` | `0x14D0` | `00009d12000001` | 0×0 | 1 | `0x129D` (79 Б) | — | `FS:119`, `FS:35`, `FS:A1` | `ARMY__01.DAT t19+70` | `LE:1 948B` (`ARMY__01:t19`): `BL=0x9C`, `BH=[esi+27h]`, `stack=(esi, [esi+28h], [esi+2Ah])` | динамический спавн / кампания | `OriginalArmy00Effects.Run(..., k: 1, ...)` |
| `ARMY__00` | `0x1E` | `0x14DE` | `4848a313000004` | 72×72 | 4 | `0x13A3` (86 Б) | — | `FS:35`, `FS:A1` | `LE:1 0x1228C` | `LE:1 1228C` (предмет, зелье/свиток): `BL=0x9E`, `BH=layer`, `ECX/EDX=pos`, `stack=(ebx)` | 2, 4, 5, 6, 7, 8, 9 | `OriginalArmy00Effects.Run(..., k: 3, ...)` |
| `ARMY__00` | `0x1F` | `0x14E5` | `4848f913000004` | 72×72 | 4 | `0x13F9` (68 Б) | — | `FS:35` | `LE:1 0x122CC` | `LE:1 122CC` (предмет): `BL=0x9F`, `BH=layer`, `ECX/EDX=pos`, `stack=(ebx)` | 2, 4, 5, 6, 7, 8, 9 | `OriginalArmy00Effects.Run(..., k: 4, ...)` |
| `ARMY__00` | `0x20` | `0x14EC` | `48483d14000004` | 72×72 | 4 | `0x143D` (68 Б) | — | `FS:35` | `LE:1 0x1230C` | `LE:1 1230C` (предмет): `BL=0xA0`, `BH=layer`, `ECX/EDX=pos`, `stack=(ebx)` | 2, 4, 5, 6, 7, 8, 9 | `OriginalArmy00Effects.Run(..., k: 5, ...)` |
| `ARMY__00` | `0x21` | `0x14F3` | `00008114000001` | 0×0 | 1 | `0x1481` (77 Б) | — | `FS:119`, `FS:35`, `FS:A1` | `ARMY__05.DAT t2+70`; `ARMY__05.DAT t4+70` | `LE:1 948B` (`ARMY__05:t2,t4` волк): `BL=0xA1`, `BH=[esi+27h]`, `stack=(esi, [esi+28h], [esi+2Ah])` | 2, 3, 4, 5, 6, 7, 8, 9 | `OriginalArmy00Effects.Run(..., k: 6, ...)` |
| `ARMY__00` | `0x22` | `0x14FA` | `0000ce14000001` | 0×0 | 1 | `0x14CE` (77 Б) | — | `FS:119`, `FS:35`, `FS:A1` | `ARMY__05.DAT t3+70` | `LE:1 948B` (`ARMY__05:t3` медведь): `BL=0xA2`, `BH=[esi+27h]`, `stack=(esi, [esi+28h], [esi+2Ah])` | 2, 3, 4, 5, 6, 7, 8, 9 | `OriginalArmy00Effects.Run(..., k: 7, ...)` |
| `ARMY__01` | `0x01` | `0x0EBB` | `3e3e2d10000006` | 62×62 | 6 | `0x102D` (192 Б) | `0x221` | `FS:109`, `FS:19`, `FS:A1` | `ARMY__01.DAT t0+53..56`; `ARMY__01.DAT t1+53..56`; `ARMY__01.DAT t5+53..56`; `ARMY__01.DAT t12+53..56` (+2) | `LE:1 A5A1` (смерть юнита `ARMY__01`): `AL=1`, `BL=0x01`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 3 | `OriginalBuildingScripts` (`102D`) |
| `ARMY__03` | `0x01` | `0x18C0` | `3e3e4e2f000002` | 62×62 | 2 | `0x2F4E` (39 Б) | — | — | `ARMY__03.WRK 0x2CBB→0x2CFB`; `ARMY__03.DAT t0+53..56`; `ARMY__03.DAT t3+53..56`; `ARMY__03.DAT t32+53..56` | `LE:1 A5A1` (`t0/t3/t32`): `AL=3`, `BL=0x01`, `BH=0`, `stack=(esi)`; `WRK 0x2CBB→2CFB` (кувшин 33) | динамический спавн / кампания | `OriginalObjectScripts.MageFx2f4e` |
| `ARMY__03` | `0x02` | `0x18C7` | `3e3e752f000002` | 62×62 | 2 | `0x2F75` (50 Б) | — | `FS:143`, `FS:17B` | `ARMY__03.DAT t13+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | динамический спавн / кампания | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x03` | `0x18CE` | `3e3ea72f000002` | 62×62 | 2 | `0x2FA7` (50 Б) | — | `FS:143`, `FS:17B` | `ARMY__03.DAT t14+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 9 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x04` | `0x18D5` | `3e3ed92f000002` | 62×62 | 2 | `0x2FD9` (50 Б) | — | `FS:143`, `FS:17B` | `ARMY__03.DAT t15+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 7 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x05` | `0x18DC` | `3e3e0b30000003` | 62×62 | 3 | `0x300B` (116 Б) | — | `FS:109`, `FS:10D`, `FS:19` | `ARMY__03.WRK 0x309B`; `ARMY__03.WRK 0x3134`; `ARMY__03.WRK 0x3155`; `ARMY__03.WRK 0x3176` (+2) | `jmp 0x3010` из `t17..t21` прелюдий смерти магов (пишет `[edi]=0x05`, вызывает `340F` при падении) | 2, 4, 5, 6, 8, 22 | `OriginalObjectScripts.MageFx300b` |
| `ARMY__03` | `0x06` | `0x18E3` | `3e3e7f30000002` | 62×62 | 2 | `0x307F` (33 Б) | — | — | `ARMY__03.DAT t17+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 5 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x09` | `0x18F8` | `3e3e1831000002` | 62×62 | 2 | `0x3118` (33 Б) | — | — | `ARMY__03.DAT t18+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 5 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x0A` | `0x18FF` | `3e3e3931000002` | 62×62 | 2 | `0x3139` (33 Б) | — | — | `ARMY__03.DAT t19+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 6 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x0B` | `0x1906` | `3e3e5a31000002` | 62×62 | 2 | `0x315A` (33 Б) | — | — | `ARMY__03.DAT t20+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 8 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x0C` | `0x190D` | `3e3e7b31000002` | 62×62 | 2 | `0x317B` (33 Б) | — | — | `ARMY__03.DAT t21+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 2, 22 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x0D` | `0x1914` | `3e3e9c31000002` | 62×62 | 2 | `0x319C` (52 Б) | — | `FS:14F` | `ARMY__03.DAT t22+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 3 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x0E` | `0x191B` | `3e3ed031000002` | 62×62 | 2 | `0x31D0` (23 Б) | — | `FS:14F` | `ARMY__03.DAT t23+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 3 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x0F` | `0x1922` | `3230e731000006` | 50×48 | 6 | `0x31E7` (101 Б) | `0x29D` | `FS:A1` | `ARMY__03.DAT t8+53..56` | `LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 4, 7, 8, 9 | `OriginalObjectScripts` (прелюдия смерти `ARMY__03`) |
| `ARMY__03` | `0x14` | `0x1945` | `48480f34000004` | 72×72 | 4 | `0x340F` (85 Б) | `0xF0` | `FS:19`, `FS:35` | `ARMY__03.WRK 0x306F` | `ARMY__03.WRK 0x306F`: `AL=[esi+1]`, `EBX=0x114` (`BL=0x14, BH=1`), `ECX/EDX=pos`, `stack=(rand&7)` | 2, 5, 6, 8, 22 | `OriginalObjectScripts.MageFx340f` |
| `ARMY__04` | `0x00` | `0x00AD` | `8080a000000000` | 128×128 | 0 | `0x00A0` (51 Б) | `0x1` | — | `ARMY__04.WRK 0x7E` | `ARMY__04.WRK 0x7E` (вулкан): `AL=[esi]`, `BL=0x00`, `BH=1`, `ECX=+4+3`, `EDX=+8` | динамический спавн / кампания | `OriginalVolcanoScript` (`00A0`) |
| `ARMY__04` | `0x01` | `0x00B4` | `4b4bd300000004` | 75×75 | 4 | `0x00D3` (55 Б) | `0x24` | — | `ARMY__04.WRK 0x69` | `ARMY__04.WRK 0x69` (вулкан): `AL=[esi]`, `BL=0x01`, `BH=0`, `ECX=+4+1`, `EDX=+8+0x1B` | динамический спавн / кампания | `OriginalVolcanoScript` (`00D3`) |
| `ARMY__04` | `0x02` | `0x00BB` | `20200a01000000` | 32×32 | 0 | `0x010A` (145 Б) | `0x48` | `FS:109`, `FS:A5`, `FS:A9`, `FS:AD` | `ARMY__04.WRK 0x96` | `ARMY__04.WRK 0x96` (вулкан): `AL=[esi]`, `BL=0x02`, `BH=1`, `ECX=+4`, `EDX=+8` | динамический спавн / кампания | `OriginalVolcanoScript` (`010A`) |
| `ARMY__05` | `0x00` | `0x0359` | `20201303000006` | 32×32 | 6 | `0x0313` (95 Б) | — | `FS:A1` | `ARMY__05.DAT t0+53..56` | `LE:1 12DF9` (смерть птицы `ARMY__05:t0`): `AL=5`, `BL=0x00`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)` | 5 | `OriginalFauna` (`0313`) |

## 2. Группировка по сложности подключения

- **Пакет A — без новых `DAT`-таблиц и без новых служб (10 типов, `ARMY__00`):** `0x07/0x0F` (стрела), `0x19` (`10B3`), `0x1A` (`1105`), `0x1C/0x1E/0x1F/0x20/0x21/0x22` (последние 6 уже в `Scripts[0]`, нужно лишь заполнить `Pure[0]` и убрать ранний `-1` в `Kind(0, ...)`).
- **Пакет B — трупы и эффекты смертей `ARMY__01`/`ARMY__03` (15 типов):** `ARMY__01:0x01` (`102D`) и `ARMY__03:0x01..0x06, 0x09..0x0F, 0x14` (`2F4E..31E7, 340F`). Требуют снятия фильтра `army != 2 || code != OriginalCorpseRules.Corpse` в `DeathWorld.Corpse` и добавления в `Scripts[1]`/`Scripts[3]`/`Pure`.
- **Пакет C — расширение `OriginalEffectTypes` на армии 4 и 5 (4 типа):** вулкан `ARMY__04:0x00..0x02` (`00A0/00D3/010A`) и останки фауны `ARMY__05:0x00` (`0313`). В `assets/imported/maps` вулкан не встречается — нужен для кампании; останки птицы `0x00` встречаются на карте 5 (`ARMY__05:0`).

## 3. Команды воспроизведения

```bash
python3 tools/missing_pool_effects_evidence.py --game /tmp/game/Program_Executable_Files --write
python3 tools/missing_pool_effects_evidence.py --check
python3 -m unittest tests/test_missing_pool_effects.py
```

## Что сделать Claude

1. **Пакет A (`ARMY__00`, 10 типов):** в [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) (`Kind`, `RunScript`, `Pure[0]`) подключить `Scripts[0]` (`k = 1, 3..7`) к `OriginalArmy00Effects.Run`, а в [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (`StepArrow`) не отбрасывать `7FE`/`AEB` (`0x07/0x0F`).
   - Проверка: `python3 tools/effect_pool_pure_audit.py --check`, `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.
2. **Пакет B (`ARMY__01:0x01`, `ARMY__03:0x01..0x06/0x09..0x0F/0x14`):** в [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (`DeathWorld.Corpse`) и [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) (`Scripts[1]`, `Scripts[3]`, `Pure`) подключить указанные выше готовые методы `OriginalBuildingScripts` / `OriginalObjectScripts`.
   - Проверка: `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.
3. **Пакет C (`ARMY__04:0x00..0x02`, `ARMY__05:0x00`):** расширить [`tools/extract_effect_types.py`](../tools/extract_effect_types.py), [`scripts/OriginalEffectTypes.cs`](../scripts/OriginalEffectTypes.cs) и предел армий в [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) с `3` до `5`.
   - Проверка: `python3 tools/missing_pool_effects_evidence.py --check` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.
