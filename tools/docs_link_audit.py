#!/usr/bin/env python3
"""Cross-check docs/*.md links, heading anchors, scripts/tools/tests mentions, and TestRunner modes (G7).

Usage:
  python3 tools/docs_link_audit.py          # print markdown summary report to stdout
  python3 tools/docs_link_audit.py --json   # print JSON findings
"""

from __future__ import annotations

import argparse
import sys
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
TEST_RUNNER_PATH = ROOT / "tests" / "TestRunner.cs"

# Markdown link [text](target) - skip image links? Checking images too is useful if local.
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
CODE_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_./\\-])((?:scripts|tools|tests)/[A-Za-z0-9_./-]+\.(?:cs|py|json|tscn|md|sh|txt))\b"
)
TEST_RUNNER_MODE_RE = re.compile(r"TestRunner\.tscn\s+--\s+([A-Za-z0-9][A-Za-z0-9_-]*)")
GODOT_PROSE_MODE_RE = re.compile(r"режим[а-я]*\s+Godot\s+`?([a-z0-9][a-z0-9_-]*)`?", re.IGNORECASE)
TEST_RUNNER_CASE_RE = re.compile(r'\bcase\s+"([^"]+)"\s*:')

EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "ftp://", "file://")
PLACEHOLDER_TOKENS = ("*", "…", "...", "<", ">", "{", "}", "$", "NN", "foo", "bar", "example", "your_")


@dataclass(frozen=True)
class DocIssue:
    kind: str  # broken_link | broken_anchor | missing_code_ref | unknown_runner_mode
    doc_path: str
    line: int
    target: str
    detail: str


@dataclass
class AuditStats:
    docs_checked: int = 0
    links_checked: int = 0
    anchors_checked: int = 0
    code_refs_checked: int = 0
    modes_checked: int = 0


def github_slug(heading: str) -> str:
    """Compute GitHub-style markdown heading anchor slug (preserving Unicode letters/digits)."""
    # Strip inline markdown formatting like `code`, **bold**, [text](url)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
    text = text.replace("`", "").replace("*", "").replace("_", "_")
    text = text.strip().lower()
    out: list[str] = []
    for ch in text:
        if ch in (" ", "-"):
            out.append("-")
        else:
            cat = unicodedata.category(ch)
            if cat[0] in ("L", "N") or ch == "_":
                out.append(ch)
    return "".join(out)


def extract_heading_anchors(md_text: str) -> set[str]:
    anchors: set[str] = set()
    counts: dict[str, int] = defaultdict(int)
    in_fence = False
    for line in md_text.splitlines():
        s = line.strip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEADING_RE.match(line)
        if not m:
            continue
        base = github_slug(m.group(2))
        if not base:
            continue
        n = counts[base]
        counts[base] += 1
        anchors.add(base if n == 0 else f"{base}-{n}")
    return anchors


def extract_test_runner_modes(test_runner_path: Path = TEST_RUNNER_PATH) -> set[str]:
    if not test_runner_path.is_file():
        return set()
    text = test_runner_path.read_text(encoding="utf-8", errors="replace")
    return set(TEST_RUNNER_CASE_RE.findall(text))


def _is_placeholder_path(path_str: str) -> bool:
    if any(tok in path_str for tok in PLACEHOLDER_TOKENS):
        return True
    name = Path(path_str).name
    if name in ("file.cs", "file.py", "test.py", "script.py", "Foo.cs", "Missing.cs", "Sample.cs", "Demo.cs"):
        return True
    return False


def audit_docs_with_stats(
    docs_dir: Path = DOCS_DIR,
    root: Path = ROOT,
    test_runner_path: Path = TEST_RUNNER_PATH,
    doc_files: list[Path] | None = None,
) -> tuple[list[DocIssue], AuditStats]:
    root_res = root.resolve()
    modes = extract_test_runner_modes(test_runner_path)
    anchor_cache: dict[Path, set[str]] = {}
    stats = AuditStats()

    def anchors_of(p: Path) -> set[str]:
        res = p.resolve()
        if res not in anchor_cache:
            anchor_cache[res] = extract_heading_anchors(res.read_text(encoding="utf-8", errors="replace"))
        return anchor_cache[res]

    targets = sorted(doc_files) if doc_files is not None else sorted(docs_dir.glob("*.md"))
    stats.docs_checked = len(targets)
    issues: list[DocIssue] = []

    for doc in targets:
        rel_doc = doc.relative_to(root).as_posix()
        lines = doc.read_text(encoding="utf-8", errors="replace").splitlines()
        in_fence = False

        for lineno, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue

            # TestRunner modes can appear inside or outside fenced code blocks
            for rx in (TEST_RUNNER_MODE_RE, GODOT_PROSE_MODE_RE):
                for m_mode in rx.finditer(line):
                    mode = m_mode.group(1)
                    if mode.startswith("-"):
                        continue
                    stats.modes_checked += 1
                    if modes and mode not in modes:
                        issues.append(
                            DocIssue(
                                kind="unknown_runner_mode",
                                doc_path=rel_doc,
                                line=lineno,
                                target=mode,
                                detail=f"режим `{mode}` отсутствует среди `case` в `{test_runner_path.relative_to(root).as_posix()}`",
                            )
                        )

            if in_fence:
                continue

            # Strip inline code spans when scanning markdown links to avoid matching regex/code examples
            line_no_code = re.sub(r"`[^`]*`", "", line)
            for m_link in MD_LINK_RE.finditer(line_no_code):
                raw_target = m_link.group(1).strip()
                if not raw_target or raw_target.startswith(EXTERNAL_PREFIXES):
                    continue
                if raw_target.startswith("<") and raw_target.endswith(">"):
                    raw_target = raw_target[1:-1]
                path_part, _, frag = raw_target.partition("#")
                frag = unquote(frag)
                path_part = unquote(path_part)
                stats.links_checked += 1

                if not path_part:
                    target_file = doc
                else:
                    target_file = (doc.parent / path_part).resolve()
                    if not target_file.is_relative_to(root_res) or not target_file.exists():
                        issues.append(
                            DocIssue(
                                kind="broken_link",
                                doc_path=rel_doc,
                                line=lineno,
                                target=raw_target,
                                detail=f"файл не найден (относительно `{doc.parent.relative_to(root).as_posix()}`)",
                            )
                        )
                        continue

                if frag and target_file.is_file() and target_file.suffix.lower() == ".md":
                    stats.anchors_checked += 1
                    if frag.lower() not in anchors_of(target_file):
                        issues.append(
                            DocIssue(
                                kind="broken_anchor",
                                doc_path=rel_doc,
                                line=lineno,
                                target=raw_target,
                                detail=f"якорь `#{frag}` не найден в `{target_file.relative_to(root_res).as_posix()}`",
                            )
                        )

            # Check explicit mentions of scripts/..., tools/..., tests/...
            for m_path in CODE_PATH_RE.finditer(line):
                rel_ref = m_path.group(1)
                if _is_placeholder_path(rel_ref):
                    continue
                start_pos = m_path.start(1)
                if start_pos >= 3 and line[start_pos - 3 : start_pos] == "../":
                    continue
                if start_pos >= 5 and line[start_pos - 5 : start_pos] == "/tmp/":
                    continue
                stats.code_refs_checked += 1
                full = (root / rel_ref).resolve()
                if not full.is_relative_to(root_res) or not full.exists():
                    issues.append(
                        DocIssue(
                            kind="missing_code_ref",
                            doc_path=rel_doc,
                            line=lineno,
                            target=rel_ref,
                            detail="упомянутый файл не существует в репозитории",
                        )
                    )

    return issues, stats


def audit_docs(
    docs_dir: Path = DOCS_DIR,
    root: Path = ROOT,
    test_runner_path: Path = TEST_RUNNER_PATH,
    doc_files: list[Path] | None = None,
) -> list[DocIssue]:
    issues, _ = audit_docs_with_stats(docs_dir, root, test_runner_path, doc_files)
    return issues


def render_markdown(issues: list[DocIssue], stats: AuditStats, mode_count: int) -> str:
    by_kind: dict[str, list[DocIssue]] = defaultdict(list)
    for iss in issues:
        by_kind[iss.kind].append(iss)

    lines = [
        "# Перекрёстная проверка документации (G7)",
        "",
        f"- Проверено документов `docs/*.md`: **{stats.docs_checked}**",
        f"- Проверено локальных Markdown-ссылок: **{stats.links_checked}** (якорей заголовков: **{stats.anchors_checked}**)",
        f"- Проверено упоминаний `scripts/`/`tools/`/`tests/`: **{stats.code_refs_checked}**",
        f"- Проверено упоминаний режимов `TestRunner`: **{stats.modes_checked}** (всего `case` в `tests/TestRunner.cs`: **{mode_count}**)",
        f"- Всего замечаний: **{len(issues)}**",
        f"  - Битые файловые ссылки (`broken_link`): **{len(by_kind['broken_link'])}**",
        f"  - Битые якоря заголовков (`broken_anchor`): **{len(by_kind['broken_anchor'])}**",
        f"  - Несуществующие `scripts/`/`tools/`/`tests/` (`missing_code_ref`): **{len(by_kind['missing_code_ref'])}**",
        f"  - Неизвестные режимы `TestRunner` (`unknown_runner_mode`): **{len(by_kind['unknown_runner_mode'])}**",
        "",
    ]

    titles = [
        ("broken_link", "Битые файловые ссылки"),
        ("broken_anchor", "Битые якоря заголовков"),
        ("missing_code_ref", "Упоминания несуществующих `scripts/` / `tools/` / `tests/`"),
        ("unknown_runner_mode", "Неизвестные режимы `TestRunner`"),
    ]
    for kind, title in titles:
        group = by_kind[kind]
        lines.append(f"## {title} ({len(group)})")
        lines.append("")
        if not group:
            lines.append("Нарушений нет.")
            lines.append("")
            continue
        lines.extend(["| Файл:строка | Цель | Пояснение |", "| --- | --- | --- |"])
        for iss in group:
            lines.append(f"| `{iss.doc_path}:{iss.line}` | `{iss.target}` | {iss.detail} |")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Cross-check links, code references, and TestRunner modes in docs/*.md.")
    parser.add_argument("--json", action="store_true", help="Print findings as JSON")
    parser.add_argument("--check", action="store_true", help="Exit 1 if any broken link or broken anchor exists")
    args = parser.parse_args()

    docs = sorted(DOCS_DIR.glob("*.md"))
    modes = extract_test_runner_modes(TEST_RUNNER_PATH)
    issues, stats = audit_docs_with_stats(DOCS_DIR, ROOT, TEST_RUNNER_PATH, doc_files=docs)
    if args.check:
        broken = [i for i in issues if i.kind in ("broken_link", "broken_anchor")]
        if broken:
            print(render_markdown(broken, stats, len(modes)), file=sys.stderr, end="")
            return 1
        print(f"OK: 0 broken links/anchors across {len(docs)} docs")
        return 0
    if args.json:
        print(json.dumps([asdict(i) for i in issues], ensure_ascii=False, indent=2))
    else:
        print(render_markdown(issues, stats, len(modes)), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
