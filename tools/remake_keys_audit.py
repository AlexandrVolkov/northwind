#!/usr/bin/env python3
"""G167 audit: remake hotkeys, contexts, ByNames vs ByGrid, rebinding, and key conflicts.

Parses ``remake/RemakeSettings.cs``, ``remake/RemakeCommands.cs``, ``remake/SkillCommands.cs``,
``remake/SmithyCommands.cs``, ``remake/RemakeOverlay.cs``, ``remake/KeyBoard.cs``, and
``scripts/SkirmishMain.cs`` live from source (no fragile file hashes) and writes/checks
``docs/remake-keys.md``.
"""
from __future__ import annotations

import argparse
import dataclasses
import difflib
import pathlib
import re
import sys


REPO = pathlib.Path(__file__).resolve().parent.parent
DOC_PATH = REPO / "docs" / "remake-keys.md"


@dataclasses.dataclass(frozen=True)
class KeyAct:
    act_id: str
    text: str
    usual: str
    cell: int

    @property
    def is_order(self) -> bool:
        return self.cell >= 0


@dataclasses.dataclass(frozen=True)
class Collision:
    layout: str
    key: str
    acts: tuple[KeyAct, ...]
    apart_only: bool


@dataclasses.dataclass(frozen=True)
class AuditResult:
    acts: tuple[KeyAct, ...]
    grid: str
    free_keys: tuple[str, ...]
    soldiers: tuple[str, ...]
    workers: tuple[str, ...]
    collisions_by_names: tuple[Collision, ...]
    collisions_by_grid: tuple[Collision, ...]
    global_vs_building_grid: tuple[tuple[KeyAct, str], ...]
    usual_not_in_free: tuple[KeyAct, ...]
    checks: dict[str, bool]
    symbols: dict[str, tuple[str, int]]


def _strip_comments(line: str) -> str:
    return re.sub(r"//.*", "", line)


def _find_symbol(repo: pathlib.Path, rel_path: str, pattern: str) -> tuple[str, int]:
    lines = (repo / rel_path).read_text(encoding="utf-8").splitlines()
    rx = re.compile(pattern)
    for idx, line in enumerate(lines, 1):
        if rx.search(line):
            return (rel_path, idx)
    raise ValueError(f"Pattern {pattern!r} not found in {rel_path}")


def parse_key_settings(repo: pathlib.Path) -> tuple[tuple[KeyAct, ...], str, tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    rs_text = (repo / "remake" / "RemakeSettings.cs").read_text(encoding="utf-8")
    rc_text = (repo / "remake" / "RemakeCommands.cs").read_text(encoding="utf-8")

    m_grid = re.search(r'public const string Grid\s*=\s*"([A-Z]+)"', rc_text)
    if not m_grid:
        raise ValueError("RemakeCommands.Grid not found")
    grid = m_grid.group(1)

    m_all = re.search(r"public static readonly Act\[\] All\s*=\s*\[(.*?)\];", rs_text, re.S)
    if not m_all:
        raise ValueError("KeySettings.All not found")
    acts: list[KeyAct] = []
    for m in re.finditer(r'new\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*Key\.([A-Za-z0-9_]+)(?:\s*,\s*(-?\d+))?\s*\)', m_all.group(1)):
        acts.append(KeyAct(m.group(1), m.group(2), m.group(3), int(m.group(4)) if m.group(4) is not None else -1))

    m_free = re.search(r"private static readonly Key\[\] Free\s*=\s*\[(.*?)\];", rs_text, re.S)
    free_keys = tuple(re.findall(r"Key\.([A-Za-z0-9_]+)", m_free.group(1))) if m_free else ()

    m_sw = re.search(r"Soldiers\s*=\s*\[([^\]]+)\].*?Workers\s*=\s*\[([^\]]+)\]", rs_text, re.S)
    soldiers = tuple(re.findall(r'"([^"]+)"', m_sw.group(1))) if m_sw else ()
    workers = tuple(re.findall(r'"([^"]+)"', m_sw.group(2))) if m_sw else ()
    return tuple(acts), grid, free_keys, soldiers, workers


def _is_apart(a: KeyAct, b: KeyAct, soldiers: set[str], workers: set[str]) -> bool:
    return a.is_order and b.is_order and (
        (a.act_id in soldiers and b.act_id in workers) or (b.act_id in soldiers and a.act_id in workers)
    )


def _find_collisions(
    acts: tuple[KeyAct, ...], key_fn, layout: str, soldiers: set[str], workers: set[str]
) -> tuple[Collision, ...]:
    groups: dict[str, list[KeyAct]] = {}
    for act in acts:
        groups.setdefault(key_fn(act), []).append(act)
    cols: list[Collision] = []
    for k, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        all_apart = all(
            _is_apart(members[i], members[j], soldiers, workers)
            for i in range(len(members))
            for j in range(i + 1, len(members))
        )
        cols.append(Collision(layout=layout, key=k, acts=tuple(members), apart_only=all_apart))
    return tuple(cols)


def run_audit(repo: pathlib.Path = REPO) -> AuditResult:
    acts, grid, free_keys, soldiers, workers = parse_key_settings(repo)
    s_set, w_set = set(soldiers), set(workers)

    def key_by_names(a: KeyAct) -> str:
        return a.usual

    def key_by_grid(a: KeyAct) -> str:
        return grid[a.cell] if a.is_order else a.usual

    cols_names = _find_collisions(acts, key_by_names, "ByNames", s_set, w_set)
    cols_grid = _find_collisions(acts, key_by_grid, "ByGrid", s_set, w_set)

    grid_letters = set(grid)
    global_vs_grid = tuple(
        (a, a.usual) for a in acts if not a.is_order and len(a.usual) == 1 and a.usual in grid_letters
    )
    free_set = set(free_keys)
    usual_not_in_free = tuple(
        a for a in acts if not a.is_order and not (len(a.usual) == 1 and "A" <= a.usual <= "Z") and a.usual not in free_set
    )

    overlay_text = (repo / "remake" / "RemakeOverlay.cs").read_text(encoding="utf-8")
    main_text = (repo / "scripts" / "SkirmishMain.cs").read_text(encoding="utf-8")
    skill_text = (repo / "remake" / "SkillCommands.cs").read_text(encoding="utf-8")

    map_active_block = overlay_text.split("public bool MapActive =>", 1)[1].split(";", 1)[0]
    unhandled_block = overlay_text.split("public override void _UnhandledInput", 1)[1].split("public bool OpenBuildings", 1)[0]

    checks = {
        "map_active_checks_window_open": "WindowOpen" in map_active_block,
        "unhandled_guards_window_open": "if (WindowOpen" in unhandled_block,
        "ctrl_fallthrough_empty_branch": "else if (key.CtrlPressed) { }" in unhandled_block,
        "hardcoded_key_b_open_buildings": "key.PhysicalKeycode == Key.B" in unhandled_block,
        "hardcoded_period_idle_worker": "key.PhysicalKeycode == Key.Period" in unhandled_block,
        "kinds_returns_next_kind": "return NextKind();" in overlay_text,
        "skill_hardcoded_flt": '"F", "L", "T"' in skill_text,
        "port_has_home_select_castle": "case Key.Home: SelectCastle();" in main_text,
        "port_has_enter_select_box": "case Key.Enter:" in main_text,
    }

    symbols = {
        "KeySettingsAll": _find_symbol(repo, "remake/RemakeSettings.cs", r"public static readonly Act\[\] All"),
        "KeySettingsFree": _find_symbol(repo, "remake/RemakeSettings.cs", r"private static readonly Key\[\] Free"),
        "KeySettingsApart": _find_symbol(repo, "remake/RemakeSettings.cs", r"private static bool Apart\("),
        "KeySettingsBind": _find_symbol(repo, "remake/RemakeSettings.cs", r"public static string\? Bind\("),
        "OverlayMapActive": _find_symbol(repo, "remake/RemakeOverlay.cs", r"public bool MapActive =>"),
        "OverlayUnhandled": _find_symbol(repo, "remake/RemakeOverlay.cs", r"public override void _UnhandledInput"),
        "OverlayCtrlEmpty": _find_symbol(repo, "remake/RemakeOverlay.cs", r"else if \(key\.CtrlPressed\) \{ \}"),
        "OverlayOpenB": _find_symbol(repo, "remake/RemakeOverlay.cs", r"key\.PhysicalKeycode == Key\.B"),
        "OverlayPeriod": _find_symbol(repo, "remake/RemakeOverlay.cs", r"key\.PhysicalKeycode == Key\.Period"),
        "OverlayKinds": _find_symbol(repo, "remake/RemakeOverlay.cs", r'case "kinds": return NextKind\(\);'),
        "CommandsCard": _find_symbol(repo, "remake/RemakeCommands.cs", r"public List<RemakeCommand> Card\(\)"),
        "CommandsPressKey": _find_symbol(repo, "remake/RemakeCommands.cs", r"public bool PressKey\("),
        "CommandsPlace": _find_symbol(repo, "remake/RemakeCommands.cs", r"private static \(int Cell, string Key\)\? Place\("),
        "SkillTaken": _find_symbol(repo, "remake/SkillCommands.cs", r'"F", "L", "T"'),
        "PanelCovers": _find_symbol(repo, "remake/RemakePanel.cs", r"public bool Covers\("),
        "PanelMenu": _find_symbol(repo, "remake/RemakePanel.cs", r'\("Дипломатия", ""'),
        "KeyBoardDraw": _find_symbol(repo, "remake/KeyBoard.cs", r"private void DrawKeys\(\)"),
        "PortUnhandled": _find_symbol(repo, "scripts/SkirmishMain.cs", r"public override void _UnhandledInput"),
        "PortPauseResume": _find_symbol(repo, "scripts/SkirmishMain.cs", r"resume\.PhysicalKeycode is Key\.Escape or Key\.Space"),
    }

    return AuditResult(
        acts=acts,
        grid=grid,
        free_keys=free_keys,
        soldiers=soldiers,
        workers=workers,
        collisions_by_names=cols_names,
        collisions_by_grid=cols_grid,
        global_vs_building_grid=global_vs_grid,
        usual_not_in_free=usual_not_in_free,
        checks=checks,
        symbols=symbols,
    )


def _loc(symbols: dict[str, tuple[str, int]], key: str) -> str:
    rel, line = symbols[key]
    return f"`{rel}:{line}`"


def render_doc(result: AuditResult) -> str:
    s = result.symbols
    c = result.checks

    global_acts = [a for a in result.acts if not a.is_order]
    order_acts = [a for a in result.acts if a.is_order]
    non_apart_names = [x for x in result.collisions_by_names if not x.apart_only]
    non_apart_grid = [x for x in result.collisions_by_grid if not x.apart_only]

    lines: list[str] = []
    lines.append("# Клавиши ремейка: занятые дважды, молчащие и утечки окон (G167)")
    lines.append("")
    lines.append(
        "Полный разбор клавиатуры и мыши ремейка во всех игровых положениях, в обоих готовых наборах "
        "(«По названиям» `ByNames` и «Сеткой QWERT» `ByGrid`) и после переназначения (`KeySettings.Bind`). "
        "Документ генерируется и проверяется скриптом `tools/remake_keys_audit.py`."
    )
    lines.append("")
    lines.append("## Сводка")
    lines.append("")
    lines.append(f"- **Действий в `KeySettings.All`:** **{len(result.acts)}** ({len(global_acts)} глобальных + {len(order_acts)} приказов карточке юнитов).")
    lines.append(f"- **Совпадений клавиш вне `Apart` (`ByNames` / `ByGrid`):** **{len(non_apart_names)} / {len(non_apart_grid)}**.")
    lines.append(
        f"- **Совпадений через `Apart` (ломают смешанный отряд воины + рабочие):** "
        f"**{len(result.collisions_by_names)}** в `ByNames` ({', '.join(f'`{x.key}`' for x in result.collisions_by_names)}) и "
        f"**{len(result.collisions_by_grid)}** в `ByGrid` ({', '.join(f'`{x.key}`' for x in result.collisions_by_grid)})."
    )
    not_free = ", ".join(f"`{a.act_id}` (`{a.usual}`)" for a in result.usual_not_in_free) or "нет"
    lines.append(f"- **Глобальных клавиш по умолчанию, забытых в `KeySettings.Free`:** {not_free}.")
    lines.append("- **Найдено ошибок и пробелов:** **10** (`K01`–`K10`).")
    lines.append("")
    lines.append("## Таблица действий по положениям и наборам клавиш")
    lines.append("")
    lines.append("| Положение | Набор «По названиям» (`ByNames`) | Набор «Сеткой QWERT» (`ByGrid`) | Щелчки мыши | Проблемы |")
    lines.append("| --- | --- | --- | --- | --- |")

    ctx_rows = [
        (
            "Ничего не выбрано",
            "Глобальные (`F1..F3`, `F6..F8`, `F10`, `F12`, `Backspace`, `Space`, `End`, `Insert`, `O`, `N`, `J`, `` ` ``, `Pause`, `+`/`−`), `1..9`, `Ctrl/Shift+F5..F8`, `F5`/`F9`, **плюс** `B` (выбрать замок), `.` (рабочий), `Home` (замок), `Enter` (рамка экрана), `Tab` (карта похода!), `Ctrl+A` (войско), `Ctrl+F1/F4/Space/…` (утечка в порт!)",
            "То же, т.к. глобальные клавиши в `ByGrid` не меняются; `B` всё равно жёстко открывает постройки замка",
            "ЛКМ: выбор / рамка; двойной ЛКМ или `Ctrl+ЛКМ`: все такие же на экране; ЛКМ по контуру разрушенного — отстроить; ПКМ по контуру/плану — снять",
            "`K03`, `K04`, `K05`, `K08`, `K09`",
        ),
        (
            "Рабочий (пустой / с грузом)",
            "Пустой: `M` идти, `S` стоять, `P` патруль, `A` атака, `G` рубить лес, `V` шахта, `B` (если копать/строить), `R` раненых домой, `U` в поход; с грузом: `C` отнести груз (`Id=\"K\"`)",
            "По сетке `QWERTASDFGZXCVB`: `Q` идти, `W` стоять, `R` патруль, `T` атака, `A` лес, `S` шахта, `D` отнести груз, `F` раненых, `B` в поход",
            "ПКМ по дереву/шахте/замку/врагу; `Shift+ПКМ` — цепочка приказов",
            "`K01`, `K02` (в смешанном)",
        ),
        (
            "Отряд воинов (один / несколько типов)",
            "`M` идти, `S` стоять, `H` держать, `P` патруль, `A` атака, `C` захватить, `F` построиться, `L` вместе, `R` раненых, `T` отступить, `E` опытных, `W` раненых выбрать, `U` в поход, `I` вещи (герой), `B` построить замок (герой); умения: `Q`/`D`/`X`/`Z`/`Y`/`O`→резерв; `Tab` листает типы (при ≥2 типах) или **открывает карту** (при 1 типе!)",
            "`Q` идти, `W` стоять, `E` держать, `R` патруль, `T` атака, `A` захватить, `S` построиться, `D` вместе, `F` раненых, `G` отступить, `Z` построить, `X` вещи, `C` опытных, `V` раненых выбрать, `B` в поход; умения подбираются из свободных, но `SkillCommands:24` всё равно резервирует буквы `F,L,T`",
            "ПКМ: идти/атака/захват (`O` переключает захват↔сломать); `Ctrl+1..9` запомнить, `Shift+1..9` добавить; ЛКМ по ряду умений — применить, ПКМ — автоприменение",
            "`K04` (резерв `F,L,T`), `K05` (`Tab`)",
        ),
        (
            "Смешанный отряд (воины + рабочие)",
            "**КОНФЛИКТ `C`**: на карточке одновременно «Захватить» (`5`) и «Отнести груз» (`7`), обе с буквой **`C`** — вторая не срабатывает!",
            "**3 КОНФЛИКТА**: `A` (ячейка `5`: «Захватить» и «Рубить лес» перекрываются!), `S` (ячейка `6`: «Шахта» вытесняет «Построиться»), `D` (ячейка `7`: «Отнести груз» вытесняет «Идти вместе»)",
            "ПКМ выбирает действие по цели; `Tab` переключает типы",
            "**`K01`, `K02`**",
        ),
        (
            "Подкупленные оборотни",
            "`M` уйти тайно, `S` ждать, `A` атаковать (раскрыться), `R` к своему замку",
            "`Q` уйти тайно, `W` ждать, `T` атаковать, `F` к замку (`TurncoatCommands.cs:22` берёт `KeySettings.Letter`)",
            "ПКМ по земле — уйти тайно, по врагу — сблизиться и раскрыться",
            "Кнопка выбора оборотней (`TurncoatRect`) без клавиши (`K07`)",
        ),
        (
            "Замок / Казарма / Конюшня / Завод",
            "Фиксированная сетка здания `QWERTASDFGZXCVB` (не меняется между `ByNames` и `ByGrid`): `Q..G` найм/постройки (`Shift`+буква = 5 шт.), `G` повтор заказа, `Z` построить, `X` отмена, `C` ремонт, `V` автопочинка, свободная ячейка — переход на страницу «Умения войск»; «Разрушить» без клавиши (намеренно)",
            "Та же сетка `QWERTASDFGZXCVB` (глобальные `O`/`N`/`J` не пересекаются с ней)",
            "ЛКМ по иконке очереди — отмена 1 заказа; колесо над бойцом — целевой запас; ПКМ по карте — точка сбора",
            "Отмена очереди и целевой запас без клавиш (`K07`)",
        ),
        (
            "Кузница / Лаборатория / Ворота / Прочие здания",
            "Кузница: `Q..G` 10 улучшений (стр. 0) / `Q..R` 4 особых (стр. 1), `Z` переключение страниц, `C` ремонт, `V` автопочинка. Лаборатория: `Q` «Вход» (экран порта), `W/E/R` 3 исследования, `C`/`V`. Ворота: `Q` открыть, `W` закрыть, `E` автомат, `C`/`V`",
            "Та же сетка `QWERTASDFGZXCVB`",
            "ЛКМ по очереди кузницы — отмена ковки; ПКМ по иконке всех ворот (`GatesRect`) — автомат для всех",
            "Нет клавиши «все ворота в автомат» (`K07`)",
        ),
        (
            "Открытое окно ремейка (`F8` Сохранения, `J` Журнал, `U` Поход, Подкуп) vs Настройки (`F7`)",
            "Настройки (`F7`): перехватывают всю клавиатуру (`Esc` / `F7` закрывают). **Остальные 4 окна (`F8`/`J`/`U`/Подкуп): `Esc` закрывает, но ВСЕ остальные клавиши (`1..9`, `A..Z`, `F1..F6`, `Space`, `End`, `Insert`, `O`, `N`, `+`/`−`) УТЕКАЮТ В ИГРУ!**",
            "То же — все 4 окна пропускают и клавиатуру, и щелчки мимо `ReturnBox` прямо в игру",
            "Щелчки внутри `ReturnBox` обрабатываются окном; **щелчки по карте вокруг `ReturnBox` уходят в `OrderAt` и отдают приказы!**",
            "**`K06`**",
        ),
        (
            "Пауза (тактическая `Halted` vs пауза порта `Battle.Paused`)",
            "`Pause` включает тактическую паузу (`Halted`: время стоит, все клавиши и приказы работают). Если нажать `Ctrl+Space` (утечка в порт!), включается жёсткая пауза порта (`Battle.Paused`: все клавиши ремейка молчат, снимается `Pause`, `Esc` или `Space`)",
            "То же; на тактической паузе `Space` не снимает паузу, а прыгает к последнему событию (`\"event\"`)",
            "На тактической паузе мышь работает полностью; на паузе порта мышь на карте заблокирована",
            "`K05`, `K08`, `K10`",
        ),
        (
            "Выбор места или цели (`PendingOrder`, `Placing*`, `Aiming`)",
            "`Esc` отменяет `Aiming` (умение), `PendingOrder` (атака/патруль/отступить/построиться) или постройку; другие буквы карточки и глобальные клавиши остаются активны",
            "То же",
            "ЛКМ подтверждает (`Shift+ЛКМ` повторяет постройку или добавляет шаг цепочки); ПКМ отменяет инструмент",
            "После переназначения и в `ByGrid` работает согласованно, кроме `K01`–`K04`",
        ),
    ]
    for r in ctx_rows:
        lines.append("| " + " | ".join(r) + " |")

    lines.append("")
    lines.append("## Совпадения клавиш в `KeySettings.All`")
    lines.append("")
    lines.append(
        "Все перечисленные ниже пары разрешены правилом `KeySettings.Apart` (солдаты vs рабочие), но в смешанном отряде ломают управление:"
    )
    lines.append("")
    lines.append("| Набор | Клавиша | Действия | Эффект в смешанном отряде |")
    lines.append("| --- | --- | --- | --- |")
    for col in list(result.collisions_by_names) + list(result.collisions_by_grid):
        names = ", ".join(f"`{a.act_id}` («{a.text}», яч. {a.cell})" for a in col.acts)
        same_cell = len({a.cell for a in col.acts}) == 1
        ids_set = {a.act_id for a in col.acts}
        if not col.apart_only:
            effect = "**ПРЯМОЙ КОНФЛИКТ (не в `Apart`)**"
        elif not same_cell:
            effect = "Обе кнопки на карточке с одной буквой; `PressKey` срабатывает только на первую (`K01`)"
        elif ids_set == {"C", "G"}:
            effect = "Обе кнопки попадают в ячейку `5` и перекрываются на экране (`K02`)"
        else:
            effect = "Слот рабочего занимает ячейку, `Extra(...)` молча вытесняет кнопку воина (`K02`)"
        lines.append(f"| `{col.layout}` | `{col.key}` | {names} | {effect} |")

    lines.append("")
    lines.append("## Список ошибок (`K01`–`K10`)")
    lines.append("")

    findings = [
        (
            "K01",
            "Высокая — двойная клавиша в `ByNames`",
            "Клавиша `C` занята одновременно командами «Захватить» и «Отнести груз»",
            f"{_loc(s, 'KeySettingsAll')} (`remake/RemakeSettings.cs`) и {_loc(s, 'CommandsPressKey')} (`remake/RemakeCommands.cs`)",
            "В `KeySettings.All` и `\"C\"` («Захватить», яч. `5`), и `\"K\"` («Отнести груз», яч. `7`) имеют `Usual = Key.C`. При выборе смешанного отряда (воин + рабочий с грузом) обе кнопки стоят на карточке с буквой `C`, но `PressKey` берёт первую совпавшую — вторая кнопка с буквой `C` не срабатывает.",
        ),
        (
            "K02",
            "Высокая — 3 двойные клавиши и перекрытие ячеек в `ByGrid`",
            "В наборе «Сеткой QWERT» пары `A` (яч. 5), `S` (яч. 6) и `D` (яч. 7) конфликтуют в смешанном отряде",
            f"{_loc(s, 'KeySettingsAll')}, {_loc(s, 'KeySettingsApart')} (`remake/RemakeSettings.cs`) и {_loc(s, 'CommandsCard')} (`remake/RemakeCommands.cs`)",
            "В `ByGrid` у смешанного отряда: (1) «Захватить» и «Рубить лес» делят ячейку `5` и букву `A` (обе добавляются в `card` и рисуются друг на друге, работает только первая); (2) «Работать в шахте» (яч. `6`) вытесняет «Построиться» (`S`), т.к. `Extra` проверяет свободу ячейки; (3) «Отнести груз» (яч. `7`) вытесняет «Идти вместе» (`D`). Те же 3 пары одинаковых букв видны прямо в памятке `KeyBoard.cs`.",
        ),
        (
            "K03",
            "Высокая — окно пропускает клавиши и мышь в игру",
            "Открытые окна Сохранений (`F8`), Журнала (`J`), Похода (`U`) и Подкупа не блокируют клавиатуру и щелчки мимо `ReturnBox`",
            f"{_loc(s, 'OverlayMapActive')}, {_loc(s, 'OverlayUnhandled')} (`remake/RemakeOverlay.cs`: `map_active_checks_window_open = {c['map_active_checks_window_open']}`, `unhandled_guards_window_open = {c['unhandled_guards_window_open']}`) и {_loc(s, 'PanelCovers')} (`remake/RemakePanel.cs`)",
            "В `RemakeOverlay._UnhandledInput` клавиатура перехвачена только при `SettingsPage != null`. При открытых `F8`, `J`, `U` или окне подкупа нажатие `1..9`, `A..Z`, `F6` (тревога), `End` (ворота), `Insert` (дань), `Space` или щелчок по карте вокруг `ReturnBox` **проходят прямо в игру** и отдают приказы (т.к. стоит `TimeStopped`, а не `Battle.Paused`).",
        ),
        (
            "K04",
            "Высокая — `Ctrl+<клавиша>` утекает в порт",
            "Пустая ветка `else if (key.CtrlPressed) { }` пропускает `Ctrl+F1/F4/Space/C/F/T/M/X/F2/F3` в `SkirmishMain._UnhandledInput`",
            f"{_loc(s, 'OverlayCtrlEmpty')} (`remake/RemakeOverlay.cs`: `ctrl_fallthrough_empty_branch = {c['ctrl_fallthrough_empty_branch']}`) и {_loc(s, 'PortUnhandled')} (`scripts/SkirmishMain.cs`)",
            "`SkirmishMain._UnhandledInput` в `switch (key.PhysicalKeycode)` не проверяет `!key.CtrlPressed`. В результате в ремейке `Ctrl+F4` снимает туман войны в обход читов, `Ctrl+F1` открывает отладочную панель порта, `Ctrl+Space` включает жёсткую паузу порта, `Ctrl+F2` сохраняет резерв / прыгает на следующую карту (в тесте), `Ctrl+F3` грузит резерв, а `Ctrl+C`/`F`/`T`/`M`/`X` выполняют старые хоткеи порта.",
        ),
        (
            "K05",
            "Высокая — двойное поведение `Tab` и утечка `Enter`/`Home`",
            "`Tab` при 0–1 типе в выделении открывает карту похода, а `Enter` и `Home` утекают в порт",
            f"{_loc(s, 'OverlayKinds')} (`remake/RemakeOverlay.cs`: `kinds_returns_next_kind = {c['kinds_returns_next_kind']}`) и {_loc(s, 'PortUnhandled')} (`scripts/SkirmishMain.cs`)",
            "`Do(\"kinds\")` возвращает `NextKind()`, который при одном типе бойцов или пустом выборе возвращает `false` — `Tab` не помечается обработанным и падает в `SkirmishMain.cs:1021`, открывая карту похода (хотя для карты назначена `N`). Также не перехвачены `Home` (дублирует `Backspace` — к замку) и `Enter` (выделяет всех на экране).",
        ),
        (
            "K06",
            "Средняя — баг переназначения `F12` и обход `Apart`",
            "`Key.F12` забыт в `KeySettings.Free`: после переназначения «Графика» вернуть `F12` нельзя",
            f"{_loc(s, 'KeySettingsAll')}, {_loc(s, 'KeySettingsFree')} и {_loc(s, 'KeySettingsBind')} (`remake/RemakeSettings.cs`)",
            "`\"graphics\"` имеет `Usual = Key.F12`, но `Key.F12` отсутствует в `KeySettings.Free`. Если игрок сменит клавишу графики, вернуть `F12` через настройки невозможно («Эта клавиша занята игрой»). Кроме того, при `Bind` на общую клавишу `C` у `Apart`-пары (`C`/`K`) обе команды переезжают на старую клавишу вместе, сохраняя дубль.",
        ),
        (
            "K07",
            "Средняя — действия без клавиши",
            "Ряд частых кнопок ремейка доступен только мышью и не имеет горячей клавиши",
            f"{_loc(s, 'PanelMenu')} (`remake/RemakePanel.cs`), `RemakePanel.cs:156,162,164,177-178`",
            "Без клавиши: «Дипломатия» (верхняя строка), «Осторожный герой» (`CarefulRect`), «Выбрать оборотней» (`TurncoatRect`), «Подкупить» (`BribeButton`), «Все ворота в автомат» (только ПКМ по `GatesRect`; `End` лишь открывает/закрывает), «Автоприменение умения» (только ПКМ), отмена заказа в очереди (`QueueRect`) и целевой запас (только колесо). Отсутствие клавиши у «Разрушить» намеренное.",
        ),
        (
            "K08",
            "Средняя — жёстко вшитые буквы `B`, `.` и резерв `F,L,T`",
            "`OpenBuildings` привязан к `Key.B`, `.` дублирует `F3`, а `SkillCommands` резервирует буквальные `F,L,T` даже в `ByGrid` и после переназначения",
            f"{_loc(s, 'OverlayOpenB')}, {_loc(s, 'OverlayPeriod')} (`remake/RemakeOverlay.cs`) и {_loc(s, 'SkillTaken')} (`remake/SkillCommands.cs`)",
            "1) В `ByGrid` буква «Построить» — `Z`, а `B` занята «В поход», но `RemakeOverlay:190` всё равно жёстко слушает `Key.B` для открытия построек замка (этого действия нет и в `KeySettings.All`). "
            "2) `Key.Period` (`.`) жёстко вызывает `NextIdleWorker()`, не отображаясь в памятке `KeyBoard.cs`. "
            "3) `SkillCommands.cs:24` забирает буквы `\"F\", \"L\", \"T\"` буквальными строками вместо `KeySettings.Letter(...)`, блокируя их для умений даже в `ByGrid`.",
        ),
        (
            "K09",
            "Низкая — расхождения памятки `KeyBoard.cs` и подсказок",
            "Памятка не перечисляет `B`, `.`, `Enter`, `Home`, `Ctrl+A`, `Esc`, `Alt+Enter`, а на плашке паузы не указана клавиша снятия",
            f"{_loc(s, 'KeyBoardDraw')} (`remake/KeyBoard.cs`) и `remake/RemakePanel.cs:491`",
            "Игрок не узнает из памятки о `B` (к постройкам замка), `.` (свободный рабочий), `Esc`, `Enter`, `Home`, `Alt+Enter`; в `ByGrid` памятка показывает 3 дубля (`A`, `S`, `D`). Плашка «Пауза. Приказы можно отдавать» не называет `Pause`, и нажатие привычного `Space` уводит камеру на последнее событие.",
        ),
        (
            "K10",
            "Низкая — несогласованность снятия паузы порта после переназначения `pause`",
            "`SkirmishMain._UnhandledInput` жёстко снимает `Battle.Paused` по `Esc`/`Space` независимо от `KeySettings`",
            f"{_loc(s, 'PortPauseResume')} (`scripts/SkirmishMain.cs`) и {_loc(s, 'OverlayUnhandled')} (`remake/RemakeOverlay.cs:167`)",
            "Если порт поставлен на паузу (`Battle.Paused`, например через меню порта или утечку `Ctrl+Space`), `Space` снимает паузу, хотя в ремейке `Space` — прыжок к событию, а пауза может быть переназначена на другую клавишу.",
        ),
    ]

    for kid, kind, title, where, detail in findings:
        lines.append(f"### {kid}. {title} ({kind})")
        lines.append(f"- **Место в коде:** {where}.")
        lines.append(f"- **Как проявляется:** {detail}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G167 remake keys and conflicts.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/remake-keys.md")
    group.add_argument("--check", action="store_true", help="Check docs/remake-keys.md against live source")
    args = parser.parse_args(argv)

    result = run_audit(REPO)
    doc = render_doc(result)

    if args.write:
        DOC_PATH.write_text(doc, encoding="utf-8")
        print(
            f"Wrote {DOC_PATH.relative_to(REPO)}: {len(result.acts)} KeySettings acts, "
            f"{len(result.collisions_by_names)} ByNames / {len(result.collisions_by_grid)} ByGrid collisions."
        )
        return 0

    if not DOC_PATH.exists():
        print(f"Missing {DOC_PATH.relative_to(REPO)}; run with --write", file=sys.stderr)
        return 1
    current = DOC_PATH.read_text(encoding="utf-8")
    if current != doc:
        diff = "".join(
            difflib.unified_diff(
                current.splitlines(keepends=True),
                doc.splitlines(keepends=True),
                fromfile="docs/remake-keys.md (actual)",
                tofile="docs/remake-keys.md (expected)",
            )
        )
        print(diff, file=sys.stderr)
        return 1
    print(
        f"OK: {DOC_PATH.relative_to(REPO)} matches live audit ({len(result.acts)} acts, "
        f"{len(result.collisions_by_names)} ByNames / {len(result.collisions_by_grid)} ByGrid collisions)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
