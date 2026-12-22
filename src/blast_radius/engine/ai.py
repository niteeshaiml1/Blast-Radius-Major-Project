"""Optional AI rewrite of the explanation. The analysis never depends on it.

Providers (set in blast.yml under `ai:` or with environment variables):
  none       built-in explanation only (default, free, offline)
  ollama     a local model through Ollama (free, offline): http://localhost:11434
  openai     any OpenAI-compatible endpoint (LM Studio, Groq, OpenRouter, OpenAI...): base_url + api key
  anthropic  Claude through the official `anthropic` SDK (pip install anthropic; needs ANTHROPIC_API_KEY)

Only computed facts are sent (file names, counts, scores), never source code, unless `send_code: true`.
Any failure (no server, bad key, invalid JSON) silently falls back to the built-in text.
"""
from __future__ import annotations

import json
import os
import urllib.request

SYSTEM = ("You explain the impact of a code change to software developers in plain, simple English. "
          "Use ONLY the JSON facts you are given; never invent files, functions, tests or bugs. "
          "Reply with one JSON object: {\"headline\": string, \"bullets\": [up to 5 short strings], "
          "\"what_to_do\": [up to 4 short strings], \"manager\": string}.")


def settings(cfg: dict) -> dict:
    ai = dict(cfg.get("ai") or {})
    provider = os.environ.get("BLAST_AI_PROVIDER", ai.get("provider") or "none").lower()
    defaults = {"ollama": ("llama3.2", "http://localhost:11434"), "openai": ("", "https://api.openai.com/v1"),
                "anthropic": ("", "")}.get(provider, ("", ""))
    key_env = ai.get("api_key_env") or {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}.get(provider, "")
    return {"provider": provider,
            "model": os.environ.get("BLAST_AI_MODEL", ai.get("model") or defaults[0]),
            "base_url": (os.environ.get("BLAST_AI_BASE_URL", ai.get("base_url") or defaults[1]) or "").rstrip("/"),
            "api_key": os.environ.get(key_env, "") if key_env else "",
            "send_code": bool(ai.get("send_code"))}


def facts_for(report: dict) -> dict:
    imp, risk = report["impact"], report["risk"]
    return {
        "changed": imp["changed"][:20], "changed_functions": (report.get("changed_symbols_display") or [])[:20],
        "risk": {"level": risk["level"], "score": risk["score"], "top_reasons": risk["reasons"],
                 "raised_because": [o["reason"] for o in risk["overrides"] if o["applied"]]},
        "directly_affected": imp["direct"][:15], "indirectly_affected": imp["indirect"][:15],
        "possibly_affected_by_name_match": imp.get("possible", [])[:10],
        "example_paths": dict(list(imp["paths"].items())[:5]),
        "affected_percent_of_project": imp["affected_percentage"],
        "tests_to_run": (report.get("tests") or {}).get("to_run", [])[:10],
        "broken_references": report.get("broken", [])[:5],
        "rule_violations": report.get("rule_violations", [])[:5],
    }


def _validate(obj, fallback: dict) -> dict | None:
    if not isinstance(obj, dict) or not isinstance(obj.get("headline"), str) or not obj["headline"].strip():
        return None
    out = dict(fallback)
    out["headline"] = obj["headline"][:400]
    for k in ("bullets", "what_to_do"):
        v = obj.get(k)
        if isinstance(v, list) and all(isinstance(x, str) for x in v) and v:
            out[k] = [x[:400] for x in v[:6]]
    if isinstance(obj.get("manager"), str) and obj["manager"].strip():
        out["manager"] = obj["manager"][:500]
    return out


def _post(url: str, body: dict, headers: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _parse_json(text: str):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1]) if start >= 0 and end > start else None


def rewrite(report: dict, fallback: dict, cfg: dict, timeout: float = 30) -> dict:
    s = settings(cfg)
    if s["provider"] == "none" or not s["model"] or not report["impact"]["changed"]:
        return fallback  # nothing configured (hosted providers need a model name in blast.yml)
    prompt = json.dumps(facts_for(report), default=str)[:12000]
    try:
        if s["provider"] == "ollama":
            r = _post(f"{s['base_url']}/api/chat", {"model": s["model"], "stream": False, "format": "json",
                                                     "messages": [{"role": "system", "content": SYSTEM},
                                                                  {"role": "user", "content": prompt}]}, {}, timeout)
            text = r.get("message", {}).get("content", "")
        elif s["provider"] == "openai":
            if not s["api_key"] and "localhost" not in s["base_url"] and "127.0.0.1" not in s["base_url"]:
                return fallback
            r = _post(f"{s['base_url']}/chat/completions",
                      {"model": s["model"], "temperature": 0.2, "response_format": {"type": "json_object"},
                       "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]},
                      {"Authorization": f"Bearer {s['api_key']}"} if s["api_key"] else {}, timeout)
            text = r["choices"][0]["message"]["content"]
        elif s["provider"] == "anthropic":
            import anthropic  # optional dependency
            client = anthropic.Anthropic(timeout=timeout, max_retries=1)
            msg = client.messages.create(model=s["model"], max_tokens=2000, system=SYSTEM,
                                         output_config={"effort": "low"},
                                         messages=[{"role": "user", "content": prompt}])
            if msg.stop_reason == "refusal":
                return fallback
            text = "".join(b.text for b in msg.content if b.type == "text")
        else:
            return fallback
        out = _validate(_parse_json(text), fallback)
        if out:
            out["source"] = f"{s['provider']}:{s['model']}"
            return out
    except Exception:
        pass
    return fallback


def status(cfg: dict) -> dict:
    s = settings(cfg)
    return {"provider": s["provider"], "model": s["model"], "base_url": s["base_url"], "has_key": bool(s["api_key"])}
