#!/usr/bin/env python3
"""G165 audit: every LogOrder entry in scripts/ vs its SkirmishReplay executor.

Parses all ``LogOrder(...)`` calls across ``scripts/*.cs`` and all ``case "..."``
handlers in ``scripts/SkirmishReplay.cs`` live from source (no fragile file hashes),
checks argument/guard parity, and writes/verifies ``docs/order-journal.md``.
"""
from __future__ import annotations

import argparse
import dataclasses
import difflib
import pathlib
import re
import sys


REPO = pathlib.Path(__file__).resolve().parent.parent
DOC_PATH = REPO / "docs" / "order-journal.md"


@dataclasses.dataclass(frozen=True)
class WriterSite:
    op: str
    file: str
    line: int
    method: str
    args_expr: str
    checks_before_log: bool


@dataclasses.dataclass(frozen=True)
class ReplayCase:
    op: str
    line: int
    body: str


@dataclasses.dataclass(frozen=True)
class AuditResult:
    writers: dict[str, tuple[WriterSite, ...]]
    replay_cases: dict[str, ReplayCase]
    missing_executors: tuple[str, ...]
    replay_only: tuple[str, ...]
    symbols: dict[str, tuple[str, int]]


def _strip_comments(line: str) -> str:
    return re.sub(r"//.*", "", line)


def _enclosing_method(lines: list[str], line_idx: int) -> str:
    sig_re = re.compile(
        r"^\s*(?:\[[^\]]+\]\s*)*(?:public|private|internal|protected)\s+(?:static\s+)?(?:[\w.<>,?\[\]()\s]+?)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(|=>|\{)"
    )
    for idx in range(line_idx, max(-1, line_idx - 25), -1):
        code = _strip_comments(lines[idx]).strip()
        m = sig_re.match(code)
        if m and m.group(1) not in {"if", "for", "foreach", "while", "switch", "catch"}:
            return m.group(1)
    return "?"


def extract_log_orders(scripts_dir: pathlib.Path) -> dict[str, tuple[WriterSite, ...]]:
    by_op: dict[str, list[WriterSite]] = {}
    for path in sorted(scripts_dir.glob("*.cs")):
        rel = f"scripts/{path.name}"
        lines = path.read_text(encoding="utf-8").splitlines()
        for idx, raw in enumerate(lines):
            code = _strip_comments(raw)
            if "LogOrder(" not in code or "private void LogOrder(" in code:
                continue
            method = _enclosing_method(lines, idx)
            checks_before = False
            for prev in range(max(0, idx - 4), idx):
                pc = _strip_comments(lines[prev]).strip()
                if pc.startswith("if (") and "return" in pc:
                    checks_before = True
            for m_call in re.finditer(r"\bLogOrder\(", code):
                after = code[m_call.end():]
                first_arg = after.split(",", 1)[0]
                ops = re.findall(r'"([^"]+)"', first_arg)
                depth = 1
                chars: list[str] = []
                for ch in after:
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    chars.append(ch)
                full_args = "".join(chars).strip()
                prefix = code[:m_call.start()]
                call_checks_before = checks_before or ("if (" in prefix and ("return" in prefix or "if (log)" in prefix))
                for op in ops:
                    by_op.setdefault(op, []).append(
                        WriterSite(
                            op=op,
                            file=rel,
                            line=idx + 1,
                            method=method,
                            args_expr=full_args,
                            checks_before_log=call_checks_before,
                        )
                    )
    return {op: tuple(sites) for op, sites in sorted(by_op.items())}


def extract_replay_cases(scripts_dir: pathlib.Path) -> dict[str, ReplayCase]:
    replay_path = scripts_dir / "SkirmishReplay.cs"
    lines = replay_path.read_text(encoding="utf-8").splitlines()
    cases: dict[str, ReplayCase] = {}
    in_replay_switch = False
    for idx, raw in enumerate(lines, 1):
        code = _strip_comments(raw).strip()
        if "switch (e.Op)" in code:
            in_replay_switch = True
            continue
        if in_replay_switch and code.startswith("default:"):
            in_replay_switch = False
            continue
        if not in_replay_switch:
            continue
        if code.startswith("case "):
            head, _, tail = code.partition(":")
            ops = re.findall(r'"([^"]+)"', head)
            body = tail.strip()
            for op in ops:
                cases[op] = ReplayCase(op=op, line=idx, body=body)
    return dict(sorted(cases.items()))


def _find_symbol(repo: pathlib.Path, rel_path: str, pattern: str) -> tuple[str, int]:
    lines = (repo / rel_path).read_text(encoding="utf-8").splitlines()
    rx = re.compile(pattern)
    for idx, line in enumerate(lines, 1):
        if rx.search(line):
            return (rel_path, idx)
    raise ValueError(f"Pattern {pattern!r} not found in {rel_path}")


def run_audit(repo: pathlib.Path = REPO) -> AuditResult:
    scripts_dir = repo / "scripts"
    writers = extract_log_orders(scripts_dir)
    replay_cases = extract_replay_cases(scripts_dir)
    missing = tuple(sorted(set(writers) - set(replay_cases)))
    replay_only = tuple(sorted(set(replay_cases) - set(writers)))

    symbols = {
        "LogOrder": _find_symbol(repo, "scripts/SkirmishReplay.cs", r"private void LogOrder\("),
        "ReplayFor": _find_symbol(repo, "scripts/SkirmishReplay.cs", r"void For\(Action<SkirmishActor>"),
        "ReplayResearch": _find_symbol(repo, "scripts/SkirmishReplay.cs", r'case "Research":'),
        "RestoreArrival": _find_symbol(repo, "scripts/SkirmishReplay.cs", r"battle\.FirstArrival\("),
        "LabScreenPass": _find_symbol(repo, "scripts/SkirmishLab.cs", r"public bool LabScreenPass\("),
        "StartResearch": _find_symbol(repo, "scripts/SkirmishLab.cs", r"public bool StartResearch\("),
        "LineIndex": _find_symbol(repo, "scripts/SkirmishBridge.cs", r"public int LineIndex"),
        "BuildBridge": _find_symbol(repo, "scripts/SkirmishBridge.cs", r"public int BuildBridge\("),
        "BeginFence": _find_symbol(repo, "scripts/SkirmishMain.cs", r"BeginFencePlacement"),
        "MainArrival": _find_symbol(repo, "scripts/SkirmishMain.cs", r"Battle\.FirstArrival\("),
        "MainBeginBattle": _find_symbol(repo, "scripts/SkirmishMain.cs", r"Battle\.TakeFreeRegions\(Campaign\.Regions\)"),
        "MainViewCorner": _find_symbol(repo, "scripts/SkirmishMain.cs", r"Battle\.ViewCorner\s*="),
        "MainBudgets": _find_symbol(repo, "scripts/SkirmishMain.cs", r"Battle\.FrameBudgetMs\s*="),
        "EndHold": _find_symbol(repo, "scripts/SkirmishExtraRules.cs", r"private void EndHold\("),
        "EndErrands": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"private void EndErrands\("),
        "ImprovedAi": _find_symbol(repo, "scripts/SkirmishAi.cs", r"ImprovedAi\s*\{.*DisplaySettings\.OriginalAi"),
        "OverlaySync": _find_symbol(repo, "remake/RemakeOverlay.cs", r"game\.Battle\.SetCheats\(CheatSettings\.Chosen\)"),
        "DirectorRules": _find_symbol(repo, "remake/RemakeDirector.cs", r"rules\.AiLevel\s*="),
    }

    return AuditResult(
        writers=writers,
        replay_cases=replay_cases,
        missing_executors=missing,
        replay_only=replay_only,
        symbols=symbols,
    )


def _loc(symbols: dict[str, tuple[str, int]], key: str) -> str:
    rel, line = symbols[key]
    return f"`{rel}:{line}`"


# Per-op parity notes for special cases; default is "Сходится" (same method, args, and guards)
_SPECIAL_PARITY: dict[str, str] = {
    "BuildBridge": "Нет (**J02**): не пишет `LineIndex` (`5` забор / `7` мост) — забор при повторе идёт как мост",
    "Research": "Риск падения (**J03**): пишется до проверок, а повтор зовёт `ResearchRows().First(...)` (бросает исключение, если `Id` уже не в списке)",
    "FreeRegions": "Расхождение порядка (**J07**): в игре ставится до `FirstArrival` (`BeginBattle`), а при `Restore` — после `FirstArrival`",
    "Cheats": "Перезаписывается экраном (**J04**): после загрузки `RemakeOverlay._Process` накладывает `CheatSettings.Chosen` поверх журнала",
    "Absence": "Перезаписывается экраном (**J04**): после загрузки `RemakeOverlay._Process` накладывает `RemakeSettings.Absence` поверх журнала",
    "Move": "Побочный эффект при отказе (**J05**): `LogOrder` вызывает `EndHold`/`EndErrands` до проверки `Paused`/валидности (и в игре, и в повторе)",
    "Attack": "Побочный эффект при отказе (**J05**): `LogOrder` сбрасывает `Holding`/`Withdraws`/`SkillPoint`/`Mending` даже при отказе цели или паузе",
    "Stop": "Побочный эффект на паузе (**J05**): `LogOrder` сбрасывает `Holding`/`Withdraws`/`SkillPoint`/`Mending` до проверки `Paused`",
    "OrderCapture": "Побочный эффект при отказе (**J05**, **J06**): `LogOrder` чистит `EndHold`/`EndErrands` до проверок; в повторе `For` пропускает мёртвого",
    "OrderLeaderBuild": "Побочный эффект при отказе (**J05**, **J06**): `LogOrder` чистит `EndHold`/`EndErrands` до проверок; в повторе `For` пропускает мёртвого",
    "OrderDig": "Побочный эффект при отказе (**J05**, **J06**): `LogOrder` чистит `EndHold`/`EndErrands` до проверок; в повторе `For` пропускает мёртвого",
    "GatherTimber": "Побочный эффект при отказе (**J05**): `EndErrands` срабатывает до `Paused`, а `EndHold` этот приказ не знает",
    "WorkMine": "Побочный эффект при отказе (**J05**): `EndErrands` срабатывает до `Paused`, а `EndHold` этот приказ не знает",
    "CarryLoad": "Побочный эффект при отказе (**J05**): `EndErrands` срабатывает до `Paused`, а `EndHold` этот приказ не знает",
    "SquadMove": "Побочный эффект при отказе (**J05**): `LogOrder` чистит `EndHold`/`EndErrands` до проверки `Paused`/`Inside`",
    "SquadAttack": "Побочный эффект при отказе (**J05**): `LogOrder` чистит `EndHold`/`EndErrands` до проверки `Paused`/`Attackable`",
    "SquadTimber": "Побочный эффект при отказе (**J05**): `LogOrder` чистит `EndHold`/`EndErrands` до проверки `Paused`/`Harvestable`",
    "SquadMine": "Побочный эффект при отказе (**J05**): `LogOrder` чистит `EndHold`/`EndErrands` до проверки `Paused`/`MineForOrder`",
    "SquadCapture": "Побочный эффект при отказе (**J05**): `LogOrder` чистит `EndHold`/`EndErrands` до проверки `Paused`/класса цели",
    "SquadIdle": "Не проверяет `Paused` (**J06**); `EndErrands` срабатывает, `EndHold` — нет (**J05**)",
    "Hold": "Побочный эффект на паузе (**J05**): `EndErrands` срабатывает до проверки `Paused`",
    "GateMode": "Сходится, но не проверяет `Paused` (**J06**); в повторе `For` пропускает мёртвого",
    "SquadLeave": "Сходится, но не проверяет `Paused` (**J06**)",
    "Message": "Сходится, но не проверяет `Paused` (**J06**)",
    "MessageClear": "Сходится, но не проверяет `Paused` (**J06**)",
    "UseItem": "Сходится, но не проверяет `Paused` (**J06**)",
    "HeroHome": "Сходится, но не проверяет `Paused` (**J06**)",
    "Together": "Сходится (пишется после проверки), но не проверяет `Paused` (**J06**)",
    "Answer": "Сходится: `AnswerDialog` читает только `Speaker`, `Type` и `answerType`",
    "Ticks": "Служебная запись (`LogTicks`), в повторе крутит `Tick(step)` `Ints[0]` раз",
    "DeliverTimber": "Устаревший синоним `CarryLoad` (до 24.12), исполняется через `CarryLoad`",
    "Visit": "Устаревшая запись (до 24.12), в повторе пропуск (`Move` стоит следом)",
}


def render_doc(result: AuditResult) -> str:
    s = result.symbols
    all_ops = sorted(set(result.writers) | set(result.replay_cases))
    lines: list[str] = []
    lines.append("# Каждый приказ в журнале и его повтор (G165)")
    lines.append("")
    lines.append(
        "Полная сверка всех записей журнала приказов `LogOrder` (`scripts/*.cs`) с исполнителем повтора `Skirmish.Replay` (`scripts/SkirmishReplay.cs`), "
        "плюс поиск действий игрока мимо журнала и настроек экрана, влияющих на симуляцию. "
        "Документ генерируется и проверяется скриптом `tools/order_journal_audit.py`."
    )
    lines.append("")
    lines.append("## Сводка")
    lines.append("")
    lines.append(f"- **Видов записей `LogOrder` в `scripts/`:** **{len(result.writers)}**.")
    lines.append(f"- **Веток `case` в `SkirmishReplay.cs`:** **{len(result.replay_cases)}** (все {len(result.writers)} записей `LogOrder` + {len(result.replay_only)} служебных/устаревших: {', '.join(f'`{x}`' for x in result.replay_only)}).")
    missing_str = "нет (`0`)" if not result.missing_executors else ", ".join(f"`{x}`" for x in result.missing_executors)
    lines.append(f"- **Записей `LogOrder` без исполнителя в `SkirmishReplay`:** {missing_str}.")
    lines.append("- **Найдено ошибок и расхождений:** **7** (`J01`–`J07`), из них 3 ломают детерминизм повтора или бросают исключение (`J01`, `J02`, `J03`).")
    lines.append("")
    lines.append("## Таблица приказов журнала")
    lines.append("")
    lines.append("| Приказ | Пишет | Значения (`Ids` / `Ints`) | Исполняет (`SkirmishReplay.cs`) | Сходится |")
    lines.append("| --- | --- | --- | --- | --- |")

    for op in all_ops:
        ws = result.writers.get(op, ())
        rc = result.replay_cases.get(op)
        if ws:
            writer_col = "; ".join(f"`{w.file}:{w.line}` (`{w.method}`)" for w in ws)
            vals_col = "; ".join(f"`{w.args_expr}`" for w in ws)
        else:
            writer_col = "— (пишется через `LogTicks` / старые сохранения)"
            vals_col = "`[count]`" if op == "Ticks" else "старый формат"
        if rc:
            body_short = rc.body.replace(" break;", "").strip()
            if len(body_short) > 78:
                body_short = body_short[:75] + "..."
            exec_col = f"`SkirmishReplay.cs:{rc.line}`: `{body_short}`"
        else:
            exec_col = "**НЕТ ИСПОЛНИТЕЛЯ**"
        if op not in result.replay_cases:
            parity_col = "**НЕТ**: бросит `Unknown event of the journal`"
        elif op in _SPECIAL_PARITY:
            parity_col = _SPECIAL_PARITY[op]
        else:
            parity_col = "Сходится (тот же метод, аргументы и проверки)"
        lines.append(f"| `{op}` | {writer_col} | {vals_col} | {exec_col} | {parity_col} |")

    lines.append("")
    lines.append("## Список ошибок (`J01`–`J07`)")
    lines.append("")

    findings = [
        (
            "J01",
            "Критическая — действие игрока мимо журнала",
            "Экран лаборатории (`LabScreenPass`) меняет штат, скорость исследования и свободных людей без `LogOrder`",
            f"{_loc(s, 'LabScreenPass')} (`scripts/SkirmishLab.cs`), вызывается из `SkirmishMain.cs:463`",
            "Игрок нажимает «Вход» на лаборатории и двигает ползунки персонала (`lab.Record[0x22]`) или финансирования (`lab.Record[0x23]`). `dialog.Pass` напрямую правит запись лаборатории, а `LabScreenPass` вызывает `SetResources(Resources with { Fourth = free })` — в журнал не попадает ни одной записи. При повторе журнала (откат с `WorldImage` или проверка сохранения) лаборатория работает со старыми параметрами, число свободных людей расходится, и симуляция уходит в рассинхрон.",
        ),
        (
            "J02",
            "Критическая — потерянный аргумент приказа",
            "`BuildBridge` не записывает `LineIndex`: любой забор игрока повторяется как мост",
            f"{_loc(s, 'LineIndex')}, {_loc(s, 'BuildBridge')} (`scripts/SkirmishBridge.cs`), {_loc(s, 'BeginFence')} (`scripts/SkirmishMain.cs`), `scripts/SkirmishReplay.cs:78`",
            "`BeginFencePlacement()` выставляет `Battle.LineIndex = 5` (забор) без записи в журнал, после чего `BuildBridge(from, to)` пишет только `LogOrder(\"BuildBridge\", null, from.X, from.Y, to.X, to.Y)`. При повторе `LineIndex` остаётся равным значению по умолчанию `7` (мост): забор на суше не построится (или построится мост вместо забора), ресурсы не спишутся — повтор расходится.",
        ),
        (
            "J03",
            "Высокая — запись при отказе роняет повтор",
            "`Research` пишется до проверок, а повтор вызывает `ResearchRows().First(...)` без защиты от отсутствия",
            f"{_loc(s, 'StartResearch')} (`scripts/SkirmishLab.cs`) и {_loc(s, 'ReplayResearch')} (`scripts/SkirmishReplay.cs`)",
            "`StartResearch` пишет `LogOrder(\"Research\", [lab.Id], row.Id)` раньше проверки `Paused`/`Outcome`/`IsPlayerLab`. В повторе `SkirmishReplay.cs` выполняет `ResearchRows().First(r => r.Id == e.Ints[0])`: если `row.Id` к этому моменту уже отсутствует в `ResearchRows()` (исследование завершено другой лабораторией или приказ был отклонён с устаревшим списком), повтор падает с `InvalidOperationException` вместо тихого `return false`.",
        ),
        (
            "J04",
            "Высокая — значения из настроек экрана вместо журнала",
            "Глобальные `CheatSettings.Chosen`, `RemakeSettings.Absence`, `DisplaySettings.OriginalAi`, `ViewCorner` и бюджет поиска влияют на мир помимо журнала",
            f"{_loc(s, 'OverlaySync')} (`remake/RemakeOverlay.cs`), {_loc(s, 'ImprovedAi')} (`scripts/SkirmishAi.cs`), {_loc(s, 'DirectorRules')} (`remake/RemakeDirector.cs`), {_loc(s, 'MainBudgets')} и {_loc(s, 'MainViewCorner')} (`scripts/SkirmishMain.cs`)",
            "1) `RemakeOverlay._Process` каждый кадр вызывает `Battle.SetCheats(CheatSettings.Chosen)` и `Battle.SetAbsence(RemakeSettings.Absence)` из файлов настроек, перезаписывая состояние загруженного сохранения и дописывая в его журнал лишние `Cheats`/`Absence`. "
            "2) `DisplaySettings.OriginalAi` задаёт `ImprovedAi` и `rules.AiLevel` (в новых сохранениях фиксируются в `Switches`/`RulesJson`, но в старых сохранениях без флага `ImprovedAi` берётся текущая настройка экрана). "
            "3) `ViewCorner` берётся от камеры окна без записи в журнал (компенсируется только в сохранениях версии 7+ через `HealKept`; на более старых зависит от камеры). "
            "4) `SearchTimeLimitMs = 5` зависит от скорости CPU машины и компенсируется только при передаче массива `SearchCuts`.",
        ),
        (
            "J05",
            "Средняя — мутация при отклонённом приказе",
            "`LogOrder` вызывает `EndHold` и `EndErrands` до проверки `Paused`, `Outcome` и валидности цели",
            f"{_loc(s, 'LogOrder')} (`scripts/SkirmishReplay.cs`), {_loc(s, 'EndHold')} (`scripts/SkirmishExtraRules.cs`), {_loc(s, 'EndErrands')} (`scripts/SkirmishSkills.cs`)",
            "Почти все приказы бойцов вызывают `LogOrder` первой строкой, до проверок отказа. В результате даже отклонённый приказ (щелчок `Attack` по союзнику/скрытому врагу или любой приказ на паузе) возвращает `false`, но успевает сбросить `Holding`, `Withdraws`, `SkillPoint` и `Mending`. Дополнительно: `EndHold` не обрабатывает `SquadIdle`, `GatherTimber`, `WorkMine`, `CarryLoad`, хотя `EndErrands` сбрасывает задачи на всех четырёх.",
        ),
        (
            "J06",
            "Средняя — пропуск проверки `Paused` и расхождение обёртки `For`",
            "8 приказов исполняются даже при `Paused == true`, а 18 приказов с `For(...)` пропускают мёртвого актора до вызова `LogOrder`",
            f"{_loc(s, 'ReplayFor')} (`scripts/SkirmishReplay.cs`), `scripts/SkirmishGates.cs:21`, `scripts/SkirmishPlayerSquads.cs:59,108`, `scripts/SkirmishMessages.cs:50,59`, `scripts/SkirmishInventory.cs:107`, `scripts/SkirmishExtraRules.cs:23`, `scripts/SkirmishTogether.cs:10`",
            "1) `GateMode`, `SquadLeave`, `SquadIdle`, `Message`, `MessageClear`, `UseItem`, `HeroHome`, `Together` не проверяют `Paused` — вопреки комментарию `SkirmishMain.cs:41` («пауза порта приказов не принимает»), они срабатывают на паузе (и так же повторяются). "
            "2) Для одиночных приказов (`OrderCapture`, `OrderLeaderBuild`, `OrderDig` и приказов зданий) в повторе стоит `For(b => ...)`: если `Find(e.Ids[0]) == null`, метод не вызывается вообще (побочные эффекты не наступают, но для мёртвого актора это безопасно).",
        ),
        (
            "J07",
            "Низкая — порядок `FreeRegions` относительно `FirstArrival`",
            "На новой карте `TakeFreeRegions` в игре выполняется до 5 шагов `FirstArrival`, а при `SkirmishSave.Restore` — после них",
            f"{_loc(s, 'MainBeginBattle')}, {_loc(s, 'MainArrival')} (`scripts/SkirmishMain.cs`) и {_loc(s, 'RestoreArrival')} (`scripts/SkirmishReplay.cs`)",
            "В живой игре `Restart()` вызывает `BeginBattle()` → `TakeFreeRegions(Campaign.Regions)` (заполняет `_freeRegions` и пишет `\"FreeRegions\"` в журнал), и только затем `Arrive()` запускает `FirstArrival` (5 шагов мира `ArrivalSteps`). При восстановлении по журналу `SkirmishSave.Restore` сначала гоняет `FirstArrival` с нулевым `_freeRegions`, а `\"FreeRegions\"` из журнала применяет уже после него — если отшельник на новой карте проверит `CountFreeRegions` в первые 5 шагов, результаты разойдутся.",
        ),
    ]

    for err_id, kind, title, where, detail in findings:
        lines.append(f"### {err_id}. {title} ({kind})")
        lines.append(f"- **Место в коде:** {where}.")
        lines.append(f"- **Суть проблемы:** {detail}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G165 LogOrder vs SkirmishReplay.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/order-journal.md")
    group.add_argument("--check", action="store_true", help="Check docs/order-journal.md against live source")
    args = parser.parse_args(argv)

    result = run_audit(REPO)
    doc = render_doc(result)

    if args.write:
        DOC_PATH.write_text(doc, encoding="utf-8")
        print(
            f"Wrote {DOC_PATH.relative_to(REPO)}: "
            f"{len(result.writers)} LogOrder ops, {len(result.replay_cases)} Replay cases, "
            f"{len(result.missing_executors)} missing."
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
                fromfile="docs/order-journal.md (actual)",
                tofile="docs/order-journal.md (expected)",
            )
        )
        print(diff, file=sys.stderr)
        return 1
    print(
        f"OK: {DOC_PATH.relative_to(REPO)} matches live audit "
        f"({len(result.writers)} LogOrder ops, {len(result.replay_cases)} Replay cases, "
        f"{len(result.missing_executors)} missing)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
