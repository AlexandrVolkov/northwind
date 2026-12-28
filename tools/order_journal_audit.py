#!/usr/bin/env python3
"""G170 live audit: verifies every Skirmish order journal invariant against scripts/ and remake/.

Checks four invariants dynamically without hardcoded op counts, line numbers, or file hashes:
  1. Every ``LogOrder("Op", ...)`` in ``scripts/*.cs`` has a ``case "Op"`` in ``scripts/SkirmishReplay.cs``.
  2. Every ``LogOrder``'s ``Ids`` usage, ``Ints`` count, and ``Ints`` argument order match its replay executor.
  3. No order method reads a mutable screen-assigned ``Skirmish`` property (set in ``SkirmishMain.cs`` or
     ``remake/*.cs``) unless that property is recorded in the order's ``LogOrder`` and restored in replay,
     written by another replay order (e.g. ``Pause`` -> ``Paused``), or persisted directly by ``SkirmishSave``.
  4. No replay branch uses throwing lookups (e.g. ``.First(...)``, ``.Single(...)``, ``.Last(...)``,
     ``Find(...)!``) that would crash when replaying a rejected order.

Usage:
  python3 tools/order_journal_audit.py --check
  python3 tools/order_journal_audit.py --check --repo /path/to/checkout
"""
from __future__ import annotations

import argparse
import dataclasses
import pathlib
import re
import sys


REPO = pathlib.Path(__file__).resolve().parent.parent


@dataclasses.dataclass(frozen=True)
class MethodDef:
    file: str
    name: str
    line: int
    params: tuple[tuple[str, str], ...]  # (type, name)
    body: str


@dataclasses.dataclass(frozen=True)
class WriterSite:
    op: str
    file: str
    line: int
    method: str
    method_params: tuple[tuple[str, str], ...]
    ids_expr: str
    ints_exprs: tuple[str, ...]
    ints_variadic: bool
    ints_prefix_count: int
    raw_args: str


@dataclasses.dataclass(frozen=True)
class ReplayCase:
    op: str
    line: int
    body: str
    effective_body: str


@dataclasses.dataclass(frozen=True)
class AuditResult:
    writers: dict[str, tuple[WriterSite, ...]]
    replay_cases: dict[str, ReplayCase]
    missing_executors: tuple[str, ...]
    signature_mismatches: tuple[str, ...]
    unlogged_screen_props: tuple[str, ...]
    unsafe_replay_cases: tuple[str, ...]

    @property
    def all_errors(self) -> tuple[str, ...]:
        out: list[str] = []
        for op in self.missing_executors:
            out.append(f"[Rule 1] Missing SkirmishReplay case for LogOrder({op!r})")
        for msg in self.signature_mismatches:
            out.append(f"[Rule 2] {msg}")
        for msg in self.unlogged_screen_props:
            out.append(f"[Rule 3] {msg}")
        for msg in self.unsafe_replay_cases:
            out.append(f"[Rule 4] {msg}")
        return tuple(out)


_CS_TOKEN_RE = re.compile(
    r'@"(?:""|[^"])*"'
    r'|"(?:\\.|[^"\\\n])*"'
    r"|'(?:\\.|[^'\\\n])*'"
    r'|//[^\n]*'
    r'|/\*[\s\S]*?\*/'
)


def _strip_comments_preserve_lines(text: str) -> str:
    """Remove C# // and /* */ comments while preserving string literals and line numbers."""
    def _repl(m: re.Match[str]) -> str:
        s = m.group(0)
        if s.startswith("//"):
            return ""
        if s.startswith("/*"):
            return "\n" * s.count("\n")
        return s

    return _CS_TOKEN_RE.sub(_repl, text)


def _split_top_level(expr: str, sep: str = ",") -> list[str]:
    """Split a C# argument/element list by ``sep`` outside (), [], {}, and quotes."""
    parts: list[str] = []
    cur: list[str] = []
    paren = bracket = brace = angle = 0
    in_str = False
    in_char = False
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        nxt = expr[i + 1] if i + 1 < n else ""
        if in_str:
            cur.append(ch)
            if ch == "\\" and i + 1 < n:
                cur.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if in_char:
            cur.append(ch)
            if ch == "\\" and i + 1 < n:
                cur.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_char = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            cur.append(ch)
        elif ch == "'":
            in_char = True
            cur.append(ch)
        elif ch == "(":
            paren += 1
            cur.append(ch)
        elif ch == ")":
            paren = max(0, paren - 1)
            cur.append(ch)
        elif ch == "[":
            bracket += 1
            cur.append(ch)
        elif ch == "]":
            bracket = max(0, bracket - 1)
            cur.append(ch)
        elif ch == "{":
            brace += 1
            cur.append(ch)
        elif ch == "}":
            brace = max(0, brace - 1)
            cur.append(ch)
        elif ch == sep and paren == 0 and bracket == 0 and brace == 0 and angle == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail or parts:
        parts.append(tail)
    return parts


def _extract_balanced(text: str, start_idx: int, open_ch: str = "(", close_ch: str = ")") -> tuple[str, int]:
    """Extract balanced content starting right AFTER ``open_ch`` at ``start_idx - 1``."""
    depth = 1
    i = start_idx
    n = len(text)
    in_str = False
    in_char = False
    while i < n:
        ch = text[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if in_char:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == "'":
                in_char = False
            i += 1
            continue
        if ch == '"':
            in_str = True
        elif ch == "'":
            in_char = True
        elif ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[start_idx:i], i + 1
        i += 1
    return text[start_idx:], n


def _parse_params(param_str: str) -> tuple[tuple[str, str], ...]:
    if not param_str.strip():
        return ()
    out: list[tuple[str, str]] = []
    for raw in _split_top_level(param_str):
        if not raw:
            continue
        cleaned = raw.split("=", 1)[0].strip()
        cleaned = re.sub(r"\b(?:params|ref|out|in|this)\s+", "", cleaned).strip()
        tokens = cleaned.split()
        if len(tokens) >= 2:
            out.append((" ".join(tokens[:-1]), tokens[-1]))
    return tuple(out)


def _extract_methods_in_file(path: pathlib.Path) -> list[MethodDef]:
    raw_text = path.read_text(encoding="utf-8")
    clean = _strip_comments_preserve_lines(raw_text)
    rel = f"scripts/{path.name}"
    methods: list[MethodDef] = []

    line_sig_re = re.compile(
        r"^[ \t]*(?:\[[^\]]+\][ \t]*)*"
        r"(?:public|private|internal|protected)[ \t]+"
        r"(?:(?:static|virtual|override|sealed|async|new)[ \t]+)*"
        r"(?!(?:class|struct|record|enum|interface|delegate|const|readonly|event)\b)"
        r"(?:\([^)]*\)|[^\s=;{()]+(?:<[^<>]*>)?(?:\[\])?\??)[ \t]+"
        r"([A-Za-z_][A-Za-z0-9_]*)[ \t]*(\([^)]*\))?[ \t]*(?=\{|=>|$)"
    )

    offset = 0
    lines = clean.splitlines(keepends=True)
    for line_idx, line in enumerate(lines):
        s = line.rstrip("\r\n")
        if len(s) > 400 and "{" in s:
            header_part = s[: s.index("{") + 1]
        else:
            header_part = s
        m = line_sig_re.match(header_part)
        if m:
            name = m.group(1)
            if name not in {"if", "for", "foreach", "while", "switch", "catch", "lock", "using", "get", "set"}:
                params = _parse_params(m.group(2)[1:-1]) if m.group(2) else ()
                pos = offset + m.end()
                while pos < len(clean) and clean[pos] in " \t\r\n":
                    pos += 1
                if pos < len(clean) and clean[pos] == "{":
                    body, _ = _extract_balanced(clean, pos + 1, "{", "}")
                    methods.append(MethodDef(file=rel, name=name, line=line_idx + 1, params=params, body=body))
                elif pos < len(clean) and clean.startswith("=>", pos):
                    j = pos + 2
                    depth = 0
                    in_str = in_char = False
                    while j < len(clean):
                        c = clean[j]
                        if in_str:
                            if c == "\\" and j + 1 < len(clean):
                                j += 2
                                continue
                            if c == '"':
                                in_str = False
                        elif in_char:
                            if c == "\\" and j + 1 < len(clean):
                                j += 2
                                continue
                            if c == "'":
                                in_char = False
                        else:
                            if c == '"':
                                in_str = True
                            elif c == "'":
                                in_char = True
                            elif c in "([{":
                                depth += 1
                            elif c in ")]}":
                                depth = max(0, depth - 1)
                            elif c == ";" and depth == 0:
                                break
                        j += 1
                    methods.append(MethodDef(file=rel, name=name, line=line_idx + 1, params=params, body=clean[pos + 2 : j]))
        offset += len(line)
    return methods


def _extract_all_methods(scripts_dir: pathlib.Path) -> list[MethodDef]:
    out: list[MethodDef] = []
    for path in sorted(scripts_dir.glob("*.cs")):
        raw = path.read_text(encoding="utf-8")
        if "LogOrder(" not in raw and "partial class Skirmish" not in raw:
            continue
        out.extend(_extract_methods_in_file(path))
    return out


def _classify_ints(int_args: list[str]) -> tuple[tuple[str, ...], bool, int]:
    """Return (exprs, is_variadic, fixed_prefix_count)."""
    if len(int_args) == 1:
        arg = int_args[0].strip()
        # Collection expression `[a, b, .. rest]`
        if arg.startswith("[") and arg.endswith("]"):
            elems = _split_top_level(arg[1:-1])
            if any(e.startswith("..") for e in elems):
                prefix = [e for e in elems if not e.startswith("..")]
                return (tuple(prefix), True, len(prefix))
            return (tuple(elems), False, len(elems))
        if ".ToArray()" in arg or arg.startswith("new int["):
            return ((arg,), True, 0)
    return (tuple(int_args), False, len(int_args))


def extract_log_orders(methods: list[MethodDef]) -> dict[str, tuple[WriterSite, ...]]:
    by_op: dict[str, list[WriterSite]] = {}
    for md in methods:
        if md.name == "LogOrder" or "LogOrder(" not in md.body:
            continue
        for m_call in re.finditer(r"\bLogOrder\(", md.body):
            raw_args, _ = _extract_balanced(md.body, m_call.end(), "(", ")")
            parts = _split_top_level(raw_args)
            if len(parts) < 2:
                continue
            op_expr = parts[0]
            ids_expr = parts[1]
            int_args = [p for p in parts[2:] if p != ""]
            ints_exprs, is_var, prefix_n = _classify_ints(int_args)
            ops = re.findall(r'"([^"]+)"', op_expr)
            line_no = md.line + md.body.count("\n", 0, m_call.start())
            for op in ops:
                by_op.setdefault(op, []).append(
                    WriterSite(
                        op=op,
                        file=md.file,
                        line=line_no,
                        method=md.name,
                        method_params=md.params,
                        ids_expr=ids_expr,
                        ints_exprs=ints_exprs,
                        ints_variadic=is_var,
                        ints_prefix_count=prefix_n,
                        raw_args=raw_args.strip(),
                    )
                )
    return {op: tuple(sites) for op, sites in sorted(by_op.items())}


def extract_replay_cases(scripts_dir: pathlib.Path, methods: list[MethodDef]) -> dict[str, ReplayCase]:
    replay_path = scripts_dir / "SkirmishReplay.cs"
    clean = _strip_comments_preserve_lines(replay_path.read_text(encoding="utf-8"))
    methods_by_name = {m.name: m for m in methods}

    sw_m = re.search(r"\bswitch\s*\(\s*e\.Op\s*\)\s*\{", clean)
    if not sw_m:
        return {}
    sw_body, _ = _extract_balanced(clean, sw_m.end(), "{", "}")
    sw_start_line = clean.count("\n", 0, sw_m.end()) + 1

    # Split cases at top-level `case ` / `default:` lines
    cases: dict[str, ReplayCase] = {}
    case_re = re.compile(r"(?m)^[ \t]*case[ \t]+([^:]+):(.*)$")
    matches = list(case_re.finditer(sw_body))
    default_m = re.search(r"(?m)^[ \t]*default[ \t]*:", sw_body)
    end_limit = default_m.start() if default_m else len(sw_body)

    for idx, m in enumerate(matches):
        if m.start() >= end_limit:
            break
        next_start = matches[idx + 1].start() if idx + 1 < len(matches) else end_limit
        next_start = min(next_start, end_limit)
        head = m.group(1)
        body = sw_body[m.end(1) + 1 : next_start].strip()
        line_no = sw_start_line + sw_body.count("\n", 0, m.start())
        effective = body
        # Inline dedicated Replay*(e) helpers (e.g. ReplayDepart(e), ReplayReturn(e))
        for hm in re.finditer(r"\b(Replay[A-Z][A-Za-z0-9_]*)\s*\(\s*e\s*\)", body):
            helper = methods_by_name.get(hm.group(1))
            if helper is not None:
                effective = effective + "\n" + helper.body
        for op in re.findall(r'"([^"]+)"', head):
            cases[op] = ReplayCase(op=op, line=line_no, body=body, effective_body=effective)
    return dict(sorted(cases.items()))


def _classify_ids_writer(ids_expr: str) -> str:
    s = ids_expr.strip()
    if s in {"null", "[]", "Array.Empty<uint>()"}:
        return "none"
    if s.startswith("[") and s.endswith("]") and not s[1:-1].strip().startswith(".."):
        elems = _split_top_level(s[1:-1])
        if len(elems) == 1:
            return "single"
    return "list"


def _classify_ids_replay(effective_body: str) -> str:
    if re.search(r"\bFor\s*\(", effective_body) or re.search(r"\be\.Ids\s*\[\s*0\s*\]", effective_body):
        return "single"
    if re.search(r"\be\.Ids\b", effective_body):
        return "list"
    return "none"


def _check_signature_and_order(
    writers: dict[str, tuple[WriterSite, ...]],
    replay_cases: dict[str, ReplayCase],
    methods_by_name: dict[str, list[MethodDef]],
) -> tuple[str, ...]:
    errors: list[str] = []
    for op, sites in sorted(writers.items()):
        rc = replay_cases.get(op)
        if rc is None:
            continue
        eff = rc.effective_body
        r_ids = _classify_ids_replay(eff)
        r_variadic = bool(re.search(r"\be\.Ints\s*\.\s*(?:Select|AsSpan|ToArray|Skip)\b", eff))
        r_indices = sorted({int(x) for x in re.findall(r"\be\.Ints\s*\[\s*(\d+)\s*\]", eff)})

        for w in sites:
            # 1) Ids parity
            w_ids = _classify_ids_writer(w.ids_expr)
            if r_ids != "none" and w_ids == "none":
                errors.append(
                    f"Op {op!r} ({w.file}:{w.line}): replay reads Ids ({r_ids}), but LogOrder passes {w.ids_expr!r}"
                )
            elif r_ids == "single" and w_ids == "list":
                errors.append(
                    f"Op {op!r} ({w.file}:{w.line}): replay reads single Id ({r_ids}), but LogOrder passes list {w.ids_expr!r}"
                )

            # 2) Ints count & contiguity parity
            if w.ints_variadic:
                if not r_variadic:
                    errors.append(
                        f"Op {op!r} ({w.file}:{w.line}): LogOrder writes variadic Ints, but replay does not read variadically"
                    )
                expected_prefix = list(range(w.ints_prefix_count))
                if r_indices != expected_prefix:
                    errors.append(
                        f"Op {op!r} ({w.file}:{w.line}): variadic prefix Ints mismatch: writer logs {expected_prefix}, replay indexes {r_indices}"
                    )
                if w.ints_prefix_count > 0:
                    span_starts = [int(x) for x in re.findall(r"\be\.Ints\.AsSpan\(\s*(\d+)", eff)]
                    if w.ints_prefix_count not in span_starts:
                        errors.append(
                            f"Op {op!r} ({w.file}:{w.line}): variadic slice in replay does not start at prefix offset {w.ints_prefix_count}"
                        )
            else:
                if r_variadic:
                    errors.append(
                        f"Op {op!r} ({w.file}:{w.line}): LogOrder writes {len(w.ints_exprs)} fixed Ints, but replay reads variadically"
                    )
                else:
                    expected = list(range(len(w.ints_exprs)))
                    if r_indices != expected:
                        errors.append(
                            f"Op {op!r} ({w.file}:{w.line}): Ints count mismatch: LogOrder writes {len(w.ints_exprs)} value(s) {expected}, replay reads {r_indices}"
                        )
                        continue

            # 3) Ints argument ORDER parity when replay calls the writer's own method (or assigns a property)
            if not w.ints_variadic and len(w.ints_exprs) > 0:
                order_err = _check_arg_order(w, eff)
                if order_err:
                    errors.extend(order_err)

    return tuple(errors)


def _check_arg_order(w: WriterSite, eff: str) -> list[str]:
    """Verify the positional order of Ints[0..N-1] matches the writer method's parameters."""
    errors: list[str] = []
    param_names = [pname for _, pname in w.method_params]
    if not param_names:
        return errors

    # Map each Ints[i] -> expected semantic token (param name + optional .X/.Y, or property name)
    expected_by_idx: dict[int, tuple[str, str | None]] = {}

    # A) Direct property assignments in replay before calling method (e.g. `LineIndex = e.Ints[4]`)
    for pm in re.finditer(r"\b([A-Z][A-Za-z0-9_]*)\s*=\s*(?:\([^)]+\)\s*)?e\.Ints\s*\[\s*(\d+)\s*\]", eff):
        expected_by_idx[int(pm.group(2))] = (pm.group(1), None)

    # B) Call to the same enclosing method `w.method(...)` in replay
    call_m = re.search(rf"\b{re.escape(w.method)}\s*\(", eff)
    if call_m:
        call_args_str, _ = _extract_balanced(eff, call_m.end(), "(", ")")
        call_args = _split_top_level(call_args_str)
        for arg_pos, arg_expr in enumerate(call_args):
            if arg_pos >= len(w.method_params):
                break
            ptype, pname = w.method_params[arg_pos]
            # Vector2I(e.Ints[i], e.Ints[j]) -> .X at i, .Y at j
            vm = re.search(
                r"\bnew\s+Vector2I\s*\(\s*(?:\([^)]+\)\s*)?e\.Ints\s*\[\s*(\d+)\s*\]\s*,\s*(?:\([^)]+\)\s*)?e\.Ints\s*\[\s*(\d+)\s*\]\s*\)",
                arg_expr,
            )
            if vm:
                expected_by_idx[int(vm.group(1))] = (pname, "X")
                expected_by_idx[int(vm.group(2))] = (pname, "Y")
                continue
            # Single e.Ints[i] in argument (direct, cast, ternary `!= 0`, or lambda `r => r.Id == e.Ints[0]`)
            idxs = [int(x) for x in re.findall(r"\be\.Ints\s*\[\s*(\d+)\s*\]", arg_expr)]
            if len(idxs) == 1:
                expected_by_idx[idxs[0]] = (pname, None)

    param_set = set(param_names)
    for idx, (target_name, coord) in sorted(expected_by_idx.items()):
        if idx >= len(w.ints_exprs):
            continue
        logged_expr = w.ints_exprs[idx]
        # Extract root identifiers in logged_expr (ignoring casts like `(int)`)
        stripped = re.sub(r"\(\s*[A-Za-z_][A-Za-z0-9_.]*\s*\)", " ", logged_expr)
        if coord is not None:
            # Must contain `target_name.X` or `target_name.Y`
            if not re.search(rf"\b{re.escape(target_name)}\.{coord}\b", stripped):
                # Only flag if logged_expr references another parameter or the wrong coordinate
                wrong_coord = "Y" if coord == "X" else "X"
                if re.search(rf"\b{re.escape(target_name)}\.{wrong_coord}\b", stripped) or any(
                    re.search(rf"\b{re.escape(other)}\b", stripped) for other in param_set - {target_name}
                ):
                    errors.append(
                        f"Op {w.op!r} ({w.file}:{w.line}): Ints[{idx}] order mismatch: expected {target_name}.{coord}, got {logged_expr!r}"
                    )
        else:
            if not re.search(rf"\b{re.escape(target_name)}\b", stripped):
                other_refs = [other for other in param_set - {target_name} if re.search(rf"\b{re.escape(other)}\b", stripped)]
                if other_refs:
                    errors.append(
                        f"Op {w.op!r} ({w.file}:{w.line}): Ints[{idx}] order mismatch: replay passes it to {target_name!r}, but LogOrder logs {logged_expr!r} (references {other_refs})"
                    )
    return errors


def _find_screen_assigned_skirmish_props(repo: pathlib.Path) -> set[str]:
    """Find mutable non-delegate properties of Skirmish assigned by SkirmishMain.cs or remake/*.cs."""
    # 1) Find delegate/event properties on Skirmish (e.g. `Action<...> Booked`) to exclude pure telemetry hooks
    delegate_props: set[str] = set()
    skirmish_props: set[str] = set()
    prop_re = re.compile(
        r"(?m)^[ \t]*(?:\[[^\]]+\][ \t]*)*(?:public|internal)[ \t]+"
        r"((?:\([^)]*\)|[^\s=;{()]+(?:<[^<>]*>)?(?:\[\])?\??))[ \t]+"
        r"([A-Z][A-Za-z0-9_]*)[ \t]*\{[^}\n]*\bset\b"
    )
    for path in sorted((repo / "scripts").glob("*.cs")):
        clean = _strip_comments_preserve_lines(path.read_text(encoding="utf-8"))
        for m in prop_re.finditer(clean):
            ptype, pname = m.group(1).strip(), m.group(2)
            skirmish_props.add(pname)
            if ptype.startswith(("Action", "Func")):
                delegate_props.add(pname)

    # 2) Scan UI/screen files for `Battle.<Prop> =` / `battle.<Prop> =`
    screen_files: list[pathlib.Path] = []
    main_cs = repo / "scripts" / "SkirmishMain.cs"
    if main_cs.is_file():
        screen_files.append(main_cs)
    remake_dir = repo / "remake"
    if remake_dir.is_dir():
        screen_files.extend(sorted(remake_dir.glob("*.cs")))

    assigned: set[str] = set()
    assign_re = re.compile(r"\b(?:Battle|battle)\.([A-Z][A-Za-z0-9_]*)\s*(?<![=!<>])=(?![=>])")
    for sf in screen_files:
        clean = _strip_comments_preserve_lines(sf.read_text(encoding="utf-8"))
        for m in assign_re.finditer(clean):
            prop = m.group(1)
            if prop in skirmish_props and prop not in delegate_props:
                assigned.add(prop)
    return assigned


def _find_save_persisted_props(scripts_dir: pathlib.Path) -> set[str]:
    """Properties explicitly copied by SkirmishSave.Capture and restored by SkirmishSave.Restore."""
    replay_text = _strip_comments_preserve_lines((scripts_dir / "SkirmishReplay.cs").read_text(encoding="utf-8"))
    capture_m = re.search(r"\bpublic\s+static\s+Data\s+Capture\s*\([^)]*\)\s*\{", replay_text)
    restore_m = re.search(r"\bpublic\s+static\s+Skirmish\s+Restore\s*\([^)]*\)\s*\{", replay_text)
    if not capture_m or not restore_m:
        return set()
    cap_body, _ = _extract_balanced(replay_text, capture_m.end(), "{", "}")
    res_body, _ = _extract_balanced(replay_text, restore_m.end(), "{", "}")
    cap_props = set(re.findall(r"\bbattle\.([A-Z][A-Za-z0-9_]*)\b", cap_body))
    res_props = set(re.findall(r"\bbattle\.([A-Z][A-Za-z0-9_]*)\b", res_body))
    return cap_props & res_props


def _check_unlogged_screen_props(
    repo: pathlib.Path,
    methods: list[MethodDef],
    writers: dict[str, tuple[WriterSite, ...]],
    replay_cases: dict[str, ReplayCase],
) -> tuple[str, ...]:
    screen_props = _find_screen_assigned_skirmish_props(repo)
    if not screen_props:
        return ()

    saved_props = _find_save_persisted_props(repo / "scripts")

    # Map each screen prop -> which replay ops assign it (`Prop = ...`)
    prop_assigned_in_ops: dict[str, set[str]] = {p: set() for p in screen_props}
    for op, rc in replay_cases.items():
        for p in screen_props:
            if re.search(rf"\b{re.escape(p)}\s*(?<![=!<>])=(?![=>])", rc.effective_body):
                prop_assigned_in_ops[p].add(op)

    # Index Skirmish methods by name (skip static Original*.cs / SkirmishMain.cs) and precompute direct reads/callees once
    prop_union_re = re.compile(r"\b(" + "|".join(re.escape(p) for p in sorted(screen_props)) + r")\b")
    callee_re = re.compile(r"(?<!\.)\b([A-Z][A-Za-z0-9_]*)\s*\(")
    skirmish_methods = [
        md for md in methods
        if md.file != "scripts/SkirmishMain.cs" and md.file.startswith("scripts/Skirmish")
    ]
    methods_by_name: dict[str, list[MethodDef]] = {}
    direct_reads: dict[tuple[str, int, str], set[str]] = {}
    direct_callees: dict[tuple[str, int, str], set[str]] = {}
    for md in skirmish_methods:
        methods_by_name.setdefault(md.name, []).append(md)
        body_no_log = md.body
        if "LogOrder(" in body_no_log:
            cleaned_parts: list[str] = []
            pos = 0
            for m_call in re.finditer(r"\bLogOrder\(", body_no_log):
                cleaned_parts.append(body_no_log[pos : m_call.start()])
                _, end_idx = _extract_balanced(body_no_log, m_call.end(), "(", ")")
                pos = end_idx
            cleaned_parts.append(body_no_log[pos:])
            effective_body = "".join(cleaned_parts)
        else:
            effective_body = body_no_log
        key = (md.file, md.line, md.name)
        direct_reads[key] = set(prop_union_re.findall(effective_body))
        direct_callees[key] = set(callee_re.findall(effective_body))

    order_method_names = {w.method for sites in writers.values() for w in sites}

    def collect_reads(start_method: MethodDef) -> set[str]:
        visited: set[str] = {start_method.name}
        queue: list[MethodDef] = [start_method]
        reads: set[str] = set()
        while queue:
            cur = queue.pop()
            key = (cur.file, cur.line, cur.name)
            reads |= direct_reads.get(key, set())
            for callee in direct_callees.get(key, set()):
                if callee in visited or callee in order_method_names or callee == "LogOrder":
                    continue
                targets = methods_by_name.get(callee)
                if targets:
                    visited.add(callee)
                    queue.extend(targets)
        return reads

    errors: list[str] = []
    seen_violations: set[tuple[str, str, str]] = set()
    for op, sites in sorted(writers.items()):
        rc = replay_cases.get(op)
        for w in sites:
            # Find exact MethodDef containing this writer site
            candidates = [
                md
                for md in methods_by_name.get(w.method, [])
                if md.file == w.file and md.line <= w.line
            ]
            if not candidates:
                continue
            md = max(candidates, key=lambda x: x.line)
            reads = collect_reads(md)
            for prop in sorted(reads):
                if prop in saved_props:
                    continue
                # Covered if ANOTHER replay op sets this property (e.g. `Pause` sets `Paused`)
                other_ops = prop_assigned_in_ops.get(prop, set()) - {op}
                if other_ops:
                    continue
                # Otherwise MUST be both recorded in this LogOrder AND restored in this op's replay case
                logged_in_order = bool(re.search(rf"\b{re.escape(prop)}\b", w.raw_args))
                restored_in_replay = rc is not None and op in prop_assigned_in_ops.get(prop, set())
                if not (logged_in_order and restored_in_replay):
                    key = (op, w.method, prop)
                    if key not in seen_violations:
                        seen_violations.add(key)
                        reason = (
                            "not recorded in LogOrder"
                            if not logged_in_order
                            else "recorded in LogOrder but not restored in SkirmishReplay"
                        )
                        errors.append(
                            f"Op {op!r} ({w.file}:{w.line}, {w.method}): reads mutable screen property {prop!r} ({reason})"
                        )
    return tuple(errors)


def _check_unsafe_replay_cases(replay_cases: dict[str, ReplayCase]) -> tuple[str, ...]:
    """Rule 4: replay cases must not crash via unguarded .First/.Single/.Last or Find(...)! on rejected orders."""
    errors: list[str] = []
    throwing_linq_re = re.compile(r"\.\s*(First|Single|Last)\s*\(")
    null_forgiving_find_re = re.compile(r"\bFind\s*\([^)]*\)\s*!")
    for op, rc in sorted(replay_cases.items()):
        eff = rc.effective_body
        for m in throwing_linq_re.finditer(eff):
            errors.append(
                f"Op {op!r} (SkirmishReplay.cs:{rc.line}): throwing LINQ call .{m.group(1)}(...) in replay (use {m.group(1)}OrDefault with null check)"
            )
        if null_forgiving_find_re.search(eff):
            errors.append(
                f"Op {op!r} (SkirmishReplay.cs:{rc.line}): null-forgiving Find(...)! in replay (use For(...) or null check)"
            )
    return tuple(errors)


def run_audit(repo: pathlib.Path = REPO) -> AuditResult:
    scripts_dir = repo / "scripts"
    methods = _extract_all_methods(scripts_dir)
    methods_by_name: dict[str, list[MethodDef]] = {}
    for m in methods:
        methods_by_name.setdefault(m.name, []).append(m)

    writers = extract_log_orders(methods)
    replay_cases = extract_replay_cases(scripts_dir, methods)
    missing = tuple(sorted(set(writers) - set(replay_cases)))
    sig_errors = _check_signature_and_order(writers, replay_cases, methods_by_name)
    prop_errors = _check_unlogged_screen_props(repo, methods, writers, replay_cases)
    unsafe_errors = _check_unsafe_replay_cases(replay_cases)

    return AuditResult(
        writers=writers,
        replay_cases=replay_cases,
        missing_executors=missing,
        signature_mismatches=sig_errors,
        unlogged_screen_props=prop_errors,
        unsafe_replay_cases=unsafe_errors,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G170 live audit of Skirmish order journal invariants.")
    parser.add_argument("--check", action="store_true", help="Verify all 4 order journal invariants.")
    parser.add_argument("--repo", type=pathlib.Path, default=REPO, help="Repository root to audit.")
    args = parser.parse_args(argv)

    res = run_audit(args.repo)
    if res.all_errors:
        for err in res.all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        f"OK: all 4 order journal invariants pass "
        f"({len(res.writers)} LogOrder ops, {len(res.replay_cases)} SkirmishReplay cases, 0 violations)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
