"""The spec language: text in, graph out.

A graph is nodes and arrows. Node kinds: State, Unit, Arg, Option, Transition, Feature.
Arrows: SOURCE, VIA, TARGET, ALL_OF, ACCEPTS, ONE_OF, SELECTS, PRODUCES.
A line that starts with @ is metadata: it never makes a node or an arrow.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

NAME = r"[a-z][a-z0-9_]*"
COMPARE = re.compile(rf"^({NAME})\s*(<=|>=|=|<|>)\s*({NAME})$")


class SpecError(Exception):
    pass


@dataclass
class Graph:
    nodes: dict = field(default_factory=dict)      # name -> {"kind": ..., "meta": {...}, other properties}
    arrows: list = field(default_factory=list)     # (type, from, to)
    version: int = 0                               # the last `version N` line read: everything after it came in at N
    since: dict = field(default_factory=dict)      # node name, or arrow -> the version it came in at
    versions: dict = field(default_factory=dict)   # N -> the @ lines under `version N` (proposal, approved, from)

    def add(self, kind: str, name: str, where: str, **props):
        old = self.nodes.get(name)
        if old and old["kind"] != kind:
            raise SpecError(f"{where}: '{name}' is already a {old['kind']}, it cannot also be a {kind}")
        self.since.setdefault(name, self.version)
        self.nodes.setdefault(name, {"kind": kind}).update(props)

    def arrow(self, kind: str, a: str, b: str):
        if (kind, a, b) not in self.arrows:
            self.arrows.append((kind, a, b))
            self.since[(kind, a, b)] = self.version

    def of(self, kind: str) -> list:
        return [n for n, d in self.nodes.items() if d["kind"] == kind]

    def into(self, name: str, kind: str) -> list:
        return [a for k, a, b in self.arrows if k == kind and b == name]

    def out(self, name: str, kind: str) -> list:
        return [b for k, a, b in self.arrows if k == kind and a == name]


def _names(text: str, where: str, sep: str = ",") -> list:
    out = [w.strip() for w in text.split(sep) if w.strip()]
    for w in out:
        if not re.fullmatch(NAME, w):
            raise SpecError(f"{where}: '{w}' is not a name. Names are lower case, with digits and underscores.")
    return out


def at(text: str, version: int) -> str:
    """The spec as it was at a version: everything above the first `version N` line with a larger N."""
    out = []
    for line in text.splitlines():
        m = re.fullmatch(r"version (\d+)", line.split("#", 1)[0].rstrip())
        if m and int(m.group(1)) > version:
            break
        out.append(line)
    return "\n".join(out) + "\n"


def parse(text: str, source: str = "spec") -> Graph:
    g = Graph()
    conditions = []          # (where, transition, [condition text]), resolved once every option is known
    unit_gives = {}
    block = unit = arg = trans = last = None
    pending = None           # the `when` lines collected so far, waiting for their `then`
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        where = f"{source} line {number}"
        indent = len(line) - len(line.lstrip())
        words = line.strip()
        head, _, rest = words.partition(" ")
        rest = rest.strip()

        if words.startswith("@"):
            if indent == 0 or last is None:
                raise SpecError(f"{where}: an @ line describes the thing above it, so it must be indented under one")
            if isinstance(last, int):
                g.versions[last][head[1:]] = rest
            else:
                g.nodes[last].setdefault("meta", {})[head[1:]] = rest
            continue

        if indent == 0:
            if pending is not None:
                raise SpecError(f"{where}: the 'when' above has no 'then'")
            block = trans = None
            if head == "arg":
                name, _, options = rest.partition(":")
                arg, block = _names(name, where)[0], "arg"
                g.add("Arg", arg, where)
                for o in _names(options, where, "|"):
                    g.add("Option", o, where)
                    g.arrow("ONE_OF", o, arg)
                last = arg
            elif head == "unit":
                unit, block = _names(rest, where)[0], "unit"
                g.add("Unit", unit, where)
                unit_gives.setdefault(unit, [])     # a unit may be opened again further down to add to it
                last = unit
            elif head == "feature":
                name, _, needs = rest.partition(" needs ")
                last = _names(name, where)[0]
                g.add("Feature", last, where)
                for a in _names(needs, where):
                    g.add("Arg", a, where)
                    g.arrow("ALL_OF", a, last)
            elif head == "state":
                last = _names(rest, where)[0]
                g.add("State", last, where)
            elif head == "version":
                if not rest.isdigit():
                    raise SpecError(f"{where}: write 'version' and a whole number")
                if int(rest) <= g.version:
                    raise SpecError(f"{where}: version {rest} comes after version {g.version}, so it must be a larger number")
                g.version = last = int(rest)
                g.versions[last] = {}
            else:
                raise SpecError(f"{where}: a statement starts with arg, unit, feature, state or version, not '{head}'")

        elif block == "arg":
            if rest.startswith("needs ") and head in g.nodes and arg in g.out(head, "ONE_OF"):
                for a in _names(rest[6:], where):
                    g.add("Arg", a, where)
                    g.arrow("ALL_OF", a, head)
                last = head
            else:
                raise SpecError(f"{where}: under an arg, write 'OPTION needs a, b' for one of its options, or an @ line")

        elif block == "unit":
            if pending is not None and head not in ("and", "then"):
                raise SpecError(f"{where}: after 'when', write 'and ...' or 'then STATE', not '{head}'")
            if head == "from":
                for s in _names(rest, where, "|"):
                    g.add("State", s, where)
                    g.arrow("SOURCE", s, unit)
            elif head in ("needs", "accepts"):
                for a in _names(rest, where):
                    g.add("Arg", a, where)
                    g.arrow("ALL_OF" if head == "needs" else "ACCEPTS", a, unit)
            elif head == "gives":
                values = _names(rest, where)
                if trans is None:
                    unit_gives[unit] += [(a, g.version) for a in values]
                else:
                    for a in values:
                        g.add("Arg", a, where)
                        g.arrow("PRODUCES", trans, a)
            elif head == "when":
                pending = [rest]
            elif head == "and":
                if pending is None:
                    raise SpecError(f"{where}: 'and' continues a 'when', and there is none above")
                pending.append(rest)
            elif head in ("then", "maybe"):
                if head == "then" and pending is None:
                    raise SpecError(f"{where}: 'then' needs a 'when' above it. For a result the caller "
                                    f"cannot choose, write 'maybe STATE'.")
                target = _names(rest, where)[0]
                trans = f"{unit}.{len(g.out(unit, 'VIA')) + 1}"
                g.add("State", target, where)
                g.add("Transition", trans, where)
                g.arrow("VIA", unit, trans)
                g.arrow("TARGET", trans, target)
                if head == "then":
                    conditions.append((where, trans, pending, g.version))
                    pending = None
                last = trans
            else:
                raise SpecError(f"{where}: under a unit, write from, needs, accepts, gives, when, and, then "
                                f"or maybe, not '{head}'")
        else:
            raise SpecError(f"{where}: this line is indented but belongs to nothing")
    if pending is not None:
        raise SpecError(f"{source}: the last 'when' has no 'then'")

    latest = g.version                               # what follows was written earlier: it keeps the version of its line
    for unit, values in unit_gives.items():
        if values and not g.out(unit, "VIA"):       # a unit that changes no state and only gives values
            g.version = values[0][1]
            g.add("Transition", f"{unit}.1", source)
            g.arrow("VIA", unit, f"{unit}.1")
        for t in g.out(unit, "VIA"):
            for a, version in values:
                g.version = max(version, g.since[t])
                g.add("Arg", a, source)
                g.arrow("PRODUCES", t, a)

    for where, trans, lines, version in conditions:
        g.version = version
        seen = set()
        for text in lines:
            owner, options = _condition(g, text, where)
            if owner in seen:
                raise SpecError(f"{where}: {owner} appears twice in one 'when'. An arg takes exactly one "
                                f"option, so list the options on one line with '|'.")
            seen.add(owner)
            for o in options:
                g.arrow("SELECTS", o, trans)
    g.version = latest
    return g


def _condition(g: Graph, text: str, where: str) -> tuple:
    """One condition line -> (the arg it is about, the options that satisfy it)."""
    if " is " in text:
        left, _, right = text.partition(" is ")
        arg, options = _names(left, where)[0], _names(right, where, "|")
        for o in options:
            if g.nodes.get(o, {}).get("kind") != "Option" or arg not in g.out(o, "ONE_OF"):
                known = ", ".join(g.into(arg, "ONE_OF")) or "none"
                raise SpecError(f"{where}: '{o}' is not an option of {arg}. Its options: {known}")
        return arg, options
    m = COMPARE.match(text.strip())
    if not m:
        raise SpecError(f"{where}: write a condition as 'ARG is option | option' or as a comparison "
                        f"of two values, such as 'capture_amount < authorized_amount'")
    left, op, right = m.groups()
    name = f"{left} {op} {right}"
    g.add("Arg", left, where)
    g.add("Arg", right, where)
    g.add("Option", name, where, condition=True)
    g.arrow("ONE_OF", name, left)
    g.arrow("ALL_OF", right, name)         # the condition reads this value
    return left, [name]


def groups(g: Graph, transition: str) -> dict:
    """The options that select a transition, grouped by the arg they belong to."""
    out = {}
    for o in g.into(transition, "SELECTS"):
        out.setdefault(g.out(o, "ONE_OF")[0], []).append(o)
    return out


def check(g: Graph) -> list:
    """Things the language lets you write but the model forbids."""
    problems = []
    for u in g.of("Unit"):
        sources, transitions = g.into(u, "SOURCE"), g.out(u, "VIA")
        if not sources and any(g.out(t, "TARGET") for t in transitions):
            problems.append(f"unit {u} changes a state but has no 'from' state")
        if not transitions:
            problems.append(f"unit {u} neither lands anywhere nor gives anything")
        for t in transitions:
            for s in g.out(t, "TARGET"):
                if s in sources:
                    problems.append(f"{t}: {u} starts from {s} and lands back in {s}. "
                                    f"A step that changes nothing is not a transition.")
        chosen = [(t, groups(g, t)) for t in transitions if g.into(t, "SELECTS")]
        for i, (t1, a) in enumerate(chosen):
            for t2, b in chosen[i + 1:]:
                if all(set(a[k]) & set(b[k]) for k in set(a) & set(b)):
                    problems.append(f"{t1} and {t2} can both be selected by the same choices. "
                                    f"Two 'when' blocks of one unit must not overlap.")
    for a in g.of("Arg"):
        if not (g.out(a, "ALL_OF") or g.out(a, "ACCEPTS") or g.into(a, "PRODUCES")):
            problems.append(f"arg {a} is declared but nothing needs it or gives it")
    return problems


def structure(g: Graph) -> tuple:
    """The graph without its metadata: what must stay the same when every @ line is removed."""
    return ({n: {k: v for k, v in d.items() if k != "meta"} for n, d in g.nodes.items()}, list(g.arrows))
