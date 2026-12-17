"""A connector file: one processor's verdict on each node of the universe.

The universe is never changed by a connector. A connector only says supported,
unsupported or unknown about nodes that already exist. What it has that the universe
lacks is listed as `outside`, which is a proposal for the universe.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from . import HERE
from .lang import COMPARE, Graph, SpecError
from . import queries

VERDICTS = ("supported", "unsupported", "unknown")


@dataclass
class Connector:
    name: str
    verdicts: dict = field(default_factory=dict)    # key -> {"verdict", "meta": {...}, "evidence": [...]}
    outside: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)

    def says(self, key: str) -> str:
        return self.verdicts.get(key, {}).get("verdict", "unknown")

    @property
    def checked(self) -> int:
        """The universe version this file was last checked against: its `@universe N` line. 0 when it has none."""
        value = self.meta.get("universe", "0")
        return int(value) if value.isdigit() else 0


def key_for(g: Graph, text: str, where: str) -> str:
    """The universe node a verdict line is about. Refuses anything the universe does not have."""
    text = text.strip()
    if text.startswith("gives "):
        value = text[6:].strip()
        if g.nodes.get(value, {}).get("kind") != "Arg" or not g.into(value, "PRODUCES"):
            raise SpecError(f"{where}: nothing in the universe gives '{value}'")
        return f"gives {value}"
    if " is " in text:
        arg, _, option = (p.strip() for p in text.partition(" is "))
        if g.nodes.get(option, {}).get("kind") != "Option" or arg not in g.out(option, "ONE_OF"):
            raise SpecError(f"{where}: the universe has no option '{option}' of '{arg}'")
        return option
    m = COMPARE.match(text)
    if m:
        name = "{} {} {}".format(*m.groups())
        if name not in g.nodes:
            raise SpecError(f"{where}: the universe has no condition '{name}'")
        return name
    if g.nodes.get(text, {}).get("kind") != "Unit":
        raise SpecError(f"{where}: the universe has no unit '{text}'. A connector cannot add one; "
                        f"list it as 'outside {text}' to propose it.")
    return text


def parse_connector(text: str, g: Graph, source: str = "connector", older: bool = False) -> Connector:
    c, entry = None, None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        where = f"{source} line {number}"
        words = line.strip()
        if words.startswith("@"):
            if entry is None:
                raise SpecError(f"{where}: an @ line describes the line above it")
            head, _, rest = words.partition(" ")
            if head == "@evidence":
                url, _, names = rest.partition("::")
                entry.setdefault("evidence", []).append(
                    {"url": url.strip(), "names": [n.strip() for n in names.split(",") if n.strip()]})
            else:
                entry.setdefault("meta", {})[head[1:]] = rest.strip()
        elif words.startswith("connector "):
            c = Connector(words[10:].strip())
            entry = {"meta": c.meta}
        elif c is None:
            raise SpecError(f"{where}: a connector file starts with 'connector NAME'")
        elif words.startswith("outside "):
            entry = c.outside.setdefault(words[8:].strip(), {})
        else:
            target, sep, verdict = words.rpartition(":")
            verdict = verdict.strip()
            if not sep or verdict not in VERDICTS:
                raise SpecError(f"{where}: write 'NODE: supported', 'NODE: unsupported' or 'NODE: unknown'")
            try:
                key = key_for(g, target, where)
            except SpecError:
                if not older:
                    raise
                entry = {}                   # read against an older universe: a line about a newer node is passed over
                continue
            if key in c.verdicts:
                raise SpecError(f"{where}: {key} already has a verdict")
            entry = c.verdicts.setdefault(key, {"verdict": verdict})
    if c is None:
        raise SpecError(f"{source}: no 'connector NAME' line")
    return c


def load_connector(name: str, g: Graph) -> Connector:
    path = os.path.join(HERE, "connectors", f"{name}.spec")
    if not os.path.exists(path):
        have = sorted(f[:-5] for f in os.listdir(os.path.dirname(path)) if f.endswith(".spec"))
        raise SpecError(f"no connector file for '{name}'. There is one for: {', '.join(have)}")
    with open(path, encoding="utf-8") as fh:
        return parse_connector(fh.read(), g, os.path.basename(path))


def _evidence_problems(key: str, ev: dict) -> list:
    """Evidence is a web page, or a file in this folder. A file is opened and every name looked for in it."""
    if not ev["names"]:
        return [f"{key}: evidence is an address, then '::', then the exact names found there"]
    if ev["url"].startswith("http"):
        return []
    path = os.path.normpath(os.path.join(HERE, ev["url"]))
    if not os.path.isfile(path):
        return [f"{key}: evidence is a web address or a file in this folder, and '{ev['url']}' is neither"]
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return [f"{key}: '{n}' is not in {ev['url']}" for n in ev["names"] if n not in text]


def check_connector(c: Connector) -> list:
    """A verdict of supported or unsupported is a claim, and a claim needs evidence."""
    problems = []
    for key, e in list(c.verdicts.items()) + [(f"outside {k}", v) for k, v in c.outside.items()]:
        if e.get("verdict", "unknown") != "unknown" and not e.get("evidence"):
            problems.append(f"{key}: {e['verdict']} has no @evidence line")
        for ev in e.get("evidence", []):
            problems += _evidence_problems(key, ev)
    return problems


def _pick(c: Connector, options: list) -> tuple:
    """Of the options a path allows, which can this connector use."""
    good = [o for o in options if c.says(o) == "supported"]
    if good:
        return "supported", good
    open_ = [o for o in options if c.says(o) == "unknown"]
    return ("unknown", open_) if open_ else ("unsupported", options)


def judge(g: Graph, c: Connector, path: dict) -> dict:
    """One route through the universe, judged for one connector."""
    findings, run, given = [], [], set()

    def note(key, status, why):
        findings.append({"node": key, "status": status, "why": why})

    def need_value(value, unit):
        if value in given:
            return
        makers = sorted({g.into(t, "VIA")[0] for t in g.into(value, "PRODUCES")} - {unit})
        if makers and makers[0] not in run:
            maker = makers[0]
            note(maker, c.says(maker), f"{unit} needs {value}, which {maker} gives")
            satisfy(maker)                   # the unit that gives it may need something first too
            run.append(maker)
            given.update(v for t in g.out(maker, "VIA") for v in g.out(t, "PRODUCES"))

    def satisfy(unit):
        for arg in g.into(unit, "ALL_OF"):
            options = g.into(arg, "ONE_OF")
            if not options:
                need_value(arg, unit)
                continue
            allowed = path["options"].get(arg) or options
            status, usable = _pick(c, allowed)
            for o in (usable if status != "supported" else usable[:1]):
                note(o, c.says(o), f"{unit} takes {arg}, and this route allows {' | '.join(allowed)}")
            if status == "supported":
                for value in g.into(usable[0], "ALL_OF"):
                    need_value(value, unit)

    for step in path["steps"]:
        unit = step["unit"]
        note(unit, c.says(unit), "on the route")
        satisfy(unit)
        run.append(unit)
        given.update(g.out(step["transition"], "PRODUCES"))
    statuses = {f["status"] for f in findings}
    verdict = "blocked" if "unsupported" in statuses else "unknown" if "unknown" in statuses else "buildable"
    return {"verdict": verdict, "run": run, "states": [path["steps"][0]["from"]] + [s["to"] for s in path["steps"]],
            "findings": findings}


def coverage(g: Graph, c: Connector) -> dict:
    """Every state a payment can reach and every feature, judged for one connector."""
    goals = {}
    for state in g.of("State"):
        routes = [judge(g, c, p) for p in queries.paths(g, state)]
        if routes:
            best = min(routes, key=lambda r: ("buildable", "unknown", "blocked").index(r["verdict"]))
            goals[state] = {"verdict": best["verdict"], "routes": routes}
    feats = {}
    for f in queries.features(g):
        status = c.says(f"gives {f['needs']}")
        feats.setdefault(f["feature"], []).append({"needs": f["needs"], "status": status,
                                                   "given_by": sorted(f["produced_by"])})
    features = {name: {"verdict": "not available" if any(n["status"] == "unsupported" for n in needs)
                       else "unknown" if any(n["status"] == "unknown" for n in needs) else "available",
                       "needs": needs} for name, needs in feats.items()}
    return {"connector": c.name, "goals": goals, "features": features}


def questions(g: Graph, c: Connector) -> list:
    """Every unknown that sits on a route or under a feature, as a question for the processor."""
    cov, seen, out = coverage(g, c), set(), []

    def ask(key, text, why):
        if key not in seen:
            seen.add(key)
            out.append({"node": key, "question": text, "why": why,
                        "note": c.verdicts.get(key, {}).get("meta", {}).get("note")})

    for state, goal in cov["goals"].items():
        for route in goal["routes"]:
            for f in route["findings"]:
                if f["status"] != "unknown":
                    continue
                key = f["node"]
                if g.nodes[key]["kind"] == "Unit":
                    about = g.nodes[key].get("meta", {}).get("note", "")
                    ask(key, f"Does {c.name} have a call for '{key}'? {about} Which endpoint is it, and what does it return?",
                        f"needed to reach {state}")
                else:
                    arg = g.out(key, "ONE_OF")[0]
                    what = key if g.nodes[key].get("condition") else f"{arg} = {key}"
                    ask(key, f"Does {c.name} support {what}? How is it requested, and what changes in the response?",
                        f"needed to reach {state}")
    for name, feat in cov["features"].items():
        for n in feat["needs"]:
            if n["status"] == "unknown":
                ask(f"gives {n['needs']}", f"Does {c.name} return {n['needs']} from {' or '.join(n['given_by'])}? "
                    f"Under which field name?", f"needed for the feature {name}")
    return out


def slots(g: Graph) -> list:
    """Every universe node a connector can give a verdict on, as the line that names it."""
    out = []
    for u in g.of("Unit"):
        out.append({"line": u, "about": g.nodes[u].get("meta", {}).get("note", ""), "kind": "unit", "since": g.since[u]})
    for a in g.of("Arg"):
        for o in g.into(a, "ONE_OF"):
            cond = g.nodes[o].get("condition")
            out.append({"line": o if cond else f"{a} is {o}", "kind": "condition" if cond else "option",
                        "about": g.nodes[a].get("meta", {}).get("note", ""), "since": g.since[o]})
    for a in g.of("Arg"):
        makers = sorted({g.into(t, "VIA")[0] for t in g.into(a, "PRODUCES")})
        if makers:
            out.append({"line": f"gives {a}", "kind": "value", "about": f"returned by {', '.join(makers)}",
                        "since": min(g.since[("PRODUCES", t, a)] for t in g.into(a, "PRODUCES"))})
    return out


def _best(goal: dict) -> dict:
    rank = ("buildable", "unknown", "blocked")
    return min(goal["routes"], key=lambda r: (rank.index(r["verdict"]), len(r["run"])))


def changed(before: dict, after: dict) -> list:
    """The states whose best route is new or different, between two coverage reports of one connector."""
    out = []
    for state, goal in after.items():
        now, was = _best(goal), _best(before[state]) if state in before else None
        if was is None or was["run"] != now["run"] or was["verdict"] != now["verdict"]:
            out.append({"state": state, "new": was is None, "verdict": now["verdict"], "run": now["run"],
                        "was": was and {"verdict": was["verdict"], "run": was["run"]}})
    return out


def _universe_text() -> str:
    with open(os.path.join(HERE, "universe", "payments.spec"), encoding="utf-8") as fh:
        return fh.read()


def drift(g: Graph, c: Connector, text: str, universe: str = None) -> dict:
    """How far the universe has moved since this connector file was checked against it.

    A line is drift when it came into the universe after the file's version and the file has no verdict
    on it. The routes are the states whose best route is not what it was at that version.
    """
    from .lang import at, parse
    lines = [{"line": s["line"], "kind": s["kind"], "about": s["about"], "since": s["since"],
              "proposal": g.versions.get(s["since"], {}).get("proposal")}
             for s in slots(g) if s["since"] > c.checked and key_for(g, s["line"], "slot") not in c.verdicts]
    routes = []
    if 0 < c.checked < g.version:
        old = parse(at(universe if universe is not None else _universe_text(), c.checked), "universe")
        routes = changed(coverage(old, parse_connector(text, old, c.name, older=True))["goals"], coverage(g, c)["goals"])
    return {"connector": c.name, "checked": c.checked, "universe": g.version, "lines": lines, "routes": routes,
            "drift": bool(lines or routes)}


def names() -> list:
    return sorted(f[:-5] for f in os.listdir(os.path.join(HERE, "connectors")) if f.endswith(".spec"))


def drift_of(g: Graph, name: str) -> dict:
    path = os.path.join(HERE, "connectors", f"{name}.spec")
    if not os.path.exists(path):
        raise SpecError(f"no connector file for '{name}'. There is one for: {', '.join(names())}")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return {**drift(g, parse_connector(text, g, name), text), "connector": name}


def stamped(text: str, version: int) -> str:
    """A connector file's text with its `@universe N` line set, right under its `connector NAME` line."""
    out, done = [], False
    for line in text.splitlines():
        if done and line.strip().startswith("@universe "):
            continue
        out.append(line)
        if not done and line.strip().startswith("connector "):
            out.append(f"  @universe {version}")
            done = True
    return "\n".join(out) + "\n"


def stamp(g: Graph, name: str) -> dict:
    """Record that a connector file is checked against the universe as it is now. Refused while a new line has no verdict."""
    path = os.path.join(HERE, "connectors", f"{name}.spec")
    if not os.path.exists(path):
        raise SpecError(f"no connector file for '{name}'. There is one for: {', '.join(names())}")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    c = parse_connector(text, g, name)
    left = [s["line"] for s in slots(g) if s["since"] > c.checked and key_for(g, s["line"], "slot") not in c.verdicts]
    if left:
        raise SpecError(f"{name} is not stamped: {len(left)} new lines have no verdict yet. Give each one a verdict, "
                        f"unknown included, then stamp again. First: {', '.join(left[:3])}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(stamped(text, g.version))
    return {"connector": name, "was": c.checked, "universe": g.version}


def template(g: Graph, name: str) -> str:
    """An empty connector file: every slot, set to unknown, ready to be filled from documentation."""
    lines = [f"# Connector file for {name}. Every line starts as unknown.",
             "# Change a verdict to supported or unsupported only with an @evidence line under it:",
             "#   @evidence PAGE ADDRESS :: exact name, exact name",
             "# Add @their_name for what the processor calls it, and @note for anything a reader needs.",
             "", f"connector {name}", f"  @universe {g.version}", ""]
    for kind, title in (("unit", "Units"), ("option", "Options"), ("condition", "Conditions"),
                        ("value", "Values the processor returns")):
        lines.append(f"# {title}")
        for s in slots(g):
            if s["kind"] == kind:
                lines.append(f"{s['line']}: unknown" + (f"        # {s['about']}" if s["about"] else ""))
        lines.append("")
    lines += ["# Things the processor has that the universe has no node for. One block each:",
              "# outside short_name", "#   @note what it is", "#   @evidence PAGE ADDRESS :: exact name", ""]
    return "\n".join(lines)


def diff(a: Connector, b: Connector, g: Graph) -> list:
    """Where two connector files disagree, slot by slot."""
    rows = []
    for s in slots(g):
        key = key_for(g, s["line"], "slot")
        if a.says(key) != b.says(key):
            rows.append({"slot": s["line"], "first": a.says(key), "second": b.says(key)})
    return rows


def _status(first: str, second: str) -> str:
    if "unknown" in (first, second):
        return "open"
    return {("supported", "supported"): "pair", ("supported", "unsupported"): "only first",
            ("unsupported", "supported"): "only second"}.get((first, second), "neither")


def pair(g: Graph, a: Connector, b: Connector, goal: str = None) -> dict:
    """Two connector files side by side on the universe's nodes.

    Where both say supported, the two names for one node are one line of the translation
    between them. With a goal, only the nodes on the second connector's best route to it.
    """
    keep, route = None, None
    if goal:
        paths = queries.paths(g, goal)
        if not paths:
            raise SpecError(f"no route to '{goal}'")
        judged = [judge(g, b, p) for p in paths]
        best = min(range(len(paths)), key=lambda i: ("buildable", "unknown", "blocked").index(judged[i]["verdict"]))
        mine, theirs = judged[best], judge(g, a, paths[best])
        on_path = {s["unit"]: s["transition"] for s in paths[best]["steps"]}
        keep = {f["node"] for f in mine["findings"]}
        for unit in mine["run"]:
            for t in ([on_path[unit]] if unit in on_path else g.out(unit, "VIA")):
                keep.update(f"gives {v}" for v in g.out(t, "PRODUCES"))
        route = {"run": mine["run"], a.name: theirs["verdict"], b.name: mine["verdict"]}
    rows = []
    for s in slots(g):
        key = key_for(g, s["line"], "slot")
        if keep is not None and key not in keep:
            continue
        side = lambda c: {"verdict": c.says(key), "name": c.verdicts.get(key, {}).get("meta", {}).get("their_name")}
        rows.append({"slot": s["line"], "kind": s["kind"], "first": side(a), "second": side(b),
                     "status": _status(a.says(key), b.says(key))})
    return {"first": a.name, "second": b.name, "goal": goal, "route": route, "rows": rows,
            "outside": {a.name: sorted(a.outside), b.name: sorted(b.outside)}}
