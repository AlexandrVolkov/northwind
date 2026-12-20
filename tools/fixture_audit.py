#!/usr/bin/env python3
"""Inventory all tests/fixtures/*.json, their generator tools, test readers, and live rebuild reproducibility (G13)."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIR = ROOT / "tests" / "fixtures"
TOOLS_DIR = ROOT / "tools"
TESTS_DIR = ROOT / "tests"
DOCS_DIR = ROOT / "docs"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
DEFAULT_DOC = DOCS_DIR / "fixture-audit.md"
DEFAULT_RESULTS = ROOT / "build" / "fixture-rebuild-results.json"

# Explicit generator + extra-flag mapping for fixtures whose tool filename or flags differ from default.
EXPLICIT_GENERATORS: dict[str, tuple[str, tuple[str, ...]]] = {
    "ai-scenario-oracle.json": ("make_ai_oracle.py", ()),
    "all-maps.json": ("check_all_maps.py", ()),
    "attack-reactions.json": ("attack_diplomacy.py", ("--third",)),
    "block16-pairs.json": ("verify_block16_caller.py", ("--exhaustive",)),
    "block16-pixel-dispatch.json": ("verify_block16.py", ()),
    "block16-row-step-direct.json": ("verify_block16_row_step.py", ("--variant", "direct")),
    "building-frames-01.json": ("verify_building_frames.py", ("--army", "ARMY__01")),
    "campaign-summary.json": ("verify_campaign_windows.py", ("--summary",)),
    "fog-minimap-native.json": ("verify_fog_minimap.py", ()),
    "fs-initialization-audit.json": ("fs_initialization_audit.py", ("--write-fixture",)),
    "fs-loader-audit.json": ("fs_loader_audit.py", ("--write-fixture",)),
    "pause-clock.json": ("make_pause.py", ()),
    "pointer-commands.json": ("make_pointer_oracle.py", ()),
    "route-cycle-frames.json": ("make_route_cycle_oracle.py", ()),
    "route-oracle.json": ("make_occupied_routes.py", ()),
    "smacker-runs.json": ("verify_smacker_blocks.py", ("--original-runs",)),
    "sprite-renderer.json": ("make_sprite_oracle.py", ()),
    "walk-oracle-real.json": ("make_walk_oracle.py", ()),
    "worker-cycle-frames.json": ("make_worker_cycle_oracle.py", ()),
    "world-step.json": ("make_world_step_oracle.py", ()),
    "world-step-castle.json": ("make_world_step_oracle.py", ("--castle",)),
    "world-step-forest.json": ("make_world_step_oracle.py", ("--forest",)),
    "world-step-militia.json": ("make_world_step_oracle.py", ("--militia",)),
    "world-step-settlement.json": ("make_world_step_oracle.py", ("--settlement",)),
    "world-step-workers.json": ("make_world_step_oracle.py", ("--workers",)),
    "context-order.json": ("make_pointer_oracle.py", ()),
    "item-hover.json": ("make_pointer_oracle.py", ()),
    "minimap-frame.json": ("make_pointer_oracle.py", ()),
    "movement-order.json": ("make_pointer_oracle.py", ()),
    "right-click.json": ("make_pointer_oracle.py", ()),
    "viewport-panels.json": ("make_pointer_oracle.py", ()),
    "placement-native.json": ("make_placement_pixels.py", ("--native",)),
    "leader-corpse.json": ("make_mission_rules.py", ()),
    "leader-release.json": ("make_mission_rules.py", ()),
    "region-outcome-expanded.json": ("make_mission_rules.py", ()),
    "campaign-initial-memory.json": ("campaign_initial_memory_audit.py", ("--write-fixture",)),
    "world-step-route-replan.json": ("make_world_step_extended_oracle.py", ("--scenario", "route-replan")),
    "world-step-squad-combat.json": ("make_world_step_extended_oracle.py", ("--scenario", "squad-combat")),
    "world-step-mine-workers.json": ("make_world_step_extended_oracle.py", ("--scenario", "mine-workers")),
    "mission-indirect-paths.json": ("mission_indirect_paths_audit.py", ("--write-fixture",)),
    "pointer-commands-extended.json": ("pointer_commands_extended_oracle.py", ("--write-fixture",)),
    "c81-partial-audit.json": ("c81_partial_audit.py", ("--write-fixture",)),
    "le3-tables-audit.json": ("le3_tables_audit.py", ("--write-fixture",)),
    "strings-completeness-audit.json": ("strings_completeness_audit.py", ("--write-fixture",)),
    "ai-divergence-audit.json": ("ai_divergence_audit.py", ("--write-fixture",)),
    "work-358-search.json": ("work_358_search_audit.py", ("--write-fixture",)),
    "save-field-audit.json": ("save_field_audit.py", ("--write-fixture",)),
}
HERMIT_STEMS = {"efil", "garik", "irvil", "kevin", "kochet", "mage0", "magus", "miron", "onis"}


@dataclass(frozen=True)
class FixtureEntry:
    name: str
    generator: str | None
    command: str | None
    runnable_argv: tuple[str, ...] | None  # argv template with {GAME} and {OUT} placeholders
    cs_readers: tuple[str, ...]
    py_readers: tuple[str, ...]


def extract_testrunner_modes(test_runner_path: Path) -> dict[str, set[str]]:
    """Map C# test class name -> set of TestRunner CLI mode names."""
    class_to_modes: dict[str, set[str]] = defaultdict(set)
    if not test_runner_path.is_file():
        return class_to_modes
    cur_modes: list[str] = []
    for line in test_runner_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        found_cases = re.findall(r'case\s+"([^"]+)":', line)
        if found_cases:
            cur_modes = found_cases
        for cls in re.findall(r"\b([A-Z][A-Za-z0-9_]*Checks?)\b", line):
            for mode in cur_modes:
                class_to_modes[cls].add(mode)
        if "break;" in line or "return;" in line:
            cur_modes = []
    return class_to_modes


def detect_tool_cli(tool_path: Path) -> tuple[bool, str | None, bool]:
    """Return (has_game_arg, out_flag_or_None, has_other_required_args) for a Python tool."""
    txt = tool_path.read_text(encoding="utf-8", errors="ignore")
    has_game = "--game" in txt
    out_flag = next((f for f in ("--fixture", "--output", "--out") if f in txt), None)
    # Check if there are additional required arguments besides --game and out_flag
    other_required = False
    for m in re.finditer(r"add_argument\(([^)]+)\)", txt):
        arg_str = m.group(1)
        if "required=True" in arg_str:
            if not any(f in arg_str for f in ("'--game'", '"--game"', "'--fixture'", '"--fixture"', "'--output'", '"--output"', "'--out'", '"--out"')):
                other_required = True
    return has_game, out_flag, other_required


def discover_obj_script_presets(tools_dir: Path) -> dict[str, str]:
    p = tools_dir / "verify_object_scripts.py"
    if not p.is_file():
        return {}
    txt = p.read_text(encoding="utf-8", errors="ignore")
    out: dict[str, str] = {}
    for key in re.findall(r"'([A-Za-z0-9_-]+)'\s*:", txt):
        out[key.lower()] = key
    return out


def discover_catalog(
    fixtures_dir: Path = FIXTURES_DIR,
    tools_dir: Path = TOOLS_DIR,
    tests_dir: Path = TESTS_DIR,
    docs_dir: Path = DOCS_DIR,
    annotations_path: Path = ANNOTATIONS_PATH,
    scripts_dir: Path = ROOT / "scripts",
) -> list[FixtureEntry]:
    fixtures = sorted(p.name for p in fixtures_dir.glob("*.json")) if fixtures_dir.is_dir() else []
    tools_map = {p.name: p for p in tools_dir.glob("*.py")} if tools_dir.is_dir() else {}

    # 1. Annotation pairing: fixture -> tool
    ann_tools: dict[str, set[str]] = defaultdict(set)
    if annotations_path.is_file():
        anns = json.loads(annotations_path.read_text(encoding="utf-8")).get("regions", [])
        for r in anns:
            evs = r.get("evidence") or []
            fxs = [Path(e).name for e in evs if e.startswith("tests/fixtures/") and e.endswith(".json")]
            tls = [Path(e).name for e in evs if e.startswith("tools/") and e.endswith(".py")]
            for fx in fxs:
                for tl in tls:
                    if tl in tools_map:
                        ann_tools[fx].add(tl)

    # 2. OriginalBlock*.cs line-1 generator comments
    block_tools: dict[str, str] = {}
    if scripts_dir.is_dir():
        for cs in scripts_dir.glob("OriginalBlock*.cs"):
            lines = cs.read_text(encoding="utf-8", errors="ignore").splitlines()
            if not lines:
                continue
            m_fx = re.search(r"tests/fixtures/([A-Za-z0-9._-]+\.json)", lines[0])
            m_tl = re.search(r"tools/([A-Za-z0-9._-]+\.py)", lines[0])
            if m_fx and m_tl and m_tl.group(1) in tools_map:
                block_tools[m_fx.group(1)] = m_tl.group(1)

    # 3. Readers in tests/**/*.cs and tests/**/*.py
    class_to_modes = extract_testrunner_modes(tests_dir / "TestRunner.cs")
    cs_readers: dict[str, set[str]] = defaultdict(set)
    py_readers: dict[str, set[str]] = defaultdict(set)
    fixtures_set = set(fixtures)

    if tests_dir.is_dir():
        for p in sorted(tests_dir.rglob("*.cs")):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            modes = sorted(class_to_modes.get(p.stem, set()))
            label = f"{p.name} ({', '.join(modes)})" if modes else p.name
            for fx in fixtures:
                if fx in txt:
                    cs_readers[fx].add(label)
            # Dynamic replay patterns used by C# tests
            for m in re.findall(r'"(obj-[A-Za-z0-9_-]+)"', txt):
                if f"{m}.json" in fixtures_set:
                    cs_readers[f"{m}.json"].add(label)
            for m in re.findall(r'HermitReplay\("([a-z0-9_-]+)"', txt):
                if f"{m}.json" in fixtures_set:
                    cs_readers[f"{m}.json"].add(label)
            for m in re.findall(r'"(mage0|onis|irvil|miron|magus|kevin|garik|efil|kochet)"', txt):
                if f"{m}.json" in fixtures_set and ("Hermit" in p.name or "ObjectScript" in p.name):
                    cs_readers[f"{m}.json"].add(label)
            if "WorldStep" in p.name:
                for fx in fixtures:
                    if fx.startswith("world-step"):
                        cs_readers[fx].add(label)
            if "BlockPortChecks" in p.name:
                for m in re.findall(r'"([a-z0-9][a-z0-9_-]*)"', txt):
                    cand = f"block-{m}.json" if not m.startswith("block-") else f"{m}.json"
                    if cand in fixtures_set:
                        cs_readers[cand].add(label)
            if "Placement" in p.name:
                for fx in fixtures:
                    if fx.startswith("placement-"):
                        cs_readers[fx].add(label)

        for p in sorted(tests_dir.rglob("*.py")):
            if p.name == "test_fixture_audit.py":
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for fx in fixtures:
                if fx in txt:
                    py_readers[fx].add(p.name)

    obj_presets = discover_obj_script_presets(tools_dir)
    entries: list[FixtureEntry] = []

    for fx in fixtures:
        stem = fx[:-5]
        stem_us = stem.replace("-", "_")
        gen: str | None = None
        extra_flags: tuple[str, ...] = ()

        if fx in EXPLICIT_GENERATORS and EXPLICIT_GENERATORS[fx][0] in tools_map:
            gen, extra_flags = EXPLICIT_GENERATORS[fx]
        elif stem in HERMIT_STEMS and "verify_hermit.py" in tools_map:
            gen = "verify_hermit.py"
            extra_flags = ("--script", stem)
        else:
            for cand in (
                f"verify_{stem_us}.py",
                f"make_{stem_us}.py",
                f"{stem_us}.py",
                f"make_{stem_us}_oracle.py",
                f"{stem_us}_source.py",
            ):
                if cand in tools_map:
                    gen = cand
                    break
            if gen is None and fx in block_tools:
                gen = block_tools[fx]
            elif gen is None and fx.startswith("obj-") and "verify_object_scripts.py" in tools_map:
                gen = "verify_object_scripts.py"
                preset = obj_presets.get(fx[4:-5].lower())
                if preset:
                    extra_flags = ("--script", preset)
            elif gen is None and fx.startswith("block-") and "xlate_x86.py" in tools_map:
                gen = "xlate_x86.py"
            elif gen is None and ann_tools[fx]:
                gen = sorted(ann_tools[fx])[0]

        cmd_str: str | None = None
        runnable: tuple[str, ...] | None = None
        if gen is not None:
            tool_path = tools_map[gen]
            has_game, out_flag, other_req = detect_tool_cli(tool_path)
            if gen in ("xlate_x86.py", "xlate_chunks.py"):
                cmd_str = f"python3 tools/{gen} --game \"$NORTHWIND_GAME\" ... (параметры диапазона/семени блока)"
            elif gen == "make_pointer_oracle.py" and fx != "pointer-commands.json":
                cmd_str = f"python3 tools/{gen} --game \"$NORTHWIND_GAME\" --fixture <out> (групповой оракул)"
            elif gen == "make_mission_rules.py" and fx != "mission-rules.json":
                cmd_str = f"python3 tools/{gen} --game \"$NORTHWIND_GAME\" --fixture <out> (групповой оракул)"
            elif gen == "verify_object_scripts.py":
                if extra_flags:
                    runnable = ("python3", str(tool_path), "--game", "{GAME}", "--fixture", "{OUT}", *extra_flags)
                    cmd_str = f"python3 tools/{gen} --game \"$NORTHWIND_GAME\" --fixture <out> {' '.join(extra_flags)}"
                else:
                    cmd_str = f"python3 tools/{gen} --game \"$NORTHWIND_GAME\" --fixture <out> --script <preset>"
            elif has_game and out_flag and not other_req:
                runnable = ("python3", str(tool_path), "--game", "{GAME}", out_flag, "{OUT}", *extra_flags)
                ef = (" " + " ".join(extra_flags)) if extra_flags else ""
                cmd_str = f"python3 tools/{gen} --game \"$NORTHWIND_GAME\" {out_flag} <out>{ef}"
            elif has_game:
                cmd_str = f"python3 tools/{gen} --game \"$NORTHWIND_GAME\" (доп. аргументы / stdout)"
            else:
                cmd_str = f"python3 tools/{gen} (нестандартный CLI)"

        entries.append(
            FixtureEntry(
                name=fx,
                generator=gen,
                command=cmd_str,
                runnable_argv=runnable,
                cs_readers=tuple(sorted(cs_readers[fx])),
                py_readers=tuple(sorted(py_readers[fx])),
            )
        )
    return entries


def compare_fixture_files(expected_path: Path, actual_path: Path) -> tuple[str, str]:
    """Compare rebuilt fixture against tracked fixture: (exact_bytes | json_equal | diff, detail)."""
    exp_bytes = expected_path.read_bytes()
    act_bytes = actual_path.read_bytes()
    if exp_bytes == act_bytes:
        return "exact_bytes", ""
    try:
        exp_obj = json.loads(exp_bytes.decode("utf-8"))
        act_obj = json.loads(act_bytes.decode("utf-8"))
        if exp_obj == act_obj:
            return "json_equal", ""
        if isinstance(exp_obj, dict) and isinstance(act_obj, dict):
            added = sorted(set(act_obj) - set(exp_obj))
            removed = sorted(set(exp_obj) - set(act_obj))
            diff_keys = sorted(k for k in set(exp_obj) & set(act_obj) if exp_obj[k] != act_obj[k])
            parts: list[str] = []
            if added:
                parts.append(f"+keys:{','.join(added[:4])}")
            if removed:
                parts.append(f"-keys:{','.join(removed[:4])}")
            if isinstance(exp_obj.get("cases"), list) and isinstance(act_obj.get("cases"), list) and exp_obj["cases"] and act_obj["cases"]:
                ec0, ac0 = exp_obj["cases"][0], act_obj["cases"][0]
                if isinstance(ec0, dict) and isinstance(ac0, dict):
                    c_add = sorted(set(ac0) - set(ec0))
                    c_rem = sorted(set(ec0) - set(ac0))
                    if c_add:
                        parts.append(f"cases[0]+{','.join(c_add[:4])}")
                    if c_rem:
                        parts.append(f"cases[0]-{','.join(c_rem[:4])}")
            if not parts and diff_keys:
                parts.append(f"diff:{','.join(diff_keys[:4])}")
            return "diff", "; ".join(parts)
    except Exception:
        pass
    return "diff", ""


def rebuild_one(entry: FixtureEntry, game_dir: Path, fixtures_dir: Path, timeout_s: int = 45) -> dict[str, Any]:
    if entry.runnable_argv is None:
        return {"name": entry.name, "status": "not_auto_runnable", "detail": entry.command or "no generator"}
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / entry.name
        argv = [
            str(game_dir) if a == "{GAME}" else (str(out_path) if a == "{OUT}" else a)
            for a in entry.runnable_argv
        ]
        try:
            proc = subprocess.run(
                argv,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=timeout_s,
                env={**os.environ, "NORTHWIND_GAME": str(game_dir)},
            )
        except subprocess.TimeoutExpired:
            return {"name": entry.name, "status": "timeout", "detail": f">{timeout_s}s"}
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip().splitlines()
            tail = err[-1][:120] if err else f"exit {proc.returncode}"
            return {"name": entry.name, "status": "error", "detail": tail}
        if not out_path.is_file():
            return {"name": entry.name, "status": "no_output", "detail": "command succeeded but did not write --fixture/--output"}
        cmp_status, detail = compare_fixture_files(fixtures_dir / entry.name, out_path)
        return {"name": entry.name, "status": cmp_status, "detail": detail}


def run_rebuilds(
    entries: list[FixtureEntry],
    game_dir: Path,
    fixtures_dir: Path = FIXTURES_DIR,
    workers: int = 4,
    timeout_s: int = 45,
) -> dict[str, dict[str, Any]]:
    runnable = [e for e in entries if e.runnable_argv is not None]
    results: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        fut_map = {ex.submit(rebuild_one, e, game_dir, fixtures_dir, timeout_s): e.name for e in runnable}
        for fut in concurrent.futures.as_completed(fut_map):
            res = fut.result()
            results[res["name"]] = res
    return results


def render_markdown(
    entries: list[FixtureEntry],
    rebuild_results: dict[str, dict[str, Any]] | None = None,
) -> str:
    res = rebuild_results or {}
    no_gen = [e for e in entries if e.generator is None]
    no_reader = [e for e in entries if not e.cs_readers and not e.py_readers]
    runnable = [e for e in entries if e.runnable_argv is not None]

    counts = {
        "exact_bytes": sum(1 for r in res.values() if r["status"] == "exact_bytes"),
        "json_equal": sum(1 for r in res.values() if r["status"] == "json_equal"),
        "diff": sum(1 for r in res.values() if r["status"] == "diff"),
        "error": sum(1 for r in res.values() if r["status"] == "error"),
        "timeout": sum(1 for r in res.values() if r["status"] == "timeout"),
        "no_output": sum(1 for r in res.values() if r["status"] == "no_output"),
    }

    lines: list[str] = [
        "# G13. Аудит воспроизводимости фикстур сверки (`tests/fixtures/*.json`)",
        "",
        "Отчёт сгенерирован инструментом [fixture_audit.py](../tools/fixture_audit.py). "
        "Отслеживаемые фикстуры в `tests/fixtures/` не перезаписывались: все пересборки выполнялись во временные каталоги с `NORTHWIND_GAME`.",
        "",
        "## 1. Сводка",
        "",
        f"- Всего фикстур в `tests/fixtures/*.json`: **{len(entries)}**.",
        f"- Фикстур с найденным генератором в `tools/`: **{len(entries) - len(no_gen)}**; без генератора: **{len(no_gen)}**.",
        f"- Фикстур с найденным читателем в `tests/` (C# `TestRunner` или Python): **{len(entries) - len(no_reader)}**; без читателя: **{len(no_reader)}**.",
        f"- Автоматически пересобираемых одной стандартной командой (`--game` + `--fixture`/`--output`): **{len(runnable)}**.",
    ]

    if res:
        lines.extend([
            f"- **Итоги живой пересборки во временный каталог (`{len(res)}` фикстур):**",
            f"  - `exact_bytes` (совпадение байт в байт): **{counts['exact_bytes']}**",
            f"  - `json_equal` (совпадение по содержимому JSON, отличие форматирования): **{counts['json_equal']}**",
            f"  - `diff` (расхождение содержимого): **{counts['diff']}**",
            f"  - `error` / `no_output` (ошибка запуска / требуется внешний артефакт): **{counts['error'] + counts['no_output']}**",
            f"  - `timeout`: **{counts['timeout']}**",
        ])

    lines.extend([
        "",
        "## 2. Фикстуры без генератора и без читателя",
        "",
        f"### 2.1. Фикстуры без найденного генератора ({len(no_gen)})",
        "",
    ])
    if no_gen:
        for e in no_gen:
            lines.append(f"- `tests/fixtures/{e.name}`")
    else:
        lines.append(f"Таких фикстур нет: для всех {len(entries)} фикстур найден инструмент в `tools/`.")

    lines.extend([
        "",
        f"### 2.2. Фикстуры без читателя в `tests/` ({len(no_reader)})",
        "",
    ])
    if no_reader:
        lines.append("| Фикстура | Генератор | Пояснение |")
        lines.append("|---|---|---|")
        for e in no_reader:
            gen = f"`tools/{e.generator}`" if e.generator else "—"
            lines.append(f"| `tests/fixtures/{e.name}` | {gen} | Не упоминается ни в одном `tests/**/*.cs` или `tests/**/*.py` |")
    else:
        lines.append("Таких фикстур нет.")

    if res and (counts["diff"] + counts["error"] + counts["timeout"] + counts["no_output"]) > 0:
        lines.extend([
            "",
            "## 3. Проблемные пересборки (`diff` / `error` / `timeout` / `no_output`)",
            "",
            "| Фикстура | Генератор | Статус | Детали |",
            "|---|---|---|---|",
        ])
        for e in entries:
            r = res.get(e.name)
            if r and r["status"] not in ("exact_bytes", "json_equal", "not_auto_runnable"):
                det = r["detail"].replace("|", "\\|")
                lines.append(f"| `{e.name}` | `{e.generator}` | **{r['status']}** | {det} |")

    lines.extend([
        "",
        "## 4. Полный реестр всех фикстур (`tests/fixtures/*.json`)",
        "",
        "| Фикстура | Генератор | Команда пересборки | Читатели (`TestRunner` / Python) | Сверка пересборки |",
        "|---|---|---|---|---|",
    ])

    for e in entries:
        gen_s = f"`tools/{e.generator}`" if e.generator else "—"
        cmd_s = f"`{e.command}`" if e.command else "—"
        readers = list(e.cs_readers) + list(e.py_readers)
        rdr_s = "; ".join(readers) if readers else "**нет читателя**"
        r = res.get(e.name)
        st = r["status"] if r else ("авто-команда есть" if e.runnable_argv else "нужны параметры блока/группы")
        lines.append(f"| `{e.name}` | {gen_s} | {cmd_s} | {rdr_s} | `{st}` |")

    lines.extend([
        "",
        "## 5. Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/fixture_audit.py --game \"$NORTHWIND_GAME\" --rebuild --workers 4 --timeout 120 --write",
        "NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_fixture_audit.py -v",
        "```",
        "",
    ])

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, help="Original game directory for --rebuild")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild all auto-runnable fixtures into temp dir and compare")
    parser.add_argument("--retest-failed", action="store_true", help="Rebuild only fixtures missing or non-matching in --results-json")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--results-json", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true", help="Verify --output matches byte-for-byte")
    args = parser.parse_args()

    entries = discover_catalog()
    rebuild_results: dict[str, dict[str, Any]] | None = None
    if args.results_json.is_file():
        rebuild_results = json.loads(args.results_json.read_text(encoding="utf-8"))

    if args.rebuild or args.retest_failed:
        if not args.game:
            raise SystemExit("--rebuild/--retest-failed requires --game")
        if args.retest_failed and rebuild_results is not None:
            to_run = [
                e for e in entries
                if e.runnable_argv is not None
                and rebuild_results.get(e.name, {}).get("status") not in ("exact_bytes", "json_equal")
            ]
            updated = run_rebuilds(to_run, args.game, FIXTURES_DIR, workers=args.workers, timeout_s=args.timeout)
            rebuild_results.update(updated)
        else:
            rebuild_results = run_rebuilds(entries, args.game, FIXTURES_DIR, workers=args.workers, timeout_s=args.timeout)
        args.results_json.parent.mkdir(parents=True, exist_ok=True)
        args.results_json.write_text(json.dumps(rebuild_results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md = render_markdown(entries, rebuild_results)
    if args.check:
        actual = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if actual != md:
            print(f"OUT OF DATE: {args.output} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {args.output} is up to date ({len(entries)} fixtures)")
        return 0
    if args.write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
        print(f"Wrote {args.output} ({len(entries)} fixtures audited)")
    else:
        print(f"Cataloged {len(entries)} fixtures ({sum(1 for e in entries if e.runnable_argv)} auto-runnable)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
