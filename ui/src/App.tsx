import { useEffect, useState } from "react";
import { api } from "./api";
import Home from "./Home";
import ProjectView from "./ProjectView";
import BusinessApp from "./business/BusinessApp";
import "./business/home.css";

function readRoute(): { id: string; advanced: boolean } | null {
  const m = location.hash.match(/^#\/(p|g)\/([\w-]+)/);
  return m ? { advanced: m[1] === "g", id: m[2] } : null;
}

function initialTheme(): boolean {
  try {
    const t = localStorage.getItem("blast:theme");
    if (t) return t === "dark";
  } catch { /* storage blocked */ }
  return true; // the product ships dark by default
}

export default function App() {
  const [route, setRoute] = useState<{ id: string; advanced: boolean } | null>(readRoute);
  const [dark, setDark] = useState(initialTheme);
  const [health, setHealth] = useState<{ version: string; tree_sitter: boolean } | null>(null);
  const [opening, setOpening] = useState<string | null>(null);

  useEffect(() => {
    const h = () => setRoute(readRoute());
    window.addEventListener("hashchange", h);
    api.health().then(setHealth).catch(() => {});
    // `blast serve <folder>` opens the browser with ?open=<folder>
    const open = new URLSearchParams(location.search).get("open");
    if (open) {
      setOpening(open);
      history.replaceState(null, "", location.pathname + location.hash);
      api.create({ source: "folder", path: open })
        .then((p) => { location.hash = `#/p/${p.id}`; })
        .catch(() => {})
        .finally(() => setOpening(null));
    }
    return () => window.removeEventListener("hashchange", h);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    try { localStorage.setItem("blast:theme", dark ? "dark" : "light"); } catch { /* ignore */ }
  }, [dark]);

  if (opening) return <div className="home"><p>Opening {opening}â€¦</p></div>;
  if (route) {
    return route.advanced ? (
      <ProjectView key={route.id} id={route.id} dark={dark} toggleTheme={() => setDark(!dark)}
        onHome={() => { location.hash = ""; }} />
    ) : (
      <BusinessApp key={route.id} id={route.id}
        onHome={() => { location.hash = ""; }}
        onAdvanced={() => { location.hash = `#/g/${route.id}`; }} />
    );
  }
  return (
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
}




