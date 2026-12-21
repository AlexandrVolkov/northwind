# G41. Адрес шаблона `6Ah` `+6/+7`: статический разбор `0x3396` и план снимка

Инструмент: [`tools/template_6a_snapshot_plan.py`](../tools/template_6a_snapshot_plan.py), фикстура (непатченный Unicorn `LE:1 0x3396..0x36A1`): [`tests/fixtures/template-6a-snapshot-plan.json`](../tests/fixtures/template-6a-snapshot-plan.json), тест: [`tests/test_template_6a_snapshot_plan.py`](../tests/test_template_6a_snapshot_plan.py).

## 1. Главный вывод

- **Откуда берутся байты `+6/+7` приказа `6Ah` (G26 / G34):** в `LE:1 0x23C7B` процедура `22E46` выбирает открытый шаблон `(army, tmpl)` и вызывает **`68A0`** → `EDI = DS:[0x6CE + army*0x56] + 0xAB * tmpl`, переносит в `EDX` (`22E97`), а `1EB5C` записывает младшее слово **`DX`** в **`+6/+7`** записи `+34F` (`+6 = DL`, `+7 = DH`).
- **Кто пишет `DS:[0x6CE + slot*0x56]` при загрузке:** процедура **`LE:1 0x3396..0x36A1`** (загрузчик эпизода `GAME.EPI`, вызывается **один раз** при старте кампании и остаётся неизменной для всех 12 миссий!).
- **Точная раскладка доказана в Unicorn (`relative_offsets_invariant_to_dpmi_base = True`):**
  1. `0x3396` читает `GAME.EPI` (`w=4, h=3` → `12` регионов в `[0x6C9]`, `5` армий `[0, 1, 2, 3, 5]` в `[0x1CC9]` / `[0x1E2B + 12]`).
  2. `0x34D4` делает **один** вызов `INT 31h, AX = 0501h` (DPMI Allocate Memory Block) на весь блок армий (`11448574` B = `0xAEB0FE` при `[0x9090]=0`; `14723340` B = `0xE0A90C` при `[0x9090]=1`) и сохраняет линейную базу **`B`** в **`DS:[0x6A2]`** (и `DS:[0x3E87]`).
  3. В начале блока лежат `12 × 0x841 = 0x630C` байт буферов регионов (`0x3506`), затем последовательно для каждой армии `k = 0..4`: `ARMY__xx.DAT` (`[0x6CE + k*0x56] = cursor + 2`, пропуск 2-байтового заголовка!), `WRK`, `16 × TRE` (по копии дерева на каждый из 16 слотов), `SPR` и (только при `DS:[0x9090] != 0`) `FX`.
- **Можно ли вывести абсолютное `+6/+7` полностью без снимка?** **Нет (наполовину да):** все относительные смещения `DAT_base[k] - B` выведены и доказаны в Unicorn, а при стандартном 4-КиБ выравнивании DPMI `0501h` (`B & 0x0FFF == 0`) младший байт **`+6` (`DL`)** и младшая тетрада **`+7` (`DH & 0x0F`)** уже известны! Но абсолютная база `B = DS:[0x6A2]` (её старшая тетрада `(B >> 12) & 0x0F` для `+7`) и флаг звука `DS:[0x9090]` определяются кучей DOS/4GW и настройкой Sound Blaster в DOSBox-X — поэтому нужен **один** короткий запуск `reference_run.py`.

## 2. Таблица относительных смещений `DS:[0x6CE + slot*0x56]` от базы `B = DS:[0x6A2]` (Unicorn `0x3396`)

### 2.1. Без звука (`DS:[0x9090] = 0`, блок `0xAEB0FE` B)

| Слот `k` | Армия | `DS` смещение | Линейный адрес в снимке (`DS=0x17F000`) | Шаблонов | `DAT_base - B` | `low16` дельта | `low12` дельта |
|---:|---|---|---|---:|---|---|---|
| 0 | `ARMY__00.DAT` | `0x6CE` | `0x17F6CE` | 30 | `+0x000630E` | `0x630E` | `0x30E` |
| 1 | `ARMY__01.DAT` | `0x724` | `0x17F724` | 22 | `+0x00A3A95` | `0x3A95` | `0xA95` |
| 2 | `ARMY__02.DAT` | `0x77A` | `0x17F77A` | 28 | `+0x03BD3DF` | `0xD3DF` | `0x3DF` |
| 3 | `ARMY__03.DAT` | `0x7D0` | `0x17F7D0` | 37 | `+0x08B8211` | `0x8211` | `0x211` |
| 4 | `ARMY__05.DAT` | `0x826` | `0x17F826` | 5 | `+0x0ADC08D` | `0xC08D` | `0x08D` |

### 2.2. Со звуком (`DS:[0x9090] = 1`, блок `0xE0A90C` B, загружены `ARMY__xx.FX`)

| Слот `k` | Армия | `DS` смещение | Линейный адрес в снимке (`DS=0x17F000`) | Шаблонов | `DAT_base - B` | `low16` дельта | `low12` дельта |
|---:|---|---|---|---:|---|---|---|
| 0 | `ARMY__00.DAT` | `0x6CE` | `0x17F6CE` | 30 | `+0x000630E` | `0x630E` | `0x30E` |
| 1 | `ARMY__01.DAT` | `0x724` | `0x17F724` | 22 | `+0x0127AB6` | `0x7AB6` | `0xAB6` |
| 2 | `ARMY__02.DAT` | `0x77A` | `0x17F77A` | 28 | `+0x050F081` | `0xF081` | `0x081` |
| 3 | `ARMY__03.DAT` | `0x7D0` | `0x17F7D0` | 37 | `+0x0B0B5F3` | `0xB5F3` | `0x5F3` |
| 4 | `ARMY__05.DAT` | `0x826` | `0x17F826` | 5 | `+0x0DD2EC7` | `0x2EC7` | `0xEC7` |

### 2.3. Пример для Лаборатории `ARMY__02:12` (`23C7B`, `DAT[+40] = 0x818`)

- Формула: `DX = (B + rel(ARMY__02) + 12 * 0xAB) & 0xFFFF` (`12 * 0xAB = 0x804`).
- При `[0x9090] = 0`: `rel = 0x03BDBE3` → если `B & 0xFFF == 0`, то **`+6` (`DL`) = `0xE3`**, младшая тетрада `+7` (`DH & 0xF`) = `0xB` (`DX = ((B & 0xF000) + 0xDBE3) & 0xFFFF`).
- При `[0x9090] = 1`: `rel = 0x050F885` → если `B & 0xFFF == 0`, то **`+6` (`DL`) = `0x85`**, младшая тетрада `+7` (`DH & 0xF`) = `0x8` (`DX = ((B & 0xF000) + 0xF885) & 0xFFFF`).

## 3. Точный план одного короткого снимка `reference_run.py`

**Момент снятия:** сразу после завершения `reference_run.py mission` (когда `DS:[0x6AA] != 0` — миссия 1 загружена, игра стоит на 0-м кадре). `0x3396` к этому моменту уже отработал, и адреса `DS:[0x6CE + k*0x56]` больше не меняются до конца кампании.

```sh
# 1. Запуск DOSBox-X и выход на миссию 1 (~2 мин, один раз):
python3 tools/reference_run.py start --conf /opt/game/run1/dosbox.conf --display :77
python3 tools/reference_run.py mission --display :77

# 2a. Быстрое чтение нужных адресов напрямую из DS (без 72 МБ файла):
python3 tools/reference_run.py peek 0x9090 1       # флаг звука (00 или 01)
python3 tools/reference_run.py peek 0x6a2 4        # линейная база DPMI-блока B (u32 LE)
python3 tools/reference_run.py peek 0x6ce 4        # ARMY__00.DAT + 2
python3 tools/reference_run.py peek 0x724 4        # ARMY__01.DAT + 2 (орда)
python3 tools/reference_run.py peek 0x77a 4        # ARMY__02.DAT + 2 (княжество — 23C7B Лаборатория)
python3 tools/reference_run.py peek 0x7d0 4        # ARMY__03.DAT + 2
python3 tools/reference_run.py peek 0x826 4        # ARMY__05.DAT + 2

# 2b. Либо полный снимок 72 МБ и автоматическая сверка с формулой G41:
python3 tools/reference_run.py snapshot --out /tmp/mission1.snap
python3 tools/template_6a_snapshot_plan.py --from-snapshot /tmp/mission1.snap

# 3. Остановка DOSBox-X:
python3 tools/reference_run.py stop
```

### Какие адреса читать в файле `/tmp/mission1.snap` (`DS_LINEAR = 0x17F000`)

| Поле | Смещение `DS` | Линейный адрес в снимке | Размер | Назначение |
|---|---|---|---:|---|
| Флаг звука | `0x9090` | `0x188090` | 1 B | `0` = без `.FX`, `1` = с `.FX` |
| База блока армий `B` | `0x6A2` | `0x17F6A2` | 4 B | Линейный адрес из DPMI `0501h` (`0x34D4`) |
| `ARMY__00.DAT + 2` | `0x6CE` | `0x17F6CE` | 4 B | `B + 0x630E` |
| `ARMY__01.DAT + 2` | `0x724` | `0x17F724` | 4 B | `B + 0xA3A95` (`snd=0`) / `B + 0x127AB6` (`snd=1`) |
| `ARMY__02.DAT + 2` | `0x77A` | `0x17F77A` | 4 B | `B + 0x3BD3DF` (`snd=0`) / `B + 0x50F081` (`snd=1`) |
| `ARMY__03.DAT + 2` | `0x7D0` | `0x17F7D0` | 4 B | `B + 0x8B8211` (`snd=0`) / `B + 0xB0B5F3` (`snd=1`) |
| `ARMY__05.DAT + 2` | `0x826` | `0x17F826` | 4 B | `B + 0xADC08D` (`snd=0`) / `B + 0xDD2EC7` (`snd=1`) |

## Что сделать Claude

1. **Снять разовый снимок / `peek` в DOSBox-X** командами из §3 (вызвать `reference_run.py start` → `mission` → `peek` / `snapshot --out /tmp/mission1.snap` → `template_6a_snapshot_plan.py --from-snapshot /tmp/mission1.snap` → `stop`) и сохранить полученные `B`, `[0x9090]` и 5 адресов `DS:[0x6CE..0x826]` в фикстуру `tests/fixtures/` (без байтов снимка в Git).
2. **[`scripts/SkirmishAi.cs`](../scripts/SkirmishAi.cs), метод `TurnOf`:** заменить временный `new ResearchAddresses(0x70000000u + _aiArmy * 0x10000u, 0, 0)` на реальные линейные базы `DAT` из снимка (`ARMY__01`: `DS:[0x724]`, `ARMY__02`: `DS:[0x77A]`) — тогда `+6/+7` приказа `6Ah` (включая `ARMY__02:12` Лабораторию и все постройки из `23D03`) будут совпадать с оригиналом побайтно.
3. **Чем проверить:**
   - Python-проверка G41: `python3 tools/template_6a_snapshot_plan.py --check && python3 -m unittest tests/test_template_6a_snapshot_plan.py -v`.
   - Сверка снимка с формулой Unicorn: `python3 tools/template_6a_snapshot_plan.py --from-snapshot /tmp/mission1.snap` (проверит `all_5_armies_match_formula == true`).
   - C#-проверка ИИ после подстановки: `dotnet run --project tests/Northwind.Tests.csproj -- ai-scenario` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.
