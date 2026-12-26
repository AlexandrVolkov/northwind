#!/usr/bin/env python3
"""G143: Rebuild the open debt register from scripts/ ADAPTER/DEBT annotations and docs/continuation.md.

For each entry, verifies whether the C# symbol still exists in scripts/*.cs
(missing symbol => status "закрыта"), collects live callers from scripts/*.cs,
looks up the last PR / commit touching the symbol via `git log -S`, and joins
manually curated, dated player-visibility notes from data/debt_player_notes.json.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = ROOT / "docs" / "debt-register.md"
NOTES_PATH = ROOT / "data" / "debt_player_notes.json"

COMMENT_STR_RE = re.compile(
    r'@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*[\s\S]*?\*/'
)
ADAPTER_PAT = re.compile(r"\b(ADAPTER|ADAPTERS|DEBT)\b")
TYPE_DECL = re.compile(
    r"^\s*(?:public|private|internal|protected|static|sealed|partial|abstract|readonly|ref|\s)*"
    r"\b(?:class|struct|interface|enum|record)\s+([A-Za-z_]\w*)"
)
MEMBER_DECL = re.compile(
    r"^\s*(?:public|private|internal|protected)\s+"
    r"(?:(?:static|readonly|const|sealed|partial|override|virtual|new|unsafe|extern|async)\s+)*"
    r"(?:[\w<>\[\],?.]+\s+)+([A-Za-z_]\w*)\s*(?:<[^>]+>\s*)?(?:\(|=>|=|\{|;)"
)
PR_NUM_RE = re.compile(r"\(#(\d+)\)")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

FILE_HEADER_SYMBOL_OVERRIDES = {
    ("SkirmishEffects.cs", "IEffectCursor"): "SkirmishEffects",
    ("SkirmishRevisit.cs", "Skirmish"): "Skirmish.Return",
    ("SkirmishRufin.cs", "Skirmish"): "SkirmishRufinWorld",
}

# For short/generic member names shared across unrelated classes, restrict external caller files
# to files that actually reference the declaring type, its interface, or its holder property.
OWNER_CONTEXT_HINTS: dict[str, tuple[str, ...]] = {
    "CampaignState.Advance": ("CampaignState", "Campaign.Advance", "Campaign?.Advance"),
    "CatchUpWorld.System": ("CatchUpWorld", "ICatchUpWorld", "OriginalCampaignCatchup"),
    "DiplomacyState.Dead": ("DiplomacyState", "Diplomacy.Dead", "state.Dead", "s.Dead"),
    "SkirmishItemWorld.Create": ("SkirmishItemWorld", "IItemWorld", "OriginalContainer", "OriginalItemScripts"),
    "Skirmish.Return": ("Battle.Return", "SkirmishRevisit", "Skirmish"),
    "SkirmishMain.Pick": ("SkirmishMain", "Game.Pick"),
    "CampaignMapWindow.Sprite": ("CampaignMapWindow",),
}


def strip_cs_comments_and_strings(text: str) -> str:
    """Replace C# comments and string/char literals with spaces, preserving line count."""
    return COMMENT_STR_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def load_notes(root: Path = ROOT) -> dict[str, Any]:
    path = root / "data" / "debt_player_notes.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing curated notes file: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    updated = str(data.get("updated", ""))
    if not ISO_DATE_RE.match(updated):
        raise ValueError(f"Invalid or missing ISO date 'updated' in {path}: {updated!r}")
    notes = data.get("notes")
    if not isinstance(notes, dict) or not notes:
        raise ValueError(f"Missing or empty 'notes' map in {path}")
    for sym, entry in notes.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("visible"), bool):
            raise ValueError(f"Note for {sym!r} must have boolean 'visible'")
        note_text = str(entry.get("note", "")).strip()
        if not note_text:
            raise ValueError(f"Note for {sym!r} must have non-empty 'note'")
    return data


def index_cs_files(root: Path) -> tuple[dict[str, str], dict[str, str]]:
    scripts_dir = root / "scripts"
    raw_map: dict[str, str] = {}
    code_map: dict[str, str] = {}
    if not scripts_dir.exists():
        return raw_map, code_map
    for p in sorted(scripts_dir.glob("*.cs")):
        raw = p.read_text(encoding="utf-8")
        raw_map[p.name] = raw
        code_map[p.name] = strip_cs_comments_and_strings(raw)
    return raw_map, code_map


def _enclosing_types(code_lines: list[str]) -> list[str | None]:
    stack: list[tuple[int, str]] = []
    depth = 0
    enclosing: list[str | None] = []
    pending_type: str | None = None
    for cl in code_lines:
        m = TYPE_DECL.match(cl)
        if m:
            pending_type = m.group(1)
        enclosing.append(stack[-1][1] if stack else None)
        for ch in cl:
            if ch == "{":
                depth += 1
                if pending_type is not None:
                    stack.append((depth, pending_type))
                    pending_type = None
            elif ch == "}":
                if stack and stack[-1][0] == depth:
                    stack.pop()
                depth = max(0, depth - 1)
        if pending_type is not None and ";" in cl:
            pending_type = None
    return enclosing


def _match_member_decl_name(line: str) -> str | None:
    if not re.match(r"^\s*(?:public|private|internal|protected)\s+", line):
        return None
    if TYPE_DECL.match(line):
        return None
    # Strip RHS body / initializer / expression body so call sites on RHS are never matched
    head = re.split(r"=>|(?<![=!<>])=(?![=>])|\{|;", line, maxsplit=1)[0].strip()
    if not head:
        return None
    # Method declaration: ends with `Name(params...)` or `Name<T>(params...)` (or starts parameter list `Name(`)
    m_method = re.search(r"\b([A-Za-z_]\w*)\s*(?:<[^<>]+>)?\s*\([^()]*\)?\s*$", head)
    if m_method:
        name = m_method.group(1)
        # Ensure we didn't match a parameter name inside `Name(int x)` when head had unmatched `(`
        if head.count("(") > head.count(")"):
            before_open = head.rsplit("(", 1)[0].strip()
            m2 = re.search(r"\b([A-Za-z_]\w*)\s*(?:<[^<>]+>)?\s*$", before_open)
            if m2:
                return m2.group(1)
        return name
    # Property / field / constant declaration: ends with identifier
    m_prop = re.search(r"\b([A-Za-z_]\w*)\s*$", head)
    if m_prop:
        return m_prop.group(1)
    return None


def scan_script_annotations(
    raw_map: dict[str, str],
    code_map: dict[str, str],
    enclosing_map: dict[str, list[str | None]] | None = None,
) -> dict[str, list[str]]:
    """Find every ADAPTER/DEBT annotation in scripts/*.cs and map to its enclosing C# symbol."""
    found: dict[str, list[str]] = {}
    for fn in sorted(raw_map):
        raw_lines = raw_map[fn].splitlines()
        code_lines = code_map[fn].splitlines()
        enclosing = enclosing_map[fn] if enclosing_map is not None else _enclosing_types(code_lines)

        for i, line in enumerate(raw_lines):
            if not ADAPTER_PAT.search(line):
                continue
            s = line.strip()
            if "//" not in line and "/*" not in line and not s.startswith("*"):
                continue
            sym: str | None = None
            if s.startswith("///"):
                for j in range(i + 1, min(len(raw_lines), i + 20)):
                    cj = code_lines[j].strip()
                    if not cj or cj.startswith("["):
                        continue
                    tm = TYPE_DECL.match(code_lines[j])
                    if tm:
                        tname = tm.group(1)
                        sym = FILE_HEADER_SYMBOL_OVERRIDES.get((fn, tname), tname)
                        break
                    name = _match_member_decl_name(code_lines[j])
                    if name:
                        cls = enclosing[j]
                        sym = f"{cls}.{name}" if cls and name != cls else name
                        break
                    break
            else:
                for j in range(i, max(-1, i - 60), -1):
                    cj = code_lines[j].strip()
                    if not cj:
                        continue
                    name = _match_member_decl_name(code_lines[j])
                    if name and ("(" in cj or "=>" in cj or "{" in cj):
                        cls = enclosing[j]
                        sym = f"{cls}.{name}" if cls and name != cls else name
                        break
            if sym is None:
                raise ValueError(f"Could not resolve enclosing C# symbol for {fn}:{i + 1}: {s}")
            found.setdefault(sym, []).append(f"{fn}:{i + 1}")
    return found


def extract_open_continuation_text(root: Path) -> str:
    """Read only the two active open-debt sections of docs/continuation.md (excluding history & strike-through)."""
    cont_path = root / "docs" / "continuation.md"
    if not cont_path.exists():
        return ""
    lines = cont_path.read_text(encoding="utf-8").splitlines()
    chunks: list[str] = []
    mode: str | None = None
    for line in lines:
        if line.startswith("## Следующий срез"):
            mode = "next"
            continue
        if line.startswith("## Правило 100 % и список долга адаптеров"):
            mode = "debt"
            continue
        if line.startswith("## "):
            mode = None
            continue
        if mode == "next":
            if line.startswith("**Приоритет с 21.12"):
                mode = None
                continue
            chunks.append(line)
        elif mode == "debt":
            if "<details>" in line or line.startswith("Ниже — прежняя запись"):
                mode = None
                continue
            chunks.append(line)
    return re.sub(r"~~[^~]+~~", "", "\n".join(chunks))


def build_enclosing_map(code_map: dict[str, str]) -> dict[str, list[str | None]]:
    return {fn: _enclosing_types(code.splitlines()) for fn, code in code_map.items()}


def symbol_exists_in_scripts(
    symbol: str,
    code_map: dict[str, str],
    enclosing_map: dict[str, list[str | None]] | None = None,
) -> tuple[bool, list[tuple[str, int]]]:
    """Verify whether `Class.Member` or `Symbol` is declared in comment-stripped scripts/*.cs."""
    if "." in symbol:
        cls_name, mem_name = symbol.split(".", 1)
    else:
        cls_name, mem_name = None, symbol

    mem_re = re.compile(rf"\b{re.escape(mem_name)}\b")
    decl_sites: list[tuple[str, int]] = []

    for fn in sorted(code_map):
        code = code_map[fn]
        if not mem_re.search(code):
            continue
        code_lines = code.splitlines()
        enclosing = enclosing_map[fn] if enclosing_map is not None else _enclosing_types(code_lines)
        for idx, cl in enumerate(code_lines):
            if not mem_re.search(cl):
                continue
            if cls_name is None:
                tm = TYPE_DECL.match(cl)
                if tm and tm.group(1) == mem_name:
                    decl_sites.append((fn, idx + 1))
                elif _match_member_decl_name(cl) == mem_name:
                    decl_sites.append((fn, idx + 1))
            else:
                if enclosing[idx] == cls_name and _match_member_decl_name(cl) == mem_name:
                    decl_sites.append((fn, idx + 1))

    if decl_sites:
        return True, decl_sites
    return False, []


def find_callers(
    symbol: str,
    decl_sites: list[tuple[str, int]],
    code_map: dict[str, str],
    enclosing_map: dict[str, list[str | None]] | None = None,
) -> str:
    """Find distinct calling files / Class.Method locations in scripts/*.cs (excluding declaration)."""
    cls_name, mem_name = symbol.split(".", 1) if "." in symbol else (None, symbol)
    decl_set = set(decl_sites)
    decl_files = {fn for fn, _ in decl_sites}

    # Inspect declaration line to detect visibility (private) and method vs field/property
    is_private = False
    is_method = False
    for fn, ln in decl_sites:
        dl = code_map[fn].splitlines()[ln - 1]
        if re.match(r"^\s*private\b", dl):
            is_private = True
        if re.search(rf"\b{re.escape(mem_name)}\s*(?:<[^>]+>)?\s*\(", dl):
            is_method = True

    hints = OWNER_CONTEXT_HINTS.get(symbol)
    if is_method and hints:
        pat = re.compile(rf"\b{re.escape(mem_name)}\s*(?:<[^>]+>)?\s*\(")
    else:
        pat = re.compile(rf"\b{re.escape(mem_name)}\b")

    # Files declaring the same class (handles partial classes like Skirmish, SkirmishMain, OriginalHud)
    same_class_files: set[str] = set(decl_files)
    if cls_name:
        cls_decl_re = re.compile(rf"\b(?:class|struct|interface|enum|record)\s+{re.escape(cls_name)}\b")
        for fn, code in code_map.items():
            if cls_decl_re.search(code):
                same_class_files.add(fn)

    hints = OWNER_CONTEXT_HINTS.get(symbol)
    external_files: list[str] = []
    same_file_callers: list[str] = []

    for fn in sorted(code_map):
        if is_private and fn not in same_class_files:
            continue
        code = code_map[fn]
        if not pat.search(code):
            continue
        if hints and fn not in decl_files and not any(h in code for h in hints):
            continue

        code_lines = code.splitlines()
        enclosing = enclosing_map[fn] if enclosing_map is not None else _enclosing_types(code_lines)
        hit_here = False
        for idx, cl in enumerate(code_lines):
            ln = idx + 1
            if (fn, ln) in decl_set:
                continue
            s = cl.strip()
            if s.startswith(("using ", "namespace ")):
                continue
            if not pat.search(cl):
                continue
            if _match_member_decl_name(cl) == mem_name:
                continue
            tm = TYPE_DECL.match(cl)
            if tm and tm.group(1) == mem_name:
                continue
            if symbol == "CatchUpWorld.System" and not re.search(r"\.System\s*\(", cl):
                continue
            if symbol == "CampaignState.Advance" and fn not in decl_files and not re.search(r"(?:Campaign|campaign|state)\.Advance\s*\(", cl):
                continue
            if symbol == "DiplomacyState.Dead" and fn not in decl_files and not re.search(r"Diplomacy\.Dead\b", cl):
                continue
            if symbol == "Skirmish.Return" and fn not in decl_files and not re.search(r"\b(?:Battle\.)?Return\s*\(", cl):
                continue

            hit_here = True
            if fn in decl_files:
                caller_m = None
                for j in range(idx, max(-1, idx - 120), -1):
                    cname = _match_member_decl_name(code_lines[j])
                    if cname and cname != mem_name:
                        cls = enclosing[j]
                        caller_m = f"{cls}.{cname}" if cls else cname
                        break
                if caller_m and caller_m not in same_file_callers:
                    same_file_callers.append(caller_m)
        if hit_here and fn not in decl_files:
            external_files.append(fn)

    if external_files:
        shown = external_files[:3]
        suffix = f" (+{len(external_files) - 3})" if len(external_files) > 3 else ""
        return ", ".join(f"`{f}`" for f in shown) + suffix
    if same_file_callers:
        shown = same_file_callers[:2]
        suffix = f" (+{len(same_file_callers) - 2})" if len(same_file_callers) > 2 else ""
        return ", ".join(f"`{m}`" for m in shown) + suffix
    return "нет прямых вызовов в `scripts/`"


def lookup_last_pr(symbol: str, root: Path, cache: dict[str, str], use_git: bool = True) -> str:
    """Use `git log -n 1 -S <member>` to find the last PR / commit touching the symbol."""
    if not use_git:
        return "—"
    mem = symbol.split(".", 1)[-1]
    if mem in cache:
        return cache[mem]
    try:
        proc = subprocess.run(
            ["git", "log", "-n", "1", "-S", mem, "--format=%h %s", "--", "scripts/"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        line = proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else ""
        if not line:
            proc = subprocess.run(
                ["git", "log", "-n", "1", "-S", mem, "--format=%h %s"],
                cwd=str(root),
                capture_output=True,
                text=True,
                check=False,
            )
            line = proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else ""
    except OSError:
        line = ""

    if not line:
        res = "нет в `git log`"
    else:
        sha, _, subj = line.partition(" ")
        m = PR_NUM_RE.search(subj)
        res = f"`#{m.group(1)}` (`{sha}`)" if m else f"`{sha}`"
    cache[mem] = res
    return res


def collect_entries(
    root: Path = ROOT,
    *,
    strict_notes: bool = True,
    use_git: bool = True,
) -> dict[str, Any]:
    notes_data = load_notes(root)
    notes_map: dict[str, dict[str, Any]] = notes_data["notes"]
    cont_specs: list[dict[str, str]] = notes_data.get("continuation_symbols", [])
    updated = notes_data["updated"]

    raw_map, code_map = index_cs_files(root)
    enclosing_map = build_enclosing_map(code_map)
    script_hits = scan_script_annotations(raw_map, code_map, enclosing_map)
    cont_text = extract_open_continuation_text(root)

    # Merge sources deterministically by symbol name
    sources_by_sym: dict[str, set[str]] = {}
    for sym, locs in script_hits.items():
        first_file = locs[0].split(":", 1)[0]
        sources_by_sym.setdefault(sym, set()).add(f"`scripts/{first_file}`")

    for spec in cont_specs:
        sym = spec["symbol"]
        token = spec["token"]
        section = spec["section"]
        if cont_text and token in cont_text:
            sources_by_sym.setdefault(sym, set()).add(f"`continuation.md` ({section})")
        elif not cont_text:
            # Temp test root without continuation.md: still honor symbol if listed
            sources_by_sym.setdefault(sym, set()).add(f"`continuation.md` ({section})")

    if not sources_by_sym:
        raise ValueError("Debt register collected zero entries")

    pr_cache: dict[str, str] = {}
    open_visible: list[dict[str, Any]] = []
    open_internal: list[dict[str, Any]] = []
    closed: list[dict[str, Any]] = []

    for sym in sorted(sources_by_sym):
        if sym not in notes_map:
            if strict_notes:
                raise ValueError(f"Missing curated player note for symbol {sym!r} in data/debt_player_notes.json")
            note_info = {"visible": False, "note": "(нет описания)"}
        else:
            note_info = notes_map[sym]

        exists, decl_sites = symbol_exists_in_scripts(sym, code_map, enclosing_map)
        status = "открыта" if exists else "закрыта"
        callers = find_callers(sym, decl_sites, code_map, enclosing_map) if exists else "—"
        last_pr = lookup_last_pr(sym, root, pr_cache, use_git=use_git)
        src_str = "; ".join(sorted(sources_by_sym[sym]))

        entry = {
            "symbol": sym,
            "status": status,
            "source": src_str,
            "callers": callers,
            "last_pr": last_pr,
            "visible": bool(note_info["visible"]),
            "note": str(note_info["note"]).strip(),
        }
        if not exists:
            closed.append(entry)
        elif entry["visible"]:
            open_visible.append(entry)
        else:
            open_internal.append(entry)

    return {
        "updated": updated,
        "open_visible": open_visible,
        "open_internal": open_internal,
        "closed": closed,
    }


def render_doc(data: dict[str, Any]) -> str:
    ov = data["open_visible"]
    oi = data["open_internal"]
    cl = data["closed"]
    updated = data["updated"]
    total = len(ov) + len(oi) + len(cl)

    lines = [
        "# Реестр открытых долгов и адаптеров (G143)",
        "",
        "Собран автоматически по пометкам `ADAPTER`/`DEBT` в `scripts/*.cs` и открытым разделам долгов [continuation.md](continuation.md) («Следующий срез» и «Правило 100 % и список долга адаптеров», без зачёркнутых записей и истории `<details>`).",
        "",
        f"- **Инструмент:** [`tools/debt_register_audit.py`](../tools/debt_register_audit.py) (`--write` / `--check` / `--verify-symbols`).",
        f"- **Пояснения для игрока:** [`data/debt_player_notes.json`](../data/debt_player_notes.json) (вручную, дата актуализации: **{updated}**).",
        f"- **Всего символов в реестре:** {total} — **открыто, видно игроку:** {len(ov)}; **открыто, внутренние:** {len(oi)}; **закрыто (символ удалён из `scripts/`):** {len(cl)}.",
        "- **Правило статуса:** инструмент ищет символ в коде `scripts/*.cs` без комментариев и строк; если символа больше нет, запись автоматически уходит в раздел «Закрыто».",
        "- **Стабильность теста:** [`tests/test_debt_register.py`](../tests/test_debt_register.py) проверяет существование/отсутствие символов в `scripts/*.cs`, полноту JSON-пояснений и отсутствие константных столбцов, но **не** требует пословного совпадения с `docs/continuation.md`.",
        "",
        "## 1. Открыто, видно игроку",
        "",
        "| Символ | Источник | Кто зовёт из игры | Последний PR | Что видит игрок |",
        "| --- | --- | --- | --- | --- |",
    ]
    for it in ov:
        lines.append(
            f"| `{it['symbol']}` | {it['source']} | {it['callers']} | {it['last_pr']} | {it['note']} |"
        )

    lines.extend([
        "",
        "## 2. Открыто, не видно игроку",
        "",
        "| Символ | Источник | Кто зовёт из игры | Последний PR | Суть долга |",
        "| --- | --- | --- | --- | --- |",
    ])
    for it in oi:
        lines.append(
            f"| `{it['symbol']}` | {it['source']} | {it['callers']} | {it['last_pr']} | {it['note']} |"
        )

    lines.extend([
        "",
        "## 3. Закрыто (символ удалён из `scripts/`)",
        "",
        "Упомянуты как открытый долг в [continuation.md](continuation.md), но в коде `scripts/*.cs` уже отсутствуют — пометки можно убрать.",
        "",
        "| Символ | Последний PR (удаление) | Что было долгом |",
        "| --- | --- | --- |",
    ])
    for it in cl:
        lines.append(
            f"| `{it['symbol']}` | {it['last_pr']} | {it['note']} |"
        )

    lines.extend([
        "",
        "## Как обновлять реестр",
        "",
        "1. При добавлении новой пометки `ADAPTER`/`DEBT` в `scripts/` добавить одну фразу для игрока в [`data/debt_player_notes.json`](../data/debt_player_notes.json) и обновить поле `updated`.",
        "2. Пересобрать документ: `python3 tools/debt_register_audit.py --write`.",
        "3. Для проверки символов без привязки к правкам текста `continuation.md`: `python3 tools/debt_register_audit.py --verify-symbols`.",
        "",
    ])
    return "\n".join(lines)


def parse_doc_sections(doc_text: str) -> dict[str, list[str]]:
    """Extract symbols from the three tables of docs/debt-register.md."""
    sections = {"open_visible": [], "open_internal": [], "closed": []}
    cur: str | None = None
    for line in doc_text.splitlines():
        if line.startswith("## 1. Открыто, видно игроку"):
            cur = "open_visible"
            continue
        if line.startswith("## 2. Открыто, не видно игроку"):
            cur = "open_internal"
            continue
        if line.startswith("## 3. Закрыто"):
            cur = "closed"
            continue
        if line.startswith("## "):
            cur = None
            continue
        if cur is not None and line.startswith("| `"):
            first_cell = line.split("|")[1].strip()
            sym = first_cell.strip("`").strip()
            if sym:
                sections[cur].append(sym)
    return sections


def verify_symbols_in_doc(root: Path = ROOT) -> list[str]:
    """Verify every open symbol exists in scripts/, every closed symbol is absent, and every live ADAPTER/DEBT has a note."""
    errors: list[str] = []
    doc_path = root / "docs" / "debt-register.md"
    if not doc_path.exists():
        return [f"Missing {doc_path}"]
    notes_data = load_notes(root)
    notes_map = notes_data["notes"]
    raw_map, code_map = index_cs_files(root)
    enclosing_map = build_enclosing_map(code_map)
    script_hits = scan_script_annotations(raw_map, code_map, enclosing_map)

    parsed = parse_doc_sections(doc_path.read_text(encoding="utf-8"))
    if not parsed["open_visible"] or not parsed["open_internal"] or not parsed["closed"]:
        errors.append("One or more sections in docs/debt-register.md are empty")

    for sym in parsed["open_visible"] + parsed["open_internal"]:
        exists, _ = symbol_exists_in_scripts(sym, code_map, enclosing_map)
        if not exists:
            errors.append(f"Open symbol missing from scripts/*.cs (should be closed): {sym}")
        if sym not in notes_map:
            errors.append(f"Open symbol missing curated note in data/debt_player_notes.json: {sym}")

    for sym in parsed["closed"]:
        exists, _ = symbol_exists_in_scripts(sym, code_map, enclosing_map)
        if exists:
            errors.append(f"Closed symbol still exists in scripts/*.cs: {sym}")

    doc_open = set(parsed["open_visible"]) | set(parsed["open_internal"])
    for sym in sorted(script_hits):
        if sym not in notes_map:
            errors.append(f"Live ADAPTER/DEBT symbol missing curated note: {sym}")
        if sym not in doc_open:
            errors.append(f"Live ADAPTER/DEBT symbol missing from open sections of docs/debt-register.md: {sym}")

    return errors


def check_no_constant_columns(doc_text: str) -> list[str]:
    errors: list[str] = []
    lines = doc_text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("| ---"):
            headers = [c.strip() for c in lines[i].strip("|").split("|")]
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                j += 1
            if len(rows) >= 2:
                for col_idx, col_name in enumerate(headers):
                    vals = {r[col_idx] for r in rows if col_idx < len(r)}
                    if len(vals) <= 1:
                        errors.append(f"Constant column {col_name!r} with value {next(iter(vals))!r}")
            i = j
        else:
            i += 1
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="G143 debt register generator & verifier")
    parser.add_argument("--write", action="store_true", help="Regenerate docs/debt-register.md")
    parser.add_argument("--check", action="store_true", help="Verify symbols and full doc sync")
    parser.add_argument("--verify-symbols", action="store_true", help="Verify symbols and notes without full text diff")
    args = parser.parse_args()

    if args.verify_symbols:
        errs = verify_symbols_in_doc(ROOT)
        errs.extend(check_no_constant_columns(DOC_PATH.read_text(encoding="utf-8")))
        if errs:
            for e in errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        print("OK: debt-register symbols and notes verified")
        return 0

    data = collect_entries(ROOT, strict_notes=True, use_git=True)
    text = render_doc(data)
    col_errs = check_no_constant_columns(text)
    if col_errs:
        for e in col_errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    if args.write:
        DOC_PATH.write_text(text, encoding="utf-8")
        print(
            f"Wrote {DOC_PATH} (open_visible={len(data['open_visible'])}, "
            f"open_internal={len(data['open_internal'])}, closed={len(data['closed'])})"
        )
        return 0

    if args.check:
        errs = verify_symbols_in_doc(ROOT)
        if not DOC_PATH.exists() or DOC_PATH.read_text(encoding="utf-8") != text:
            errs.append("docs/debt-register.md out of date; run tools/debt_register_audit.py --write")
        if errs:
            for e in errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        print(
            f"OK: debt-register (open_visible={len(data['open_visible'])}, "
            f"open_internal={len(data['open_internal'])}, closed={len(data['closed'])})"
        )
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
