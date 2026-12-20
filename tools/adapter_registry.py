#!/usr/bin/env python3
"""Scan scripts/*.cs for adapters, stubs, and user-requested exceptions and build docs/adapter-registry.md.

Usage:
  python3 tools/adapter_registry.py          # print markdown report to stdout
  python3 tools/adapter_registry.py --write  # write docs/adapter-registry.md
"""

from __future__ import annotations

import argparse
import sys
import json
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
CONTINUATION_PATH = ROOT / "docs" / "continuation.md"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
REPORT_PATH = ROOT / "docs" / "adapter-registry.md"

KIND_TEMPORARY = "временный адаптер"
KIND_USER = "исключение пользователя"
NOT_DESCRIBED = "не описан"
NO_ANNOTATION = "нет"

# Keyword patterns required by G2
COMMENT_TRIGGER_RE = re.compile(
    r"\bADAPTER\b"
    r"|адаптер"
    r"|user-requested"
    r"|user\s+request"
    r"|user\s+decision"
    r"|exception\s+the\s+user"
    r"|по\s+просьбе\s+пользователя"
    r"|решение\s+пользователя"
    r"|\(user[,)]"
    r"|\bstub\b"
    r"|заглушк",
    re.IGNORECASE,
)

USER_EXCEPTION_RE = re.compile(
    r"user-requested"
    r"|user\s+request"
    r"|user\s+decision"
    r"|exception\s+the\s+user"
    r"|по\s+просьбе\s+пользователя"
    r"|решение\s+пользователя"
    r"|\(user[,)]"
    r"|\buser\s+\d{1,2}\.\d{1,2}\b",
    re.IGNORECASE,
)

CLASS_OR_MEMBER_DECL_RE = re.compile(
    r"\b(?:class|struct|interface|record)\s+\w*(?:FlowAdapters|WorkerRetryTick|Stub\w*)\b"
    r"|\b(?:bool|void)\s+(?:FlowAdapters|WorkerRetryTick)\b"
)

# Exclusions for comments that explicitly document Unicorn test harnesses or already-removed adapters
EXCLUDE_COMMENT_RE = re.compile(
    r"recorded\s+stubs?"
    r"|tools/verify_[\w]+\.py.*stub"
    r"|68BD\s+is\s+a\s+stub"
    r"|offsets\s+to\s+the\s+stubs"
    r"|empty\s+stub"
    r"|adapter\s+is\s+gone"
    r"|no\s+adapter\s+delivery\s+is\s+left"
    r"|former\s+adapter.*was\s+removed"
    r"|Replaces\s+the\s+adapters\s+of"
    r"|before:\s+a\s+(?:cell|counter|clamp).*adapter"
    r"|never\s+ran\s+in\s+any\s+test\s+mode"
    r"|the\s+previous\s+adapter\)\.",
    re.IGNORECASE,
)

MEMBER_DECL_RE = re.compile(
    r"^\s*(?:(?:public|private|internal|protected)\s+)(?:(?:static|sealed|partial|readonly|override|virtual|async|new|unsafe|extern|const)\s+)*"
    r"(?:(class|struct|interface|record|enum)\s+([A-Za-z_]\w*)"
    r"|(?:[A-Za-z_][\w<>,?\[\]\s\(\)\.]+?)\s+([A-Za-z_]\w*)\s*(?:\(|=>|\{|=\s|;))"
)

HEX_ADDR_RE = re.compile(r"\b(?:0x)?([0-9A-Fa-f]{4,5})h?\b")


@dataclass(frozen=True)
class ContinuationSection:
    heading: str
    line: int
    text: str


@dataclass(frozen=True)
class PartialAnnotation:
    ann_id: str
    section: str
    start: int
    end: int
    implementations: tuple[str, ...]
    summary: str


@dataclass(frozen=True)
class AdapterEntry:
    file_path: str
    line: int
    symbol: str
    summary: str
    continuation_section: str
    partial_annotations: tuple[str, ...]
    kind: str
    trigger: str

    @property
    def location(self) -> str:
        return f"{self.file_path}:{self.line}"


def parse_continuation_sections(path: Path = CONTINUATION_PATH) -> list[ContinuationSection]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    sections: list[ContinuationSection] = []
    cur_heading: str | None = None
    cur_line = 0
    cur_buf: list[str] = []
    for i, line in enumerate(lines, 1):
        if line.startswith("## ") or line.startswith("### "):
            if cur_heading is not None:
                sections.append(ContinuationSection(cur_heading, cur_line, "\n".join(cur_buf)))
            cur_heading = line.lstrip("#").strip()
            cur_line = i
            cur_buf = [line]
        elif cur_heading is not None:
            cur_buf.append(line)
    if cur_heading is not None:
        sections.append(ContinuationSection(cur_heading, cur_line, "\n".join(cur_buf)))
    return sections


def load_partial_annotations(path: Path = ANNOTATIONS_PATH) -> list[PartialAnnotation]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[PartialAnnotation] = []
    for r in data.get("regions", []):
        if r.get("status") != "partial":
            continue
        impl = tuple(r.get("implementation") or [])
        out.append(
            PartialAnnotation(
                ann_id=str(r["id"]),
                section=str(r.get("binary_section", "")),
                start=int(r.get("start", 0)),
                end=int(r.get("end", 0)),
                implementations=impl,
                summary=str(r.get("summary", "")) + " " + str(r.get("limitations", "")),
            )
        )
    return out


def _strip_xml_tags(text: str) -> str:
    text = re.sub(r"<see\s+cref=\"([^\"]+)\"\s*/>", r"`\1`", text)
    text = re.sub(r"<c>([^<]+)</c>", r"`\1`", text)
    text = re.sub(r"</?(?:summary|remarks|param|returns)[^>]*>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _extract_comment(line: str) -> str:
    # Avoid matching // inside string literals by scanning simple quotes
    in_str = False
    esc = False
    for i in range(len(line)):
        ch = line[i]
        if esc:
            esc = False
            continue
        if ch == "\\" and in_str:
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str and ch == "/" and i + 1 < len(line):
            if line[i + 1] == "/":
                return line[i:]
            if line[i + 1] == "*":
                end = line.find("*/", i + 2)
                return line[i : end + 2] if end >= 0 else line[i:]
    return ""


def _decl_name(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or stripped.startswith(("//", "/*", "*", "[", "return ", "if ", "else", "for ", "foreach ", "while ", "switch ", "case ", "throw ", "var ", "using ", "namespace ")):
        return None
    m = MEMBER_DECL_RE.match(line)
    if not m:
        return None
    return m.group(2) or m.group(3)


def _find_symbol(lines: list[str], idx0: int, is_xml_doc: bool) -> str:
    """Return the enclosing or documented C# symbol name for 0-based line index idx0."""
    # Check current line first (for class/member declarations or field initializers with inline comments)
    code_part = lines[idx0]
    comm = _extract_comment(code_part)
    if comm:
        code_part = code_part[: code_part.index(comm)]
    name_here = _decl_name(code_part)
    if name_here:
        return name_here

    if is_xml_doc:
        # Walk forward past remaining /// lines and attributes to the documented declaration
        j = idx0 + 1
        while j < len(lines):
            s = lines[j].strip()
            if s.startswith("///") or s.startswith("[") or not s:
                j += 1
                continue
            nm = _decl_name(lines[j])
            if nm:
                return nm
            break

    # Otherwise scan backwards tracking brace depth to find enclosing method/property/class
    depth = 0
    for j in range(idx0 - 1, -1, -1):
        code = lines[j]
        c = _extract_comment(code)
        if c:
            code = code[: code.index(c)]
        depth += code.count("}") - code.count("{")
        if depth <= 0:
            nm = _decl_name(code)
            if nm and nm not in ("get", "set"):
                return nm
    return "<file>"


# Curated search tokens for matching adapters against docs/continuation.md sections
SYMBOL_TO_CONTINUATION_TOKENS: dict[str, tuple[str, ...]] = {
    "FlowAdapters": ("FlowAdapters",),
    "FlowDefault": ("FlowAdapters",),
    "WorkerRetryTick": ("FlowAdapters", "WorkerRetryTick"),
    "WorkerJob": ("FlowAdapters",),
    "PlayerStartBoost": ("PlayerStartBoost", "x20 / x10"),
    "AiStartBoost": ("AiStartBoost", "x20 / x10"),
    "Restart": ("PlayerStartBoost", "x20 / x10"),
    "RivalSlot": ("RivalShiftX", "CreateRival"),
    "CreateRival": ("CreateRival", "RivalShiftX"),
    "TestMode": ("TestMode", "test-mode"),
    "StartBuildingScripts": ("StartBuildingScripts",),
    "TickBuildings": ("TickBuildings",),
    "ConstructionScriptKind": ("TickBuildings", "StepConstructionScript"),
    "QueueRecruit": ("QueueRecruit",),
    "QueueMilitia": ("QueueMilitia",),
    "ScriptLed": ("ScriptLed",),
    "EnemyFields": ("EnemyFields",),
    "ReleaseRecruit": ("ReleaseRecruit", "ClearExit"),
    "ExitPlace": ("ExitPlace", "AC63"),
    "ExecuteAiCommands": ("ExecuteAiCommands",),
    "EnemyWorkerCommand": ("EnemyWorkerCommand",),
    "EnemyConstruct": ("EnemyConstruct",),
    "ArmyFill": ("ArmyFill",),
    "Demolish": ("Demolish", "Skirmish.Demolish"),
    "StubObjectScriptWorld": ("StubObjectScriptWorld",),
    "ExplosionWorld": ("OriginalObjectScripts.Explosion", "A6C/AB4"),
    "InitializeHorde": ("InitializeHorde", "орда воюет со всеми"),
    "_showFog": ("9F38", "туман"),
    "ObjectPool": ("9A8E",),
    "Place": ("9A8E",),
    "ReceiveFromMap": ("ReceiveFromMap", "Адаптер порядка"),
    "TickSwitches": ("TickSwitches", "Адаптер порядка"),
    "InitializeScenery": ("дракон", "2Bh", "7C63"),
    "IsFaunaSlot": ("слот 7", "зверей"),
    "StepAdmission": ("резервирование клетки", "7C63"),
    "OriginalWalkEnd": ("на такт раньше", "7FA7"),
    "WalkStep": ("7FA7", "OriginalUnitWalk"),
    "SkirmishRoute": ("route pool", "маршрут"),
    "SkirmishRockfall": ("Камень обвала", "189", "9727"),
    "RockfallWorld": ("RockfallWorld", "189"),
    "InitializeBirds": ("генератор птиц", "птиц"),
    "SkirmishBirds": ("генератор птиц", "птиц"),
    "SkirmishEffects": ("пул эффектов", "SkirmishEffects"),
    "OriginalAiSquads": ("ArmyFill", "осадные машины"),
    "Skirmish": ("список долга адаптеров",),
}


def find_continuation_section(
    file_path: str,
    symbol: str,
    summary: str,
    sections: list[ContinuationSection],
) -> str:
    if not sections:
        return NOT_DESCRIBED

    # Prefer the main "Правило 100 % и список долга адаптеров" and specific sections
    def _preferred_order(secs: list[ContinuationSection]) -> list[ContinuationSection]:
        primary = [s for s in secs if "список долга адаптеров" in s.heading or "Стартовые ресурсы" in s.heading]
        rest = [s for s in secs if s not in primary]
        return primary + rest

    ordered = _preferred_order(sections)

    # 1. Exact symbol match in section text (for distinctive symbols, length >= 6)
    if len(symbol) >= 6 and symbol not in ("Skirmish", "Update", "Restart", "Place", "Render"):
        for sec in ordered:
            if symbol in sec.text:
                return f"{sec.heading} (L{sec.line})"

    # 2. Curated token match
    tokens = list(SYMBOL_TO_CONTINUATION_TOKENS.get(symbol, ()))
    # Also check specific keywords from the comment itself
    lower_sum = summary.lower()
    if "playerstartboost" in lower_sum or "multipliers of the starting" in lower_sum or "20×" in summary:
        tokens = ["PlayerStartBoost", "x20 / x10"] + tokens
    if "9f38" in lower_sum or "fog" in lower_sum:
        tokens = ["9F38"] + tokens
    if "9a8e" in lower_sum:
        tokens = ["9A8E"] + tokens
    if "flowadapters" in lower_sum or "docs/flow.md" in lower_sum or "workerretrytick" in lower_sum:
        tokens = ["FlowAdapters"] + tokens
    if "rivalshiftx" in lower_sum or "observation adapter" in lower_sum or "createrival" in lower_sum:
        tokens = ["CreateRival", "RivalShiftX"] + tokens
    if "dragon" in lower_sum and "2bh" in lower_sum:
        tokens = ["дракон (ARMY__03 27", "дракон"] + tokens
    if "startbuildingscripts" in lower_sum:
        tokens = ["StartBuildingScripts"] + tokens
    if "tickbuildings" in lower_sum:
        tokens = ["TickBuildings"] + tokens
    if "queuemilitia" in lower_sum or "queuerecruit" in lower_sum or "62ef" in lower_sum:
        tokens = ["QueueRecruit", "QueueMilitia"] + tokens
    if "enemyfields" in lower_sum:
        tokens = ["EnemyFields"] + tokens
    if "clearexit" in lower_sum or "nearbyexitcell" in lower_sum:
        tokens = ["NearbyExitCell", "ClearExit"] + tokens
    if "cell reservations" in lower_sum:
        tokens = ["резервирование клетки", "ExitPlace"] + tokens
    if "replantimer" in lower_sum:
        tokens = ["ReplanTimer"] + tokens
    if "siege engines" in lower_sum:
        tokens = ["ArmyFill", "осадные машины"] + tokens
    if "order: they run after the items on the ground" in lower_sum:
        tokens = ["Адаптер порядка"] + tokens
    if "demolish" in lower_sum or "+14 = 5" in lower_sum:
        tokens = ["Skirmish.Demolish"] + tokens
    if "horde is hostile" in lower_sum:
        tokens = ["орда воюет со всеми"] + tokens
    if "rockfall" in lower_sum and ("fs:19" in lower_sum or "189" in lower_sum):
        tokens = ["ловушка обвала камней", "камень обвала"] + tokens
    if "bird" in lower_sum and ("15f" in lower_sum or "wander" in lower_sum or "generator" in lower_sum):
        tokens = ["генератор птиц"] + tokens
    if "69fe" in lower_sum:
        tokens = ["69FE"] + tokens
    if "ore job" in lower_sum or "skirmishmining" in file_path.lower():
        tokens = ["EnemyWorkerCommand", "шахт"] + tokens
    if "use of items" in lower_sum or "inventory window" in lower_sum:
        tokens = ["окно инвентаря", "OriginalInventoryWindow"] + tokens
    if "other objects are not made" in lower_sum:
        tokens = ["12546/A758", "Предметы"] + tokens

    for tok in tokens:
        for sec in ordered:
            if tok.lower() in sec.text.lower():
                return f"{sec.heading} (L{sec.line})"

    return NOT_DESCRIBED


def find_partial_annotations(
    file_path: str,
    summary: str,
    partials: list[PartialAnnotation],
) -> tuple[str, ...]:
    matched: list[str] = []
    # 1. Direct implementation file match
    for p in partials:
        if file_path in p.implementations:
            matched.append(p.ann_id)

    # 2. Hex address match inside partial LE:1 ranges (only if >= 0x100 to avoid noise)
    addrs: list[int] = []
    for m in HEX_ADDR_RE.finditer(summary):
        raw = m.group(1)
        if not any(c in "ABCDEFabcdef" for c in raw) and not m.group(0).startswith("0x") and not m.group(0).endswith("h"):
            continue
        val = int(raw, 16)
        if val >= 0x100:
            addrs.append(val)

    for p in partials:
        if p.ann_id in matched:
            continue
        for addr in addrs:
            if p.start <= addr < p.end and p.section == "LE:1":
                matched.append(p.ann_id)
                break

    return tuple(sorted(set(matched)))


def scan_scripts(
    scripts_dir: Path = SCRIPTS_DIR,
    root: Path = ROOT,
    continuation_path: Path = CONTINUATION_PATH,
    annotations_path: Path = ANNOTATIONS_PATH,
) -> list[AdapterEntry]:
    sections = parse_continuation_sections(continuation_path)
    partials = load_partial_annotations(annotations_path)
    entries: list[AdapterEntry] = []

    for path in sorted(scripts_dir.glob("*.cs")):
        rel = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            comm = _extract_comment(line)
            stripped = line.strip()

            # Group contiguous XML doc comments (///) into one block
            if stripped.startswith("///"):
                block_start = i
                block_lines = [stripped[3:].strip()]
                j = i + 1
                while j < len(lines) and lines[j].strip().startswith("///"):
                    block_lines.append(lines[j].strip()[3:].strip())
                    j += 1
                block_text = _strip_xml_tags(" ".join(block_lines))
                m_trig = COMMENT_TRIGGER_RE.search(block_text)
                if m_trig and not EXCLUDE_COMMENT_RE.search(block_text):
                    # Anchor line at the first line in the block matching the trigger
                    anchor = block_start
                    for k in range(block_start, j):
                        if COMMENT_TRIGGER_RE.search(lines[k]):
                            anchor = k
                            break
                    symbol = _find_symbol(lines, j - 1, is_xml_doc=True)
                    kind = KIND_USER if USER_EXCEPTION_RE.search(block_text) else KIND_TEMPORARY
                    cont = find_continuation_section(rel, symbol, block_text, sections)
                    ann_ids = find_partial_annotations(rel, block_text, partials)
                    entries.append(
                        AdapterEntry(
                            file_path=rel,
                            line=anchor + 1,
                            symbol=symbol,
                            summary=block_text,
                            continuation_section=cont,
                            partial_annotations=ann_ids,
                            kind=kind,
                            trigger=m_trig.group(0),
                        )
                    )
                i = j
                continue

            # Check declaration of FlowAdapters / WorkerRetryTick / Stub* classes
            m_decl = CLASS_OR_MEMBER_DECL_RE.search(line[: line.index(comm)] if comm else line)
            m_comm = COMMENT_TRIGGER_RE.search(comm) if comm else None

            if m_decl:
                symbol = _decl_name(line[: line.index(comm)] if comm else line) or m_decl.group(0).strip()
                text = _strip_xml_tags(comm.lstrip("/ ").strip()) if comm else f"объявление `{symbol}`"
                kind = (
                    KIND_USER
                    if symbol in ("FlowAdapters", "WorkerRetryTick") or USER_EXCEPTION_RE.search(text)
                    else KIND_TEMPORARY
                )
                cont = find_continuation_section(rel, symbol, text, sections)
                ann_ids = find_partial_annotations(rel, text, partials)
                entries.append(
                    AdapterEntry(
                        file_path=rel,
                        line=i + 1,
                        symbol=symbol,
                        summary=text,
                        continuation_section=cont,
                        partial_annotations=ann_ids,
                        kind=kind,
                        trigger=symbol,
                    )
                )
                i += 1
                continue

            if m_comm:
                clean_comm = comm.lstrip("/ ").strip()
                if not EXCLUDE_COMMENT_RE.search(clean_comm):
                    symbol = _find_symbol(lines, i, is_xml_doc=False)
                    kind = KIND_USER if USER_EXCEPTION_RE.search(clean_comm) else KIND_TEMPORARY
                    cont = find_continuation_section(rel, symbol, clean_comm, sections)
                    ann_ids = find_partial_annotations(rel, clean_comm, partials)
                    entries.append(
                        AdapterEntry(
                            file_path=rel,
                            line=i + 1,
                            symbol=symbol,
                            summary=clean_comm,
                            continuation_section=cont,
                            partial_annotations=ann_ids,
                            kind=kind,
                            trigger=m_comm.group(0),
                        )
                    )
            i += 1

    return entries


def _escape_md(text: str, limit: int = 160) -> str:
    clean = re.sub(r"\s+", " ", text).strip().replace("|", "\\|")
    if len(clean) > limit:
        clean = clean[: limit - 1].rstrip() + "…"
    return clean


def render_markdown(entries: list[AdapterEntry]) -> str:
    temp_count = sum(1 for e in entries if e.kind == KIND_TEMPORARY)
    user_count = sum(1 for e in entries if e.kind == KIND_USER)
    undescribed = [e for e in entries if e.continuation_section == NOT_DESCRIBED]
    no_ann = [e for e in entries if not e.partial_annotations]

    lines: list[str] = [
        "# Реестр адаптеров, заглушек и исключений пользователя (G2)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/adapter_registry.py --write`.",
        "",
        "## Итог",
        "",
        f"- Всего записей в `scripts/*.cs`: **{len(entries)}**",
        f"  - `{KIND_TEMPORARY}`: {temp_count}",
        f"  - `{KIND_USER}`: {user_count}",
        f"- Не описано в `docs/continuation.md` (`{NOT_DESCRIBED}`): **{len(undescribed)}**",
        f"- Без пометки `partial` в `data/reverse_engineering/annotations.json` (`{NO_ANNOTATION}`): **{len(no_ann)}**",
        "",
        "### Правила отбора (`tools/adapter_registry.py`)",
        "",
        "- В комментариях `scripts/*.cs` ищутся маркеры: `ADAPTER`/`adapter`, `адаптер`, `user-requested` / `user request` / `user decision` / `exception the user` / `(user,` / «по просьбе пользователя» / «решение пользователя», `stub`, «заглушка».",
        "- Дополнительно регистрируются объявления `FlowAdapters`, `WorkerRetryTick`, `StubActionWorld`, `StubObjectScriptWorld`.",
        "- Исключаются комментарии о записанных заглушках Unicorn-сверки (`recorded stub`, `tools/verify_*.py`), пустых слотах WRK (`empty stub`) и исторические пометки об уже удалённых адаптерах (`adapter is gone`, `former adapter ... was removed`, `no adapter delivery is left`, `Replaces the adapters of`).",
        "",
        "## Полный реестр",
        "",
        "| Файл:строка | Метод / символ | Суть (комментарий) | Раздел `docs/continuation.md` | Пометка `partial` в `annotations.json` | Вид |",
        "| --- | --- | --- | --- | --- | --- |",
    ]

    for e in entries:
        ann_str = ", ".join(f"`{a}`" for a in e.partial_annotations) if e.partial_annotations else NO_ANNOTATION
        lines.append(
            f"| `{e.location}` | `{e.symbol}` | {_escape_md(e.summary)} | "
            f"{_escape_md(e.continuation_section, 90)} | {ann_str} | {e.kind} |"
        )

    lines.extend(["", "## Не описаны в `docs/continuation.md`", ""])
    if undescribed:
        for e in undescribed:
            lines.append(f"- `{e.location}` (`{e.symbol}`, {e.kind}): {_escape_md(e.summary, 140)}")
    else:
        lines.append("Нет записей.")

    lines.extend(["", "## Без пометки `partial` в `annotations.json`", ""])
    if no_ann:
        for e in no_ann:
            lines.append(f"- `{e.location}` (`{e.symbol}`, {e.kind}): {_escape_md(e.summary, 140)}")
    else:
        lines.append("Нет записей.")

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build adapter registry from scripts/*.cs.")
    parser.add_argument("--write", action="store_true", help="Write report to docs/adapter-registry.md")
    parser.add_argument("--check", action="store_true", help="Verify docs/adapter-registry.md matches byte-for-byte")
    args = parser.parse_args()

    entries = scan_scripts(SCRIPTS_DIR, ROOT, CONTINUATION_PATH, ANNOTATIONS_PATH)
    report = render_markdown(entries)
    if args.check:
        actual = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.is_file() else ""
        if actual != report:
            print(f"OUT OF DATE: {REPORT_PATH.relative_to(ROOT)} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {REPORT_PATH.relative_to(ROOT)} is up to date ({len(entries)} entries)")
        return 0
    if args.write:
        REPORT_PATH.write_text(report, encoding="utf-8")
        print(f"Wrote {REPORT_PATH.relative_to(ROOT)} ({len(entries)} entries)")
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
