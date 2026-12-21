import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import adapter_registry as ar


class AdapterRegistryTests(unittest.TestCase):
    def test_report_is_up_to_date(self) -> None:
        import re

        entries = ar.scan_scripts(ar.SCRIPTS_DIR, ROOT, ar.CONTINUATION_PATH, ar.ANNOTATIONS_PATH)
        self.assertGreater(len(entries), 0)
        rendered = ar.render_markdown(entries)
        self.assertIn("FlowAdapters", rendered)
        actual = ar.REPORT_PATH.read_text(encoding="utf-8")
        # Substantive check without line numbers or volatile counts
        # (exact byte-for-byte check lives in `tools/adapter_registry.py --check`):
        # extract (file, symbol) pairs from committed registry table rows, ignoring :LINE.
        registered_pairs = set(
            re.findall(r"`(scripts/[^`:]+\.cs):\d+`\s*\|\s*`([^`]+)`", actual)
        )
        self.assertGreater(len(registered_pairs), 0)
        for e in entries:
            self.assertIn(
                (e.file_path, e.symbol),
                registered_pairs,
                f"Adapter {e.file_path} ({e.symbol}) is missing from docs/adapter-registry.md; "
                "re-run: python3 tools/adapter_registry.py --write",
            )

    def test_detects_new_adapter_in_synthetic_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            scripts = tmp_root / "scripts"
            scripts.mkdir()
            (scripts / "Sample.cs").write_text(
                "\n".join(
                    [
                        "public class Sample {",
                        "    public bool FlowAdapters { get; set; }",
                        "    private void WorkerRetryTick() {}",
                        "    public void Foo() {",
                        "        // ADAPTER: temporary bypass",
                        "    }",
                        "    public void Bar() {",
                        "        // user-requested: keep extra gold",
                        "    }",
                        "    public void Baz() {",
                        "        // заглушка: нет звука",
                        "    }",
                        "}",
                    ]
                ),
                encoding="utf-8",
            )
            entries = ar.scan_scripts(scripts, tmp_root, tmp_root / "missing.md", tmp_root / "missing.json")
            symbols = [e.symbol for e in entries]
            self.assertIn("FlowAdapters", symbols)
            self.assertIn("WorkerRetryTick", symbols)
            self.assertIn("Foo", symbols)
            self.assertIn("Bar", symbols)
            self.assertIn("Baz", symbols)
            by_sym = {e.symbol: e for e in entries}
            self.assertEqual(by_sym["Foo"].kind, ar.KIND_TEMPORARY)
            self.assertEqual(by_sym["Bar"].kind, ar.KIND_USER)
            self.assertEqual(by_sym["Baz"].kind, ar.KIND_TEMPORARY)
            self.assertEqual(by_sym["Foo"].continuation_section, ar.NOT_DESCRIBED)
            self.assertEqual(by_sym["Foo"].partial_annotations, ())

    def test_sabotage_unregistered_adapter_fails_registry_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            scripts = tmp_root / "scripts"
            scripts.mkdir()
            sample = scripts / "Demo.cs"
            sample.write_text("public class Demo { public void A() { /* ADAPTER: one */ } }\n", encoding="utf-8")
            registered_report = ar.render_markdown(
                ar.scan_scripts(scripts, tmp_root, tmp_root / "c.md", tmp_root / "a.json")
            )
            # Sabotage: add a second undocumented adapter in code without updating the registry
            sample.write_text(
                "public class Demo {\n"
                "  public void A() { /* ADAPTER: one */ }\n"
                "  public void B() { // ADAPTER: sneaky new adapter\n  }\n"
                "}\n",
                encoding="utf-8",
            )
            current_report = ar.render_markdown(
                ar.scan_scripts(scripts, tmp_root, tmp_root / "c.md", tmp_root / "a.json")
            )
            self.assertNotEqual(registered_report, current_report)

    def test_pseudo_handlers_section_is_up_to_date(self) -> None:
        import re

        pseudo = ar.scan_pseudo_handlers(ar.SCRIPTS_DIR, ROOT, ar.ANNOTATIONS_PATH)
        self.assertGreaterEqual(len(pseudo), 7)
        actual = ar.REPORT_PATH.read_text(encoding="utf-8")
        self.assertIn("## Псевдоадреса обработчиков `SkirmishActionWorld` (G44)", actual)
        self.assertIn("### Что сделать Claude", actual)

        # G25 substantive freshness: every live 0xf000xxxx constant is classified and present in report without checking :LINE
        registered = set(
            re.findall(r"\|\s*`(0xf000[0-9a-f]{4})`\s*\|\s*`([A-Za-z_]\w*)`\s*\(`scripts/[^`:]+\.cs:\d+`\)", actual)
        )
        self.assertGreaterEqual(len(registered), 7)
        for p in pseudo:
            self.assertNotEqual(
                p.classification,
                ar.UNKNOWN_PSEUDO_KIND,
                f"Pseudo-handler {p.name} ({p.pseudo_hex}) is unclassified in tools/adapter_registry.py",
            )
            self.assertNotEqual(p.dispatch_expr, "нет `case`", f"Pseudo-handler {p.name} has no case dispatch")
            self.assertGreater(len(p.annotations), 0, f"Pseudo-handler {p.name} matched no annotation")
            self.assertIn(
                (p.pseudo_hex, p.name),
                registered,
                f"Pseudo-handler {p.name} ({p.pseudo_hex}) missing from docs/adapter-registry.md; "
                "re-run: python3 tools/adapter_registry.py --write",
            )

    def test_sabotage_unregistered_pseudo_handler_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            scripts = tmp_root / "scripts"
            scripts.mkdir()
            (scripts / "SkirmishActionWorld.cs").write_text(
                "\n".join(
                    [
                        "public class SkirmishActionWorld {",
                        "    private const uint HuntHandler = 0xf000013f, SneakyHandler = 0xf000beef;",
                        "    public static readonly uint[] TestHandlers = [HuntHandler, SneakyHandler];",
                        "    void Dispatch(uint h) {",
                        "        switch (h) {",
                        "            case HuntHandler: OriginalFauna.Hunt(); return;",
                        "            case SneakyHandler: CustomBypass(); return;",
                        "        }",
                        "    }",
                        "}",
                    ]
                ),
                encoding="utf-8",
            )
            pseudo = ar.scan_pseudo_handlers(scripts, tmp_root, ar.ANNOTATIONS_PATH)
            by_name = {p.name: p for p in pseudo}
            self.assertIn("HuntHandler", by_name)
            self.assertIn("SneakyHandler", by_name)
            self.assertEqual(by_name["SneakyHandler"].pseudo_hex, "0xf000beef")
            self.assertEqual(by_name["SneakyHandler"].classification, ar.UNKNOWN_PSEUDO_KIND)
            self.assertEqual(by_name["SneakyHandler"].tables, ("TestHandlers",))
            self.assertIn("CustomBypass()", by_name["SneakyHandler"].dispatch_expr)


if __name__ == "__main__":
    unittest.main()
