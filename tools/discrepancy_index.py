#!/usr/bin/env python3
"""Scan docs/*.md and scripts/*.cs comments for discrepancies, assumptions and unverified notes (G12)."""

from __future__ import annotations

import argparse
import sys
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
SCRIPTS_DIR = ROOT / "scripts"
DEFAULT_DOC = DOCS_DIR / "discrepancy-index.md"

EXCLUDED_DOCS = {
    "discrepancy-index.md",  # self
    "assembly-progress.md",  # auto-generated table repeating 'DF is assumed clear'
    "gemini-log.md",         # Gemini work log (always contains template 'Не подтверждено / допущения:')
    "gemini-tasks.md",       # Gemini task queue (contains G12 prompt keywords)
}

MARKER_RE = re.compile(
    r"(расхождени\w*|не\s+сверен\w*|допущени\w*|предположительн\w*|догадк\w*|"
    r"не\s+найден\w*|\bTODO\b|\bFIXME\b|\bassumed?\b|not\s+verified|unverified)",
    re.IGNORECASE,
)

# Closure cues in the same line or a later section of the same document
CLOSED_CUE_RE = re.compile(
    r"(исправлен\w*|устран\w*|снят\w*|закрыт\w*|убран\w*|совпал\w*|больше\s+не|"
    r"было\s+расхожден\w*|решен\w*|#\d{3,4}|\b(?:1[0-9]|20)\.12\b)",
    re.IGNORECASE,
)
PR_OR_DATE_RE = re.compile(r"(#\d{3,4}|\b\d{1,2}\.12\b)")
HEX_TOKEN_RE = re.compile(r"\b(?:0x)?([0-9A-F]{4,5})\b")

SUBSYSTEM_ORDER = (
    "бой",
    "маршрут",
    "рабочие",
    "ИИ",
    "кампания",
    "интерфейс",
    "звук",
    "прочее / движок",
)

SUBSYSTEM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("звук", re.compile(r"(звук|audio|sound|mixer|voice|music|sb16|adlib|1357|1422|stereo)", re.I)),
    ("интерфейс", re.compile(r"(интерфейс|hud|menu|widget|виджет|панел|экран|шрифт|font|mouse|мышь|cursor|курсор\s+приказ|pointer|tooltip|button|кнопк|окн)", re.I)),
    ("маршрут", re.compile(r"(маршрут|route|path|7fa7|73f5|802c|8120|70b0|admit|replan|шаг|footprint|occupancy|клетк)", re.I)),
    ("рабочие", re.compile(r"(рабоч|worker|шахт|mine|ore|руд|лес|timber|tree|лесопилк|carrier|носильщ|86b6|84aa|8659|ферм|стройк|building|казарм|завод|лаборатор)", re.I)),
    ("бой", re.compile(r"(бой|combat|атак|удар|стрел|arrow|взмах|swing|93ad|945c|damage|урон|hp|здоров|смерт|kill|снаряд|explosion|catapult|балист|дракон|маг|заклинан)", re.I)),
    ("ИИ", re.compile(r"(\bии\b|\bai\b|оракул|ai-oracle|1e53a|1f476|1f653|отряд|squad|соперник|rival|характер|дипломат|diplom)", re.I)),
    ("кампания", re.compile(r"(кампани|campaign|сценари|scenario|сохранен|save|roundtrip|episode|эпизод|мисси|mission|переход|transition|квест|quest|руфин|онис|ирвил|2d9e|fc63|fab4|3396|285e|dpmi|fs)", re.I)),
)


@dataclass(frozen=True)
class DiscrepancyHit:
    rel_path: str
    line_no: int
    heading: str
    marker: str
    subsystem: str
    snippet: str
    closed_candidate: bool
    closed_evidence: str


def classify_subsystem(rel_path: str, heading: str, text: str) -> str:
    haystack = f"{rel_path} {heading} {text}"
    for name, rx in SUBSYSTEM_PATTERNS:
        if rx.search(haystack):
            return name
    return "прочее / движок"


def clean_snippet(line: str, limit: int = 160) -> str:
    s = re.sub(r"\s+", " ", line.strip()).replace("|", "\\|")
    if len(s) > limit:
        return s[: limit - 1] + "…"
    return s


def scan_markdown_file(path: Path, root: Path = ROOT) -> list[DiscrepancyHit]:
    rel = path.relative_to(root).as_posix()
    lines = path.read_text(encoding="utf-8").splitlines()

    # Pre-index later sections with PR/date + closure cues for closed-candidate detection
    section_headings: list[tuple[int, str]] = []
    cur_heading = "(вступление)"
    line_headings: list[str] = []
    for idx, line in enumerate(lines, start=1):
        if re.match(r"^#{1,6}\s+", line):
            cur_heading = re.sub(r"^#{1,6}\s+", "", line).strip()
            section_headings.append((idx, cur_heading))
        line_headings.append(cur_heading)

    # Map hex tokens / PR cues appearing in later lines
    later_closed_lines: list[tuple[int, str, str, set[str]]] = []
    for idx, line in enumerate(lines, start=1):
        if PR_OR_DATE_RE.search(line) and CLOSED_CUE_RE.search(line):
            toks = set(HEX_TOKEN_RE.findall(line.upper()))
            later_closed_lines.append((idx, line_headings[idx - 1], line, toks))

    hits: list[DiscrepancyHit] = []
    in_fence = False
    for idx, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = MARKER_RE.search(line)
        if not m:
            continue
        heading = line_headings[idx - 1]
        marker = m.group(1)
        subsystem = classify_subsystem(rel, heading, line)

        # Check if closed on the same line (historical note with PR/date + closure cue)
        closed = False
        evidence = ""
        if PR_OR_DATE_RE.search(line) and re.search(r"(исправлен\w*|устран\w*|снят\w*|закрыт\w*|убран\w*|совпал\w*|больше\s+не)", line, re.I):
            closed = True
            pr_m = PR_OR_DATE_RE.search(line)
            evidence = f"закрыто в той же строке ({pr_m.group(1)})" if pr_m else "закрыто в тексте"
        else:
            # Check if a later section in the same file closes a referenced hex address/token with PR/date
            my_toks = {t for t in HEX_TOKEN_RE.findall(line.upper()) if t not in {"2026", "0000", "FFFF"}}
            if my_toks:
                for l_idx, l_head, _l_text, l_toks in later_closed_lines:
                    if l_idx > idx and l_head != heading:
                        common = sorted(my_toks & l_toks)
                        if common:
                            closed = True
                            evidence = f"строка {l_idx} («{l_head[:40]}», {', '.join(common[:2])})"
                            break

        hits.append(
            DiscrepancyHit(
                rel_path=rel,
                line_no=idx,
                heading=heading,
                marker=marker,
                subsystem=subsystem,
                snippet=clean_snippet(line),
                closed_candidate=closed,
                closed_evidence=evidence,
            )
        )
    return hits


def scan_cs_comments(path: Path, root: Path = ROOT) -> list[DiscrepancyHit]:
    rel = path.relative_to(root).as_posix()
    lines = path.read_text(encoding="utf-8").splitlines()
    hits: list[DiscrepancyHit] = []
    cur_scope = path.stem
    scope_re = re.compile(r"\b(?:class|struct|interface|void|bool|int|uint|byte|string|enum)\s+([A-Z][A-Za-z0-9_]*)\b")

    for idx, line in enumerate(lines, start=1):
        sm = scope_re.search(line)
        if sm and not line.strip().startswith("//"):
            cur_scope = sm.group(1)
        if "//" not in line:
            continue
        comment = line.split("//", 1)[1]
        m = MARKER_RE.search(comment)
        if not m:
            continue
        subsystem = classify_subsystem(rel, cur_scope, comment)
        hits.append(
            DiscrepancyHit(
                rel_path=rel,
                line_no=idx,
                heading=cur_scope,
                marker=m.group(1),
                subsystem=subsystem,
                snippet=clean_snippet(comment),
                closed_candidate=False,
                closed_evidence="",
            )
        )
    return hits


def scan_repo(docs_dir: Path = DOCS_DIR, scripts_dir: Path = SCRIPTS_DIR, root: Path = ROOT) -> tuple[list[DiscrepancyHit], int]:
    hits: list[DiscrepancyHit] = []
    skipped_boilerplate = 0
    if docs_dir.is_dir():
        for p in sorted(docs_dir.glob("*.md")):
            if p.name in EXCLUDED_DOCS:
                if p.name == "assembly-progress.md":
                    skipped_boilerplate = sum(
                        1 for ln in p.read_text(encoding="utf-8").splitlines() if MARKER_RE.search(ln)
                    )
                continue
            hits.extend(scan_markdown_file(p, root=root))
    if scripts_dir.is_dir():
        for p in sorted(scripts_dir.glob("*.cs")):
            hits.extend(scan_cs_comments(p, root=root))
    return hits, skipped_boilerplate


def render_markdown(hits: list[DiscrepancyHit], skipped_boilerplate: int = 0) -> str:
    by_sub: dict[str, list[DiscrepancyHit]] = defaultdict(list)
    for h in hits:
        by_sub[h.subsystem].append(h)

    closed_hits = [h for h in hits if h.closed_candidate]
    cs_hits = [h for h in hits if h.rel_path.startswith("scripts/")]
    doc_hits = [h for h in hits if h.rel_path.startswith("docs/")]

    lines: list[str] = [
        "# G12. Свод расхождений, допущений и неподтверждённых мест (`docs/` и `scripts/`)",
        "",
        "Отчёт сгенерирован автоматически инструментом [discrepancy_index.py](../tools/discrepancy_index.py). "
        "Чужие документы не изменялись; `docs/discrepancy-index.md` (сам отчёт) и автогенерируемая таблица "
        "`docs/assembly-progress.md` (где повторяется шаблонная фраза `DF is assumed clear`, "
        f"{skipped_boilerplate} совпадений) исключены из основного списка.",
        "",
        "## 1. Сводка по подсистемам",
        "",
        f"- Всего найдено записей: **{len(hits)}** (`docs/*.md`: **{len(doc_hits)}**, комментарии `scripts/*.cs`: **{len(cs_hits)}**).",
        f"- Кандидатов на удаление (выглядят закрытыми по ссылке на PR/дату в том же документе): **{len(closed_hits)}**.",
        "",
        "| Подсистема | Всего записей | Кандидатов на удаление |",
        "|---|---:|---:|",
    ]

    for sub in SUBSYSTEM_ORDER:
        items = by_sub.get(sub, [])
        c_cnt = sum(1 for x in items if x.closed_candidate)
        lines.append(f"| {sub} | {len(items)} | {c_cnt} |")

    lines.extend([
        "",
        "## 2. Кандидаты на удаление (выглядят закрытыми более поздним разделом / PR)",
        "",
        "| Файл:строка | Подсистема | Раздел | Маркер | Признак закрытия | Контекст |",
        "|---|---|---|---|---|---|",
    ])

    for h in closed_hits:
        lines.append(
            f"| `{h.rel_path}:{h.line_no}` | {h.subsystem} | {clean_snippet(h.heading, 45)} | "
            f"`{h.marker}` | {clean_snippet(h.closed_evidence, 55)} | {h.snippet} |"
        )

    lines.extend([
        "",
        "## 3. Комментарии в `scripts/*.cs`",
        "",
        "| Файл:строка | Подсистема | Символ | Маркер | Контекст |",
        "|---|---|---|---|---|",
    ])

    if cs_hits:
        for h in cs_hits:
            lines.append(f"| `{h.rel_path}:{h.line_no}` | {h.subsystem} | `{h.heading}` | `{h.marker}` | {h.snippet} |")
    else:
        lines.append("| — | — | — | — | Совпадений нет |")

    lines.extend([
        "",
        "## 4. Все записи по подсистемам",
        "",
    ])

    for sub in SUBSYSTEM_ORDER:
        items = by_sub.get(sub, [])
        lines.append(f"### {sub} ({len(items)})")
        lines.append("")
        if not items:
            lines.append("Записей нет.")
            lines.append("")
            continue
        lines.append("| Файл:строка | Раздел | Маркер | Статус | Контекст |")
        lines.append("|---|---|---|---|---|")
        for h in items:
            st = "кандидат на удаление" if h.closed_candidate else "открыто / заметка"
            lines.append(
                f"| `{h.rel_path}:{h.line_no}` | {clean_snippet(h.heading, 45)} | `{h.marker}` | {st} | {h.snippet} |"
            )
        lines.append("")

    lines.extend([
        "## 5. Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/discrepancy_index.py --write",
        "python3 -m unittest tests/test_discrepancy_index.py -v",
        "```",
        "",
    ])

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true", help="Verify --output matches byte-for-byte")
    args = parser.parse_args()

    hits, skipped = scan_repo(DOCS_DIR, SCRIPTS_DIR, ROOT)
    md = render_markdown(hits, skipped)
    if args.check:
        actual = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if actual != md:
            print(f"OUT OF DATE: {args.output} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {args.output} is up to date ({len(hits)} discrepancies/assumptions)")
        return 0
    if args.write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
        print(f"Wrote {args.output} ({len(hits)} discrepancies/assumptions, {sum(1 for h in hits if h.closed_candidate)} closed candidates)")
    else:
        print(f"Found {len(hits)} discrepancies/assumptions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
