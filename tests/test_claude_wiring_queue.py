"""G47 freshness tests for docs/claude-wiring-queue.md."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOC_PATH = REPO / "docs/claude-wiring-queue.md"

REQUIRED_SOURCES = [
    ("C103", "carrier-prologue.md"),
    ("C104", "leader-buildcheck.md"),
    ("C105", "order-capture.md"),
    ("C106", "capture-cursor.md"),
    ("C107", "phantom-appearance.md"),
    ("C108", "horde-ore-cycle.md"),
    ("C109", "partial-after21.md"),
    ("G36", "ai-research-registers.md"),
    ("G37", "sprite-anchor-audit.md"),
    ("G38", "army01-worker-audit.md"),
    ("G39", "player-group-selection.md"),
    ("G40", "wrk-wiring-candidates.md"),
    ("G41", "template-6a-snapshot-plan.md"),
    ("G42", "campaign-loader.md"),
    ("G43", "effect-pool-pure.md"),
    ("G44", "adapter-registry.md"),
    ("G45", "contact.md"),
    ("G46", "c78-le2.md"),
]


def validate_queue_doc(doc_text: str, repo: Path = REPO) -> list[str]:
    errors: list[str] = []
    if "## Что сделать Claude" not in doc_text:
        errors.append("Missing '## Что сделать Claude' section")

    # 1. Every C103-C109 and G36-G46 report must be referenced and exist with a Claude section
    for tag, filename in REQUIRED_SOURCES:
        if filename not in doc_text or tag not in doc_text:
            errors.append(f"Missing required source {tag} ({filename})")
        src_path = repo / "docs" / filename
        if not src_path.is_file():
            errors.append(f"Source report missing on disk: docs/{filename}")
        else:
            src_txt = src_path.read_text(encoding="utf-8")
            if "Что сделать Claude" not in src_txt:
                errors.append(f"Source report has no 'Что сделать Claude' section: docs/{filename}")

    # 2. Every markdown link inside docs/claude-wiring-queue.md must resolve to an existing file
    for label, target in re.findall(r"\[([^\]]+)\]\(([^)#]+)(?:#[^)]*)?\)", doc_text):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (repo / "docs" / target).resolve()
        if not resolved.exists():
            errors.append(f"Broken link [{label}]({target})")

    return errors


class ClaudeWiringQueueTests(unittest.TestCase):
    def test_queue_references_all_18_reports_and_existing_files(self) -> None:
        doc_text = DOC_PATH.read_text(encoding="utf-8")
        errors = validate_queue_doc(doc_text, REPO)
        self.assertEqual(errors, [], "\n".join(errors))

    def test_sabotage_missing_source_or_broken_link_is_detected(self) -> None:
        doc_text = DOC_PATH.read_text(encoding="utf-8")

        sab1 = doc_text.replace("carrier-prologue.md", "nonexistent-c103.md")
        errs1 = validate_queue_doc(sab1, REPO)
        self.assertTrue(any("C103" in e for e in errs1), errs1)

        sab2 = doc_text + "\n[bad](../scripts/DoesNotExist.cs)\n"
        errs2 = validate_queue_doc(sab2, REPO)
        self.assertTrue(any("DoesNotExist.cs" in e for e in errs2), errs2)


if __name__ == "__main__":
    unittest.main()
