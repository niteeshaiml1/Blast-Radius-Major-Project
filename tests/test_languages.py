"""JavaScript/TypeScript, Java and Go: imports, aliases, packages and function-level edges."""
import pytest

from blast_radius.engine.analysis import analyze
from blast_radius.engine.lang import generic
from blast_radius.engine.project import Project
from conftest import sample


def edges(p):
    return {(u, v) for u, v in p.fg.edges}


def test_typescript_aliases_and_calls():
    p = Project.from_folder(sample("shop_ts"))
    e = edges(p)
    assert ("src/api/products.ts", "src/lib/http.ts") in e            # @lib/* alias
    assert ("src/components/ProductList.tsx", "src/api/products.ts") in e  # @/* alias
    assert ("src/payments/checkout.ts", "src/lib/http.ts") in e        # import * as http
    syms = {(x["source"], x["target"]) for x in p.analysis["symbol_edges"]}
    assert ("src/api/products.ts::listProducts", "src/lib/money.ts::applyDiscount") in syms
    assert ("src/components/Cart.tsx::Cart", "src/components/ProductList.tsx::ProductList") in syms  # JSX + default import
    assert ("src/components/Cart.tsx::checkout", "src/payments/checkout.ts::Checkout") in syms        # new Checkout()


def test_typescript_whatif_reaches_tests():
    p = Project.from_folder(sample("shop_ts"))
    r = p.what_if(files=["src/lib/money.ts"])
    assert "tests/money.test.ts" in r["tests"]["to_run"]
    assert "src/App.tsx" in r["impact"]["indirect"]


def test_js_require_and_missing_relative_import():
    a = analyze({"a.js": "const b = require('./b');\nb.run();\n", "b.js": "exports.run = () => 1;\n",
                 "c.js": "import x from './gone';\n"})
    assert any(e["source"] == "a.js" and e["target"] == "b.js" for e in a["edges"])
    assert any(b["file"] == "c.js" and b["kind"] == "missing_module" for b in a["broken_references"])


def test_java_packages_and_same_package():
    p = Project.from_folder(sample("library_java"))
    e = edges(p)
    base = "src/main/java/com/library/"
    assert (base + "service/LoanService.java", base + "service/Catalog.java") in e      # same package, no import
    assert (base + "service/LoanService.java", base + "service/LoanRules.java") in e    # static call, same package
    assert (base + "web/LoanController.java", base + "service/LoanService.java") in e
    r = p.what_if(files=[base + "model/Member.java"])
    assert "src/test/java/com/library/service/LoanServiceTest.java" in r["tests"]["to_run"]


def test_go_module_packages():
    p = Project.from_folder(sample("notes_go"))
    assert ("cmd/server/main.go", "internal/store/store.go") in edges(p)
    syms = {(x["source"], x["target"]) for x in p.analysis["symbol_edges"]}
    assert ("cmd/server/main.go::handler", "internal/auth/token.go::Valid") in syms


def test_syntax_error_is_reported_not_fatal():
    a = analyze({"ok.ts": "export const a = 1;\n", "bad.ts": "export function (( {\n"})
    assert any(x["file"] == "bad.ts" for x in a["errors"]) and "ok.ts" in a["files"]


def test_regex_fallback(monkeypatch):
    monkeypatch.setattr(generic, "_ts_get_parser", None)
    monkeypatch.setattr(generic, "_PARSERS", {})
    monkeypatch.setattr(generic, "_FACT_CACHE", {})
    a = analyze({"src/a.ts": "import { f } from './b';\nf();\n", "src/b.ts": "export function f() { return 1 }\n"})
    assert any(e["source"] == "src/a.ts" and e["target"] == "src/b.ts" for e in a["edges"])
    assert "regex" in a["engines"]


@pytest.mark.parametrize("spec,expected", [("./x.js", "src/x.ts"), ("../src/x", "src/x.ts"), ("./dir", "src/dir/index.ts")])
def test_js_resolution_variants(spec, expected):
    files = {"src/x.ts": "export const x = 1;", "src/dir/index.ts": "export const y = 2;", "src/main.ts": f"import '{spec}';"}
    a = analyze(files)
    assert any(e["source"] == "src/main.ts" and e["target"] == expected for e in a["edges"])
