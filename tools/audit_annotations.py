#!/usr/bin/env python3
"""Audit data/reverse_engineering/annotations.json integrity across 5 rules (G3).

Usage:
  python3 tools/audit_annotations.py          # print markdown report to stdout
  python3 tools/audit_annotations.py --write  # write docs/annotation-audit.md
"""

from __future__ import annotations

import argparse
import sys
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
TESTS_DIR = ROOT / "tests"
REPORT_PATH = ROOT / "docs" / "annotation-audit.md"

STATUSES = ("unreviewed", "partial", "verified", "ported")
NOT_WIRED_NEEDLE = "not wired into the skirmish"


@dataclass(frozen=True)
class MissingPathIssue:
    ann_id: str
    field: str
    path: str


@dataclass(frozen=True)
class PortedEvidenceIssue:
    ann_id: str
    module: str
    start: int
    end: int
    has_implementation: bool
    has_test_or_fixture: bool


@dataclass(frozen=True)
class UnusedFixtureIssue:
    fixture_path: str
    annotation_ids: tuple[str, ...]


@dataclass(frozen=True)
class StatusOverlapIssue:
    module: str
    start: int
    end: int
    id_a: str
    status_a: str
    id_b: str
    status_b: str

    @property
    def byte_count(self) -> int:
        return self.end - self.start

    @property
    def ported_lost_to_partial(self) -> int:
        if {self.status_a, self.status_b} == {"ported", "partial"}:
            return self.byte_count
        return 0


@dataclass(frozen=True)
class NotWiredCandidate:
    ann_id: str
    module: str
    start: int
    end: int
    status: str
    classification: str
    implementation: tuple[str, ...]
    limitations: str

    @property
    def byte_count(self) -> int:
        return self.end - self.start


@dataclass(frozen=True)
class AuditResult:
    total_regions: int
    missing_paths: tuple[MissingPathIssue, ...]
    ported_evidence_issues: tuple[PortedEvidenceIssue, ...]
    total_fixtures_in_evidence: int
    unused_fixtures: tuple[UnusedFixtureIssue, ...]
    status_overlaps: tuple[StatusOverlapIssue, ...]
    ported_bytes_lost_to_partial_by_module: dict[str, int]
    ported_bytes_lost_to_verified_by_module: dict[str, int]
    not_wired_candidates: tuple[NotWiredCandidate, ...]


def _collect_test_corpus(tests_dir: Path) -> str:
    if not tests_dir.exists():
        return ""
    parts: list[str] = []
    for ext in ("*.cs", "*.py"):
        for tp in sorted(tests_dir.rglob(ext)):
            parts.append(tp.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def _fixture_referenced(fixture_rel: str, test_corpus: str) -> bool:
    name = Path(fixture_rel).name
    stem = Path(fixture_rel).stem
    if name in test_corpus or f'"{stem}"' in test_corpus or f"'{stem}'" in test_corpus:
        return True
    for prefix in ("placement-", "block-"):
        if stem.startswith(prefix):
            sub = stem[len(prefix) :]
            if f'"{sub}"' in test_corpus or f"'{sub}'" in test_corpus:
                return True
    return False


def _compute_ported_downgrades(regions: list[dict]) -> tuple[dict[str, int], dict[str, int]]:
    """Compute exact deduplicated bytes where ported is downgraded to partial or verified (matching assembly_database.partition)."""
    by_mod: dict[str, list[dict]] = defaultdict(list)
    for r in regions:
        by_mod[r["module"]].append(r)

    lost_to_partial: dict[str, int] = {}
    lost_to_verified: dict[str, int] = {}

    for mod, rs in sorted(by_mod.items()):
        cuts: set[int] = set()
        for r in rs:
            cuts.add(int(r["start"]))
            cuts.add(int(r["end"]))
        pts = sorted(cuts)
        partial_loss = 0
        verified_loss = 0
        for lo, hi in zip(pts, pts[1:]):
            claims = [r for r in rs if int(r["start"]) <= lo and hi <= int(r["end"])]
            if not claims:
                continue
            statuses = {r["status"] for r in claims}
            if "ported" not in statuses:
                continue
            effective = min(statuses, key=STATUSES.index)
            if effective == "partial":
                partial_loss += hi - lo
            elif effective == "verified":
                verified_loss += hi - lo
        if partial_loss:
            lost_to_partial[mod] = partial_loss
        if verified_loss:
            lost_to_verified[mod] = verified_loss

    return lost_to_partial, lost_to_verified


def audit_regions(regions: list[dict], root: Path = ROOT, tests_dir: Path | None = None) -> AuditResult:
    if tests_dir is None:
        tests_dir = root / "tests"
    root_resolved = root.resolve()

    # Rule 1: paths in evidence and implementation exist
    missing_paths: list[MissingPathIssue] = []
    for r in regions:
        for field in ("evidence", "implementation"):
            for rel in r.get(field) or []:
                p = (root / rel).resolve()
                if not p.is_relative_to(root_resolved) or not p.is_file():
                    missing_paths.append(MissingPathIssue(r["id"], field, rel))

    # Rule 2: every ported code annotation has implementation and at least one fixture or test in evidence
    ported_issues: list[PortedEvidenceIssue] = []
    for r in regions:
        if r.get("status") == "ported" and r.get("classification") == "code":
            impl = r.get("implementation") or []
            ev = r.get("evidence") or []
            has_impl = len(impl) > 0
            has_test_or_fix = any(
                p.startswith("tests/fixtures/") or (p.startswith("tests/") and (p.endswith(".cs") or p.endswith(".py")))
                for p in ev
            )
            if not has_impl or not has_test_or_fix:
                ported_issues.append(
                    PortedEvidenceIssue(
                        ann_id=r["id"],
                        module=r["module"],
                        start=int(r["start"]),
                        end=int(r["end"]),
                        has_implementation=has_impl,
                        has_test_or_fixture=has_test_or_fix,
                    )
                )

    # Rule 3: tests/fixtures/*.json from evidence are used by at least one test (C# or Python)
    fixtures_map: dict[str, list[str]] = defaultdict(list)
    for r in regions:
        for rel in r.get("evidence") or []:
            if rel.startswith("tests/fixtures/") and rel.endswith(".json"):
                fixtures_map[rel].append(r["id"])
    test_corpus = _collect_test_corpus(tests_dir)
    unused_fixtures: list[UnusedFixtureIssue] = []
    for fp, ann_ids in sorted(fixtures_map.items()):
        if not _fixture_referenced(fp, test_corpus):
            unused_fixtures.append(UnusedFixtureIssue(fp, tuple(sorted(set(ann_ids)))))

    # Rule 4: overlaps between annotations with different statuses
    by_mod: dict[str, list[dict]] = defaultdict(list)
    for r in regions:
        by_mod[r["module"]].append(r)
    overlaps: list[StatusOverlapIssue] = []
    for mod, rs in sorted(by_mod.items()):
        rs_s = sorted(rs, key=lambda x: (int(x["start"]), int(x["end"]), x["id"]))
        for i in range(len(rs_s)):
            a = rs_s[i]
            for j in range(i + 1, len(rs_s)):
                b = rs_s[j]
                if int(b["start"]) >= int(a["end"]):
                    break
                if a["status"] != b["status"]:
                    lo = max(int(a["start"]), int(b["start"]))
                    hi = min(int(a["end"]), int(b["end"]))
                    overlaps.append(
                        StatusOverlapIssue(
                            module=mod,
                            start=lo,
                            end=hi,
                            id_a=a["id"],
                            status_a=a["status"],
                            id_b=b["id"],
                            status_b=b["status"],
                        )
                    )
    lost_partial, lost_verified = _compute_ported_downgrades(regions)

    # Rule 5: limitations mentioning "not wired into the skirmish"
    not_wired: list[NotWiredCandidate] = []
    for r in regions:
        lim = str(r.get("limitations") or "")
        if NOT_WIRED_NEEDLE in lim.lower():
            not_wired.append(
                NotWiredCandidate(
                    ann_id=r["id"],
                    module=r["module"],
                    start=int(r["start"]),
                    end=int(r["end"]),
                    status=r["status"],
                    classification=r["classification"],
                    implementation=tuple(r.get("implementation") or []),
                    limitations=lim,
                )
            )
    not_wired.sort(key=lambda c: (-c.byte_count, c.module, c.start, c.ann_id))

    return AuditResult(
        total_regions=len(regions),
        missing_paths=tuple(missing_paths),
        ported_evidence_issues=tuple(ported_issues),
        total_fixtures_in_evidence=len(fixtures_map),
        unused_fixtures=tuple(unused_fixtures),
        status_overlaps=tuple(overlaps),
        ported_bytes_lost_to_partial_by_module=lost_partial,
        ported_bytes_lost_to_verified_by_module=lost_verified,
        not_wired_candidates=tuple(not_wired),
    )


def audit_file(
    annotations_path: Path = ANNOTATIONS_PATH,
    root: Path = ROOT,
    tests_dir: Path | None = None,
) -> AuditResult:
    data = json.loads(annotations_path.read_text(encoding="utf-8"))
    return audit_regions(data["regions"], root=root, tests_dir=tests_dir)


def _esc(text: str, limit: int = 140) -> str:
    s = " ".join(text.split()).replace("|", "\\|")
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def render_markdown(res: AuditResult) -> str:
    total_lost_partial = sum(res.ported_bytes_lost_to_partial_by_module.values())
    total_lost_verified = sum(res.ported_bytes_lost_to_verified_by_module.values())
    total_not_wired_bytes = sum(c.byte_count for c in res.not_wired_candidates)

    lines: list[str] = [
        "# Аудит целостности пометок покрытия (G3)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/audit_annotations.py --write`.",
        "Источник: `data/reverse_engineering/annotations.json` (правило объединения статусов — `tools/assembly_database.py:29`, минимум по шкале `unreviewed < partial < verified < ported`).",
        "",
        "## Итог",
        "",
        f"- Всего пометок в `annotations.json`: **{res.total_regions}**",
        f"- **Правило 1** (несуществующие пути в `evidence` / `implementation`): **{len(res.missing_paths)}**",
        f"- **Правило 2** (`ported`-код без `implementation` или без теста/фикстуры в `evidence`): **{len(res.ported_evidence_issues)}**",
        f"- **Правило 3** (фикстуры `tests/fixtures/*.json` из `evidence`, не используемые ни одним тестом): **{len(res.unused_fixtures)}** из {res.total_fixtures_in_evidence}",
        f"- **Правило 4** (пересечения пометок с разными статусами): **{len(res.status_overlaps)} пар**",
        f"  - Потери `ported` из-за перекрытия `partial` (уникальные байты объединения): **{total_lost_partial} Б**"
        + (
            " ("
            + ", ".join(f"`{m}`: {b} Б" for m, b in sorted(res.ported_bytes_lost_to_partial_by_module.items()))
            + ")"
            if res.ported_bytes_lost_to_partial_by_module
            else ""
        ),
        f"  - Потери `ported` из-за перекрытия `verified` (уникальные байты объединения): **{total_lost_verified} Б**"
        + (
            " ("
            + ", ".join(f"`{m}`: {b} Б" for m, b in sorted(res.ported_bytes_lost_to_verified_by_module.items()))
            + ")"
            if res.ported_bytes_lost_to_verified_by_module
            else ""
        ),
        f"- **Правило 5** (кандидаты «not wired into the skirmish»): **{len(res.not_wired_candidates)} пометок**, суммарно **{total_not_wired_bytes} Б**",
        "",
        "## Правило 1: пути в `evidence` и `implementation`",
        "",
    ]
    if not res.missing_paths:
        lines.append("Нарушений нет: все пути существуют.")
    else:
        lines.extend(["| Пометка | Поле | Отсутствующий путь |", "| --- | --- | --- |"])
        for m in res.missing_paths:
            lines.append(f"| `{m.ann_id}` | `{m.field}` | `{m.path}` |")

    lines.extend(["", "## Правило 2: `ported`-код с `implementation` и тестом/фикстурой", ""])
    if not res.ported_evidence_issues:
        lines.append("Нарушений нет: у каждой `ported`-пометки кода указаны `implementation` и тест/фикстура в `evidence`.")
    else:
        lines.extend(["| Пометка | Модуль | Диапазон | `implementation` | Тест/фикстура |", "| --- | --- | --- | --- | --- |"])
        for p in res.ported_evidence_issues:
            lines.append(
                f"| `{p.ann_id}` | `{p.module}` | `0x{p.start:x}..0x{p.end:x}` | "
                f"{'да' if p.has_implementation else 'нет'} | {'да' if p.has_test_or_fixture else 'нет'} |"
            )

    lines.extend(["", "## Правило 3: неиспользуемые фикстуры `tests/fixtures/*.json`", ""])
    if not res.unused_fixtures:
        lines.append(f"Нарушений нет: все {res.total_fixtures_in_evidence} фикстур из `evidence` упоминаются в тестах `tests/`.")
    else:
        lines.extend(["| Фикстура | Пометки в `annotations.json` |", "| --- | --- |"])
        for u in res.unused_fixtures:
            ids = ", ".join(f"`{i}`" for i in u.annotation_ids)
            lines.append(f"| `{u.fixture_path}` | {ids} |")

    lines.extend(["", "## Правило 4: пересечения пометок с разными статусами", ""])
    if not res.status_overlaps:
        lines.append("Пересечений нет.")
    else:
        # Aggregate per partial annotation how many unique ported bytes it overlaps
        by_downgrader: dict[tuple[str, str, str], set[int]] = defaultdict(set)
        for o in res.status_overlaps:
            if o.ported_lost_to_partial:
                p_id = o.id_a if o.status_a == "partial" else o.id_b
                by_downgrader[(o.module, p_id, "partial")].update(range(o.start, o.end))
            elif {o.status_a, o.status_b} == {"ported", "verified"}:
                v_id = o.id_a if o.status_a == "verified" else o.id_b
                by_downgrader[(o.module, v_id, "verified")].update(range(o.start, o.end))

        lines.extend(
            [
                "### Сводка по пометкам, снижающим `ported`",
                "",
                "| Модуль | Пометка | Статус | Перекрытых байт `ported` |",
                "| --- | --- | --- | ---: |",
            ]
        )
        for (mod, pid, st), byte_set in sorted(by_downgrader.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            lines.append(f"| `{mod}` | `{pid}` | `{st}` | {len(byte_set)} |")

        lines.extend(
            [
                "",
                "### Все пары пересечений разных статусов",
                "",
                "| Модуль | Адрес пересечения | Байт | Пометка A | Пометка B | Потеря `ported` от `partial` |",
                "| --- | --- | ---: | --- | --- | ---: |",
            ]
        )
        for o in res.status_overlaps:
            lines.append(
                f"| `{o.module}` | `0x{o.start:x}..0x{o.end:x}` | {o.byte_count} | "
                f"`{o.id_a}` (`{o.status_a}`) | `{o.id_b}` (`{o.status_b}`) | {o.ported_lost_to_partial} |"
            )

    lines.extend(["", "## Правило 5: кандидаты на подключение (`not wired into the skirmish`)", ""])
    if not res.not_wired_candidates:
        lines.append("Пометок с `not wired into the skirmish` не найдено.")
    else:
        lines.extend(
            [
                "| Пометка | Модуль | Адрес | Байт | Статус | Реализация | Примечание (`limitations`) |",
                "| --- | --- | --- | ---: | --- | --- | --- |",
            ]
        )
        for c in res.not_wired_candidates:
            impl_str = ", ".join(f"`{x}`" for x in c.implementation) if c.implementation else "—"
            lines.append(
                f"| `{c.ann_id}` | `{c.module}` | `0x{c.start:x}..0x{c.end:x}` | {c.byte_count} | "
                f"`{c.status}` | {impl_str} | {_esc(c.limitations)} |"
            )

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit data/reverse_engineering/annotations.json integrity.")
    parser.add_argument("--write", action="store_true", help="Write report to docs/annotation-audit.md")
    parser.add_argument("--check", action="store_true", help="Verify docs/annotation-audit.md matches byte-for-byte")
    args = parser.parse_args()

    res = audit_file(ANNOTATIONS_PATH, ROOT, TESTS_DIR)
    report = render_markdown(res)
    if args.check:
        actual = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.is_file() else ""
        if actual != report:
            print(f"OUT OF DATE: {REPORT_PATH.relative_to(ROOT)} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {REPORT_PATH.relative_to(ROOT)} is up to date")
        return 0
    if args.write:
        REPORT_PATH.write_text(report, encoding="utf-8")
        print(f"Wrote {REPORT_PATH.relative_to(ROOT)}")
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
