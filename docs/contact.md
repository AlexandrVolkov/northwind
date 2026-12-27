# G45: Поиск цели `D895`, первый контакт `F250` и дедупликация очереди `EDD5`/`EE69`

Документ и фикстура [`tests/fixtures/contact-f250-oracle.json`](../tests/fixtures/contact-f250-oracle.json)
сгенерированы инструментом [`tools/contact_f250_oracle.py`](../tools/contact_f250_oracle.py) на непатченном
`NORWIND.EXE` (`LE:1` + `LE:3`) и реальном `ARMY__02.DAT` в Unicorn.

## 1. Порядок установления контактов в оригинале (`NORWIND.EXE`)

### 1.1. Инициализация при загрузке миссии (`LE:1 0x26DD`)

- `26C6..26D4`: для каждого участника очищаются все 8 слотов очереди сообщений (`participant + 0x34`, шаг `0x0E`, байт `+0 = 0xFF`).
- `26D6..26E4`: для каждого участника `p` ставится контакт с последним/нейтральным слотом `[0x1971] = N - 1`: `participant[p][+0xB9 + [0x1971]] = 1`. Остальные значения `Relations[p, q]` берутся из сценария (`SCN +0x3A + q`). В порте это воспроизводит `Skirmish.InitializeDiplomacy`.

### 1.2. Кто и когда вызывает `F250`

Прямых `call 0xF250` в `LE:1` и `WRK` нет. `F250` записана в таблице типов сообщений `DS:0x0EFB` (`LE:3`, шаг `0x13`)
в слоте **типа 3** (`DS:0x0F34`: обработчик `+8 = 0xF250`, срок жизни `+0x0C = 512` тактов / `0x200`).
Вызов `EDD5` (`EE2A: call dword ptr [esi + 8]`) с `AL = 3` происходит ровно из **двух** мест всего бинаря:

1. **`LE:1 0xD997` (внутри `D895` = `FS:17B`, поиск цели):**
   - На каждом кандидате `EDI` из `D7B1` (`D95E..D99D`), после проверки видимости (`EDI[+20] & (1 << owner)`) и жизни (`EDI[+19] > DAT[+46]`), проверяется `participant[owner][+0xB9 + their] == 0` (`D964`).
   - Если контакта нет и у цели сброшен флаг `DAT[+40] & 0x20` (`D96E`), формируется `EBP = (their << 16) | ((y >> 5) << 8) | (x >> 5)`, задаются `AL = 3`, **`AH = owner`** (`D994: mov ah, bl`), `BL = owner`, `BH = their`, вызывается `EDD5` (`D997`), и затем `D99D: jmp 0xDA21` **пропускает** этого кандидата на текущем вызове `D895`.
2. **`LE:1 0xF285` (рекурсивно из самой `F250`):**
   - `F25A`: записывает `Relations[BL, BH] = 1` (`DS:[0xF5 * BL + BH + 0xA33] = 1`).
   - `F26C`: проверяет `Relations[BH, BL] == 0`. Если обратного контакта ещё нет — меняет `BH ↔ BL`, ставит `AL = 3`, **`AH = new_BL`**, перепаковывает `EBP = (old_BL << 16) | word[EDI + 0x0A]` и рекурсивно вызывает `EDD5` (`F285`), чтобы вторая сторона тоже получила сообщение 3 и `Relations[BH, BL] = 1`.

Другие записи в `+0xB9`/`0xA33` в `LE:1` (`10E75` перенос регионов кампании и `23A7B`/`23A8B` = `23A6E` объявление войны/мира/союза) `F250` не вызывают.

### 1.3. Блокировка повторного сообщения 3 в `EDD5`/`EE69` и очистка в `EEBB`

- `EDD5` первой инструкцией вызывает `EE69` (`EDDA: jne 0xEDFA`), которая ищет в 8 слотах очереди `BL` запись с `(slot[0] == AL) && (slot[9] == AH)`. Для сообщения 3 оба вызова (`D997` и `F285`) передают **`AH = BL`** (собственный слот владельца очереди, а не `their`!).
- Пока в очереди `owner` висит неочищенное сообщение `(Type=3, Other=owner)`, **любое** повторное `EDD5(AL=3, AH=owner, BL=owner, BH=any)` отклоняется (`AL = 0xFF`) **до вызова `F250`**. Из-за этого:
  - `owner` не может установить контакт с третьим участником `C` до истечения/очистки предыдущего сообщения 3;
  - если при встрече `A` и `B` очередь `A` пуста, а у `B` уже лежит `(Type=3, Other=B)`, то `F250` ставит `Relations[A, B] = 1`, но рекурсивный `EDD5` в очередь `B` отклоняется, оставляя **односторонний контакт** (`Relations[A, B] = 1`, `Relations[B, A] = 0`).
- В оригинале истёкшие сообщения чистит `LE:1 0xEEBB` (вызывается из шага мира `0xD401` каждые 32 такта при `([0x19E9] + 0x0F) & 0x1F == 0`: если `slot.Deadline <= [0x1CA9]`, то `slot[0] = 0xFF`).
- **Критическая находка в порте:** `OriginalUnitActions.FEEBB` уже перенесён в `scripts/OriginalUnitActions.cs`, но в `scripts/Skirmish*.cs` очистка очереди по `Deadline` сейчас **НЕ вызывается** — из-за этого в живой схватке после первого контакта сообщение `(Type=3, Other=owner)` остаётся в `Diplomacy.Queue` навсегда (до войны/`EEFA`) и блокирует последующие первые контакты `owner` с другими участниками!

## 2. Сценарии оракула Unicorn (непатченный `NORWIND.EXE`)

| № | Сценарий | `clock` | `D895` (`target_rel`, `ZF`, `enemies`) | `Relations` после | Очереди `msg 3` после |
|---:|---|---:|---|---|---|
| 1 | `d895_first_contact_skips_and_sets_mutual` — D895 без контакта: пропускает врага, но EDD5 → F250 → EDD5 ставит взаимный контакт | 1000 | `0x0`, `ZF=1`, `EAX=0` | `0→1:1, 1→0:1, 0→2:0, 2→0:0` | Q[0][0]:t=3,o=0,p=0x00010507; Q[1][0]:t=3,o=1,p=0x00000507 |
| 2 | `d895_after_contact_finds_enemy` — Повторный D895 после контакта: находит врага (0x80) и не добавляет сообщений | 1000 | `0x80`, `ZF=0`, `EAX=1` | `0→1:1, 1→0:1, 0→2:0, 2→0:0` | Q[0][0]:t=3,o=0,p=0x00010507; Q[1][0]:t=3,o=1,p=0x00000507 |
| 3 | `edd5_rejects_second_msg3_blocks_third_party` — EDD5/EE69 с незакрытым msg 3 (Other=0): отклоняет контакт с участником 2 (Relations[0,2] остаётся 0) | 1000 | `0x0`, `ZF=1`, `EAX=0` | `0→1:1, 1→0:1, 0→2:0, 2→0:0` | Q[0][0]:t=3,o=0,p=0x00010507; Q[1][0]:t=3,o=1,p=0x00000507 |
| 4 | `eebb_expires_msg3_then_third_party_succeeds` — EEBB (tick=0x11, clock=1512) очищает истёкший msg 3 → D895 устанавливает контакт с участником 2 и затем находит 0xC0 | 1512 | 1-й: `0x0` (`ZF=1`); 2-й: `0xC0` (`ZF=0`, `EAX=1`) | `0→1:1, 1→0:1, 0→2:1, 2→0:1` | Q[0][0]:t=3,o=0,p=0x00020506; Q[2][0]:t=3,o=2,p=0x00000506 |
| 5 | `f250_recursive_edd5_blocked_gives_one_way_contact` — Односторонний контакт: в очереди получателя 1 уже лежит msg 3 (Other=1) → Relations[0,1]=1, Relations[1,0]=0 | 2000 | `0x0`, `ZF=1`, `EAX=0` | `0→1:1, 1→0:0, 0→2:0, 2→0:0` | Q[0][0]:t=3,o=0,p=0x00010507; Q[1][0]:t=3,o=1,p=0x00020505 |

## 3. Какие проверки схватки и тесты сейчас ставят контакт вручную

| Файл | Вид | Код в текущем дереве |
|---|---|---|
| `tests/BattleTurnChecks.cs` | `manual_relations_1` | `battle.Diplomacy.Hostile[me] \|= 1u << foe; battle.Diplomacy.Hostile[foe] \|= 1u << me; battle.Diplomacy.Relations[me, foe] = battle.Diplomacy` |
| `tests/ContainerChecks.cs` | `manual_relations_1` | `battle.Diplomacy.Relations[last, player] = 1; battle.Diplomacy.Hostile[last] &= ~(1u << player);` |
| `tests/DeathEffectChecks.cs` | `manual_relations_1` | `private static void War(Skirmish battle, byte a, byte b) { battle.Diplomacy.Hostile[a] \|= 1u << b; battle.Diplomacy.Hostile[b] \|= 1u << a; b` |
| `tests/DialogChecks.cs` | `manual_relations_1` | `battle.Diplomacy.Relations[mage, player] = 1; battle.Diplomacy.Relations[player, mage] = 1;   // they have met` |
| `tests/HermitOfferChecks.cs` | `manual_relations_1` | `else { b.Diplomacy.Relations[me, mage] = b.Diplomacy.Relations[mage, me] = 1; b.Inventory[0] = 0x14; }` |
| `tests/HermitThingsChecks.cs` | `manual_relations_1` | `battle.Diplomacy.Relations[slot, owner] = battle.Diplomacy.Relations[owner, slot] = 1;` |
| `tests/OriginalAiChecks.cs` | `mock_contact_true` | `public bool Contact(byte owner) => true;` |
| `tests/OriginalAiChecks.cs` | `mock_contact_true` | `public bool Contact(byte owner) => true;` |
| `tests/PlayerMessageChecks.cs` | `manual_relations_1` | `b.Diplomacy.Relations[me, enemy] = b.Diplomacy.Relations[enemy, me] = 1; b.Diplomacy.Hostile[me] = b.Diplomacy.Hostile[enemy] = 0;` |
| `tests/RemakeBalance.cs` | `manual_relations_1` | `b.Diplomacy.Hostile[me] \|= 1u << he; b.Diplomacy.Hostile[he] \|= 1u << me; b.Diplomacy.Relations[me, he] = b.Diplomacy.Relations[he, me] = 1;` |
| `tests/RemakeBribeChecks.cs` | `manual_relations_1` | `if (war) { w.Diplomacy.Hostile[p] \|= 1u << e; w.Diplomacy.Hostile[e] \|= 1u << p; } w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p]` |
| `tests/RemakeBribeChecks.cs` | `manual_relations_1` | `b.Diplomacy.Relations[me, he] = b.Diplomacy.Relations[he, me] = 0; Check(!b.Bribe(he, 50), "Strangers cannot be bribed"); b.Diplomacy.Relati` |
| `tests/RemakeCheatChecks.cs` | `manual_relations_1` | `w.Diplomacy.Hostile[p] \|= 1u << e; w.Diplomacy.Hostile[e] \|= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return ` |
| `tests/RemakeChecks.cs` | `manual_relations_1` | `byte me = (byte)b.Rules.PlayerSlot, foe = (byte)b.Rules.EnemySlot; b.Diplomacy.Relations[me, foe] = b.Diplomacy.Relations[foe, me] = 1;` |
| `tests/RemakeGradeChecks.cs` | `manual_relations_1` | `w.Diplomacy.Hostile[p] \|= 1u << e; w.Diplomacy.Hostile[e] \|= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return ` |
| `tests/RemakeSkillsChecks.cs` | `manual_relations_1` | `b.Diplomacy.Hostile[me] \|= 1u << he; b.Diplomacy.Hostile[he] \|= 1u << me; b.Diplomacy.Relations[me, he] = b.Diplomacy.Relations[he, me] = 1;` |
| `tests/RemakeSmithyChecks.cs` | `manual_relations_1` | `w.Diplomacy.Hostile[p] \|= 1u << e; w.Diplomacy.Hostile[e] \|= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return ` |
| `tests/RemakeTowerChecks.cs` | `manual_relations_1` | `w.Diplomacy.Hostile[p] \|= 1u << e; w.Diplomacy.Hostile[e] \|= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return ` |
| `tests/ShotTest.cs` | `manual_relations_1` | `b.Diplomacy.Relations[6, 0] = 1; b.Diplomacy.Relations[0, 6] = 1; b.PickUp(b.Hero, 6);` |
| `tests/SiegeChecks.cs` | `manual_relations_1` | `bool shut = traps.All(r => (Mask(r) & 1) != 0); home.Diplomacy.Relations[mage, 0] = 1; home.Diplomacy.Relations[0, mage] = 1;` |
| `tests/SiegeChecks.cs` | `manual_relations_1` | `first.Diplomacy.Relations[mage, player] = 1; first.Diplomacy.Relations[player, mage] = 1;` |

- В [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (`InitializeDiplomacy`): стартовый контакт всех участников с последним/нейтральным слотом (`Diplomacy.Relations[p, count - 1] = 1`, соответствует `LE:1 0x26DD`) — **найден**.

## 4. Команды воспроизведения

```bash
python3 tools/contact_f250_oracle.py --game /tmp/game/Program_Executable_Files --write
python3 tools/contact_f250_oracle.py --check
python3 -m unittest tests/test_contact_f250_oracle.py
```

## Что сделать Claude

1. **Подключить очистку истёкших сообщений очереди (`EEBB`) в тик схватки:**
   - Файл: [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (основной тик `Advance`/`Step`, шаг каждые 32 такта при `((_globalTick + 0x0f) & 0x1f) == 0`, аналогично [`OriginalUnitActions.FEEBB`](../scripts/OriginalUnitActions.cs) / [`OriginalWorldStep.cs`](../scripts/OriginalWorldStep.cs)).
   - Точное изменение: обновлять `Diplomacy.Time = (uint)(Elapsed * 72.8165)` и очищать все слоты `Diplomacy.Queue[p, s]` (`Type = 0xff`), у которых `Type != 0xff && Deadline <= Diplomacy.Time`, чтобы сообщение 3 (срок жизни `512` тиков `1CA9`) не блокировало `EDD5`/`EE69` на все последующие первые контакты с третьими участниками.
   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` + новый C#-тест в `tests/` по 5 сценариям из `tests/fixtures/contact-f250-oracle.json`.
2. **Постепенно перевести проверки схватки с ручного `Diplomacy.Relations[a, b] = 1` на естественный контакт через `D895 → EDD5 → F250` (где сценарий проверяет живой бой/встречу):**
   - Файлы: [`tests/DialogChecks.cs`](../tests/DialogChecks.cs), [`tests/ShotTest.cs`](../tests/ShotTest.cs), [`tests/ContainerChecks.cs`](../tests/ContainerChecks.cs), [`tests/SiegeChecks.cs`](../tests/SiegeChecks.cs).
   - Точное изменение: там, где проверяется встреча юнита игрока с магом/врагом, прогонять `D895`/`Advance` до контакта (или явно документировать в комментарии, что тест проверяет пост-контактную фазу); после подключения `EEBB` проверять и контакт с двумя разными участниками подряд.
   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` и `python3 -m unittest tests/test_contact_f250_oracle.py`.
