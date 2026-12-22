"""Replace the legacy topbar on the homepage with the product header."""
import io

P = r"C:\Users\nitee\Downloads\Blast-Radius-main\Blast-Radius-main\ui\src\App.tsx"
t = io.open(P, encoding="utf-8").read()

start = t.index("  return (\n    <>\n      <header className=\"topbar\">")
end = t.index("    </>\n  );\n}", start) + len("    </>\n  );\n}")
old = t[start:end]
new = """  return (
    <div className="biz">
      <header className="biz-top">
        <div className="biz-brand"><span className="biz-mark" />Blast Radius</div>
        <div className="spacer" />
        <span className="meta">{health ? `v${health.version}` : ""}</span>
      </header>
      <main>
        <Home health={health} onOpen={(id) => { location.hash = `#/p/${id}`; }} />
      </main>
    </div>
  );
}"""
t = t[:start] + new + t[end:]
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("home shell replaced")
