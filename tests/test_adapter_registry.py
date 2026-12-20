import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import adapter_registry as ar


class AdapterRegistryTests(unittest.TestCase):
    def test_report_is_up_to_date(self) -> None:
        entries = ar.scan_scripts(ar.SCRIPTS_DIR, ROOT, ar.CONTINUATION_PATH, ar.ANNOTATIONS_PATH)
        expected = ar.render_markdown(entries)
        actual = ar.REPORT_PATH.read_text(encoding="utf-8")
        self.assertEqual(
            actual,
            expected,
            "docs/adapter-registry.md is out of date; re-run: python3 tools/adapter_registry.py --write",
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


if __name__ == "__main__":
    unittest.main()
