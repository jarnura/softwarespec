"""The app: the universe, the connectors laid over it, the proposals and the sources, as pages.

`python3 -m specc ui` serves it on this computer; the page is rebuilt from
the spec files on every load, so a refresh shows what the files say now. Everything the
page shows is worked out here, from the same functions the command line uses.
"""
from __future__ import annotations

import json
import os
import re
import secrets
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer

from . import DEFAULT, HERE, SpecError, check, load, queries
from . import connector as conn
from . import review

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
BASE = "prism"          # the connector every other one is mapped against


def _load_all(g) -> dict:
    loaded, folder = {}, os.path.join(HERE, "connectors")
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if f.endswith(".spec"):
            try:
                loaded[f[:-5]] = conn.load_connector(f[:-5], g)
            except SpecError as e:
                loaded[f[:-5]] = e
    return loaded


def _connectors(g, loaded: dict) -> dict:
    out, base = {}, loaded.get(BASE)
    for name, c in loaded.items():
        if isinstance(c, SpecError):
            out[name] = {"error": str(c)}
            continue
        verdicts = {k: {"verdict": v["verdict"], "their_name": v.get("meta", {}).get("their_name"),
                        "note": v.get("meta", {}).get("note"), "evidence": v.get("evidence", [])}
                    for k, v in c.verdicts.items()}
        out[name] = {"note": c.meta.get("note", ""), "verdicts": verdicts, "coverage": conn.coverage(g, c),
                     "questions": conn.questions(g, c), "problems": conn.check_connector(c),
                     "outside": {k: {"note": v.get("meta", {}).get("note", ""), "evidence": v.get("evidence", [])}
                                 for k, v in c.outside.items()}}
        out[name]["drift"] = conn.drift_of(g, name)
        if isinstance(base, conn.Connector) and name != BASE:          # this connector beside the base, node by node
            goals = {}
            for state in g.of("State"):
                try:
                    goals[state] = [r["slot"] for r in conn.pair(g, base, c, state)["rows"]]
                except SpecError:
                    pass
            out[name]["mapping"] = {"against": BASE, "rows": conn.pair(g, base, c)["rows"], "goals": goals}
    return out


def _proposals(g) -> dict:
    """The review queue as the page shows it: what is waiting, with a preview where a draft exists, and what was approved."""
    waiting = []
    for row in review.pending(g):
        if row["draft"]:
            try:
                p = review.preview(row["proposal"])
                row["preview"] = {k: p[k] for k in ("why", "lines", "adds", "arrows_added", "version", "effects", "problems",
                                                    "consequences")}
                row["verdicts"] = {}
                source = review.read_proposal(row["proposal"])
                grown = review.parse(review._apply(source)["files"][review.UNIVERSE], "preview")
                for cname, text in source["connectors"].items():
                    c = conn.parse_connector(f"connector {cname}\n{text}", grown, cname)
                    row["verdicts"][cname] = {k: v["verdict"] for k, v in c.verdicts.items()}
            except SpecError as e:
                row["preview_error"] = str(e)
        waiting.append(row)
    approved, done = [], os.path.join(review.PROPOSALS, "approved")
    for f in sorted(os.listdir(done)) if os.path.isdir(done) else []:
        if f.endswith(".proposal"):
            lines, meta, section = [], {}, None
            with open(os.path.join(done, f), encoding="utf-8") as fh:
                for line in fh.read().splitlines():
                    if line.startswith("== "):
                        section = line[3:].split()[0]
                    elif section == "proposal" and line.startswith("@"):
                        key, _, value = line.partition(" ")
                        meta[key[1:]] = value.strip()
                    elif section == "universe":
                        lines.append(line)
            approved.append({"proposal": f[:-9], "from": meta.get("from", ""), "why": meta.get("why", ""),
                             "lines": "\n".join(lines).strip()})
    return {"waiting": waiting, "approved": approved}


def _sources(loaded: dict) -> list:
    """Every address that evidence points at, once, with which connectors lean on it and how often."""
    seen = {}
    for name, c in loaded.items():
        if isinstance(c, SpecError):
            continue
        for entry in list(c.verdicts.values()) + list(c.outside.values()):
            for ev in entry.get("evidence", []):
                row = seen.setdefault(ev["url"], {"address": ev["url"], "kind": "link" if ev["url"].startswith("http") else "file",
                                                  "connectors": [], "used": 0})
                row["used"] += 1
                if name not in row["connectors"]:
                    row["connectors"].append(name)
    return sorted(seen.values(), key=lambda r: (r["kind"], r["address"]))


def _language() -> dict:
    """The cheat sheet, taken from the README so the language is described in one place only."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    section = re.search(r"(?ms)^## The language\n(.*?)(?=^## )", text)
    if not section:
        return {}
    body = section.group(1)
    example = re.search(r"(?s)```text\n(.*?)```", body)
    rows = [[c.strip().replace("\\|", "|").replace("`", "") for c in line.strip().strip("|").split(" | ")]
            for line in body.splitlines() if line.startswith("| `")]
    rules = [" ".join(r.split()).replace("`", "") for r in re.findall(r"(?ms)^- (.*?)(?=^- |^\n|\Z)", body)]
    return {"example": example.group(1).rstrip() if example else "", "rows": rows, "rules": rules}


def data(spec: str = DEFAULT) -> dict:
    g = load(spec)
    units = {}
    for u in g.of("Unit"):
        n = queries.needs(g, u)
        takes = set(n["needs"]) | {v for options in n["needs"].values() for extra in options.values() for v in extra}
        units[u] = {"note": g.nodes[u].get("meta", {}).get("note", ""), "from": n["from"], "needs": n["needs"],
                    "accepts": n["accepts"], "gives": n["gives"], "takes": sorted(takes), "table": queries.table(g, u),
                    "arg_notes": {a: g.nodes[a].get("meta", {}).get("note", "") for a in n["needs"]}}
    states, loaded = g.of("State"), _load_all(g)
    return {"version": g.version, "problems": check(g), "base": BASE,
            "counts": dict(Counter(d["kind"] for d in g.nodes.values())), "arrows": len(g.arrows),
            "states": states, "machine": queries.state_machine(g), "units": units,
            "conditions": [o for o in g.of("Option") if g.nodes[o].get("condition")],
            "graph": {"nodes": {n: {"kind": d["kind"], "note": d.get("meta", {}).get("note", ""),
                                    "condition": bool(d.get("condition"))} for n, d in g.nodes.items()},
                      "arrows": [list(a[:3]) for a in g.arrows]},
            "features": queries.features(g), "paths": {s: queries.paths(g, s) for s in states},
            "connectors": _connectors(g, loaded), "proposals": _proposals(g), "sources": _sources(loaded),
            "language": _language()}


def _read(folder: str, name: str) -> str:
    with open(os.path.join(folder, name), encoding="utf-8") as fh:
        return fh.read()


def page(spec: str = DEFAULT, token: str = None) -> str:
    """One self-contained page: the design tokens, the styles, the drawing library, the data and the app."""
    library = "\n;\n".join(_read(VENDOR, n) for n in ("cytoscape.min.js", "layout-base.js", "cose-base.js",
                                                      "cytoscape-cose-bilkent.js"))
    try:
        payload = data(spec)
    except SpecError as e:
        payload = {"error": str(e)}
    payload["live"], payload["token"] = token is not None, token     # only the running tool can check and write
    html = _read(WEB, "index.html")
    for mark, text in (("/*__TOKENS__*/", _read(WEB, "tokens.css")), ("/*__STYLES__*/", _read(WEB, "app.css")),
                       ("__DATA__", json.dumps(payload).replace("</", "<\\/")),
                       ("/*__APP__*/", _read(WEB, "map.js") + "\n" + _read(WEB, "app.js")), ("/*__LIBRARY__*/", library)):
        html = html.replace(mark, text, 1)
    return html


def act(path: str, body: dict) -> dict:
    """The two things the page can ask the running tool to do. Both go through the same functions as the command line."""
    try:
        if path == "/api/check":
            return {"ok": True, "result": review.check_draft(str(body.get("lines", "")))}
        if path == "/api/propose":
            return {"ok": True, "result": review.draft(str(body.get("name", "")), str(body.get("by", "")),
                                                       str(body.get("why", "")), str(body.get("lines", "")))}
    except SpecError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "no such action"}


def serve(spec: str = DEFAULT, port: int = 8765):
    token = secrets.token_urlsafe(24)       # only a page this run served may ask it to write

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] == "/favicon.ico":
                self._send(204, b"", "image/x-icon")
                return
            if self.path.split("?")[0] not in ("/", "/index.html"):
                self.send_error(404)
                return
            self._send(200, page(spec, token).encode("utf-8"), "text/html; charset=utf-8")

        def do_POST(self):
            if not secrets.compare_digest(self.headers.get("X-Specc-Token", ""), token):
                self._send(403, b'{"ok": false, "error": "this page is not from the running tool; reload it"}', "application/json")
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length > 200_000:
                self._send(413, b'{"ok": false, "error": "too long"}', "application/json")
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                body = None
            answer = act(self.path, body) if isinstance(body, dict) else {"ok": False, "error": "not JSON"}
            self._send(200, json.dumps(answer).encode("utf-8"), "application/json")

        def _send(self, status, body, kind):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"Open http://localhost:{port} in a browser. Refresh the page after a file changes. Ctrl+C stops it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
