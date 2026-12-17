"""Named questions on a graph. Each returns plain data; the command line prints it."""
from __future__ import annotations

from itertools import product

from .lang import Graph, groups as _groups_of


def needs(g: Graph, unit: str) -> dict:
    """Everything that points into a unit: what must be true and what must be supplied."""
    args = {}
    for a in g.into(unit, "ALL_OF"):
        args[a] = {o: g.into(o, "ALL_OF") for o in g.into(a, "ONE_OF")}
    return {"from": g.into(unit, "SOURCE"), "needs": args, "accepts": g.into(unit, "ACCEPTS"),
            "gives": sorted({v for t in g.out(unit, "VIA") for v in g.out(t, "PRODUCES")})}


def _groups(g: Graph, transition: str) -> dict:
    return _groups_of(g, transition)


def outcomes(g: Graph, unit: str) -> list:
    """For every combination of the options that matter to this unit, where it can land.

    Options of one arg mean either; options of different args mean both. A transition
    no option selects is open for every combination: the processor decides.
    """
    transitions = g.out(unit, "VIA")
    args = sorted({a for t in transitions for a in _groups(g, t)})
    rows = []
    for combo in product(*[g.into(a, "ONE_OF") for a in args]):
        picked = dict(zip(args, combo))
        lands = []
        for t in transitions:
            groups = _groups(g, t)
            if all(picked[a] in options for a, options in groups.items()):
                lands.append({"transition": t, "target": (g.out(t, "TARGET") or [None])[0],
                              "chosen_by": "caller" if groups else "processor",
                              "produces": g.out(t, "PRODUCES")})
        rows.append({"picked": picked, "lands": lands})
    return rows


def state_machine(g: Graph) -> list:
    """Transitions collapsed out: from which state, by which unit, to which state."""
    rows = []
    for u in g.of("Unit"):
        for t in g.out(u, "VIA"):
            for target in g.out(t, "TARGET"):
                for source in g.into(u, "SOURCE"):
                    if (source, u, target) not in rows:
                        rows.append((source, u, target))
    return rows


def features(g: Graph) -> list:
    """What must be produced for each feature, and which transitions produce it."""
    rows = []
    for f in g.of("Feature"):
        for value in g.into(f, "ALL_OF"):
            by = {}
            for t in g.into(value, "PRODUCES"):
                by.setdefault(g.into(t, "VIA")[0], []).append(t)
            rows.append({"feature": f, "needs": value, "produced_by": by})
    return rows


def paths(g: Graph, goal: str) -> list:
    """Every route from a starting state to the goal, with the options it fixes and what it needs."""
    starts = [s for s in g.of("State") if not g.into(s, "TARGET") and g.out(s, "SOURCE")]
    found = []

    def walk(state, steps, allowed, seen):
        if state == goal and steps:
            found.append((steps, allowed))
            return
        for unit in g.out(state, "SOURCE"):
            for t in g.out(unit, "VIA"):
                for target in g.out(t, "TARGET"):
                    if target in seen:
                        continue
                    now, ok = dict(allowed), True
                    for a, options in _groups(g, t).items():
                        keep = set(options) & now.get(a, set(options))
                        ok = ok and bool(keep)
                        now[a] = keep
                    if ok:
                        walk(target, steps + [(state, unit, t, target)], now, seen | {target})

    for s in starts:
        walk(s, [], {}, {s})
    out = []
    for steps, allowed in found:
        produced, supply = set(), []
        for _, unit, t, _ in steps:
            wanted = list(g.into(unit, "ALL_OF"))
            for a in list(wanted):
                picked = allowed.get(a) or set()
                if len(picked) == 1:
                    wanted += g.into(next(iter(picked)), "ALL_OF")
            for a in wanted:
                if g.into(a, "ONE_OF") and not any(g.nodes[o].get("condition") for o in g.into(a, "ONE_OF")):
                    continue                      # a pure choice: covered by the options the path fixes
                if a in produced:
                    continue
                makers = sorted({g.into(x, "VIA")[0] for x in g.into(a, "PRODUCES")} - {unit})
                supply.append({"value": a, "for": unit, "or_produced_by": makers})
            produced |= set(g.out(t, "PRODUCES"))
        out.append({"steps": [{"from": a, "unit": u, "transition": t, "to": b} for a, u, t, b in steps],
                    "options": {a: sorted(v) for a, v in allowed.items()}, "caller_supplies": supply})
    return sorted(out, key=lambda p: len(p["steps"]))


def table(g: Graph, unit: str) -> dict:
    """A unit as a decision table: one row per transition, one column per arg that matters."""
    transitions = g.out(unit, "VIA")
    args = sorted({a for t in transitions for a in _groups(g, t)})
    always = set.intersection(*[set(g.out(t, "PRODUCES")) for t in transitions]) if transitions else set()
    rows = []
    for t in transitions:
        chosen = _groups(g, t)
        rows.append({"transition": t, "when": {a: chosen.get(a) for a in args},
                     "then": (g.out(t, "TARGET") or [None])[0], "caller_chooses": bool(chosen),
                     "gives": [v for v in g.out(t, "PRODUCES") if v not in always]})
    return {"unit": unit, "from": g.into(unit, "SOURCE"), "needs": g.into(unit, "ALL_OF"),
            "accepts": g.into(unit, "ACCEPTS"), "gives": sorted(always), "columns": args, "rows": rows}
