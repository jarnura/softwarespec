"""The review queue: how something new gets into the universe.

A connector lists what the processor has that the universe lacks, under `outside`.
A proposal file turns one of those into spec lines. A person approves it; only then
does the tool write the lines into the universe file, turn the connector's `outside`
entry into verdicts, raise the universe version and commit.
"""
from __future__ import annotations

import datetime
import os
import re
import subprocess

from . import HERE
from .connector import check_connector, coverage, drift, load_connector, parse_connector, stamped
from .lang import SpecError, check, parse

UNIVERSE = os.path.join(HERE, "universe", "payments.spec")
PROPOSALS = os.path.join(HERE, "proposals")
CONNECTORS = os.path.join(HERE, "connectors")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def read_proposal(name: str) -> dict:
    path = os.path.join(PROPOSALS, f"{name}.proposal")
    if not os.path.exists(path):
        raise SpecError(f"no proposal file for '{name}'. Drafts: {', '.join(drafts()) or 'none'}")
    out = {"name": name, "meta": {}, "universe": "", "connectors": {}, "path": path}
    section = None
    for line in _read(path).splitlines():
        if line.startswith("== "):
            head = line[3:].split()
            if head[0] == "proposal":
                section = "meta"
            elif head[0] == "universe":
                section = "universe"
            elif head[0] == "connector" and len(head) == 2:
                section = ("connector", head[1])
                out["connectors"][head[1]] = ""
            else:
                raise SpecError(f"{name}.proposal: a section is '== proposal NAME', '== universe' or '== connector NAME'")
        elif section == "meta" and line.startswith("@"):
            key, _, value = line.partition(" ")
            out["meta"][key[1:]] = value.strip()
        elif section == "universe":
            out["universe"] += line + "\n"
        elif isinstance(section, tuple):
            out["connectors"][section[1]] += line + "\n"
    if not out["universe"].strip():
        raise SpecError(f"{name}.proposal: the '== universe' section is empty")
    return out


def drafts() -> list:
    if not os.path.isdir(PROPOSALS):
        return []
    return sorted(f[:-9] for f in os.listdir(PROPOSALS) if f.endswith(".proposal"))


def pending(g) -> list:
    """Everything waiting to enter the universe: what a connector lists as outside it, and what a person raised."""
    have, rows, listed = set(drafts()), [], set()
    for f in sorted(os.listdir(CONNECTORS)):
        if f.endswith(".spec") and not f.endswith("_old.spec"):
            c = load_connector(f[:-5], g)
            for name, e in c.outside.items():
                listed.add(name)
                rows.append({"proposal": name, "from": f[:-5], "note": e.get("meta", {}).get("note", ""),
                             "evidence": [v["url"] for v in e.get("evidence", [])],
                             "draft": name in have, "person": False})
    for name in sorted(have - listed):              # a draft no connector asked for: raised by a person
        meta = read_proposal(name)["meta"]
        rows.append({"proposal": name, "from": meta.get("from", ""), "note": meta.get("why", ""), "evidence": [],
                     "draft": True, "person": True})
    return rows


def _without_outside(text: str, name: str) -> str:
    """A connector file with one `outside NAME` block removed."""
    out, skipping = [], False
    for line in text.splitlines():
        if line.strip() == f"outside {name}":
            skipping = True
            continue
        if skipping and (line.strip().startswith("@") or not line.strip()):
            continue
        skipping = False
        out.append(line)
    return "\n".join(out).rstrip() + "\n"


def consequences(old, new, texts: dict = None) -> dict:
    """What a grown universe means for every connector file: states it gains, routes that change, new questions."""
    from .connector import changed, questions
    out = {}
    for f in sorted(os.listdir(CONNECTORS)):
        if not f.endswith(".spec"):
            continue
        name, path = f[:-5], os.path.join(CONNECTORS, f)
        try:
            before = parse_connector(_read(path), old, name)
            after = parse_connector((texts or {}).get(path) or _read(path), new, name)
        except SpecError:
            continue
        asked = {q["node"] for q in questions(old, before)}
        out[name] = {"states": changed(coverage(old, before)["goals"], coverage(new, after)["goals"]),
                     "questions": [q["question"] for q in questions(new, after) if q["node"] not in asked]}
    return out


def _apply(p: dict) -> dict:
    """The universe and connector texts as they would be after approval. Writes nothing."""
    universe = _read(UNIVERSE)
    old = parse(universe, "payments.spec")
    today = datetime.date.today().isoformat()
    source = p["meta"].get("from", "a person")
    head = universe.rstrip() + (f"\n\n\nversion {old.version + 1}\n  @proposal {p['name']}\n"
                                f"  @approved {today}\n  @from {source}\n\n")
    new_text = head + p["universe"].strip() + "\n"
    try:
        new = parse(new_text, "the proposal")
    except SpecError as e:                           # say which of the proposal's own lines is wrong
        offset = len(head.splitlines())
        m = re.match(r"the proposal line (\d+): (.*)", str(e), re.S)
        if m and int(m.group(1)) > offset:
            raise SpecError(f"line {int(m.group(1)) - offset}: {m.group(2)}") from None
        raise
    problems = check(new)
    files = {UNIVERSE: new_text}
    effects = {}
    for cname, lines in p["connectors"].items():
        path = os.path.join(CONNECTORS, f"{cname}.spec")
        before_text = _read(path)
        after_text = _without_outside(before_text, p["name"]) + f"\n# From proposal {p['name']}, approved {today}.\n" \
            + lines.strip() + "\n"
        for node in set(new.nodes) - set(old.nodes):      # what it listed as outside the universe, and is now inside
            after_text = _without_outside(after_text, node)
        before = parse_connector(before_text, old, cname)
        after = parse_connector(after_text, new, cname)
        problems += [f"{cname}: {x}" for x in check_connector(after)]
        files[path] = after_text

        def summary(g, c):
            cov = coverage(g, c)
            return {s: {"verdict": v["verdict"], "run": v["routes"][0]["run"]} for s, v in cov["goals"].items()}
        effects[cname] = {"before": summary(old, before), "after": summary(new, after)}
    for f in sorted(os.listdir(CONNECTORS)):          # a file with nothing new to answer stays level with the universe
        path = os.path.join(CONNECTORS, f)
        if not f.endswith(".spec"):
            continue
        text = files.get(path) or _read(path)
        try:
            c = parse_connector(text, new, f[:-5])
        except SpecError:
            continue
        if c.checked == old.version and not drift(new, c, text, new_text)["lines"]:
            files[path] = stamped(text, new.version)
    added = sorted(set(new.nodes) - set(old.nodes))
    return {"name": p["name"], "why": p["meta"].get("why", ""), "from": source, "problems": problems,
            "version": [old.version, new.version], "adds": {n: new.nodes[n]["kind"] for n in added},
            "arrows_added": len(new.arrows) - len(old.arrows), "effects": effects, "files": files,
            "lines": p["universe"].strip(), "consequences": consequences(old, new, files)}


NAME = re.compile(r"^[a-z][a-z0-9_]*$")


def check_draft(lines: str) -> dict:
    """What some spec lines would do to the universe, before they are a proposal. Writes nothing."""
    if not lines.strip():
        raise SpecError("there are no lines yet")
    result = _apply({"name": "draft", "meta": {}, "universe": lines, "connectors": {}})
    result.pop("files")
    return result


def draft(name: str, by: str, why: str, lines: str) -> dict:
    """A person raises a proposal: the lines go into the queue as a file. The universe is not changed."""
    name, by = name.strip(), " ".join(by.split())
    if not NAME.match(name):
        raise SpecError("a proposal's name is lower case letters, digits and _, and starts with a letter")
    if not by:
        raise SpecError("say who raises it")
    path = os.path.join(PROPOSALS, f"{name}.proposal")
    if os.path.exists(path) or os.path.exists(os.path.join(PROPOSALS, "approved", f"{name}.proposal")):
        raise SpecError(f"there is already a proposal called '{name}'")
    result = check_draft(lines)
    if result["problems"]:
        raise SpecError("not added, because the lines have problems: " + "; ".join(result["problems"]))
    if not result["adds"] and not result["arrows_added"]:
        raise SpecError("these lines add nothing the universe does not already have")
    os.makedirs(PROPOSALS, exist_ok=True)
    why = " ".join(why.split())
    _write(path, f"== proposal {name}\n@from {by}\n" + (f"@why {why}\n" if why else "") + f"\n== universe\n{lines.strip()}\n")
    return {"name": name, "from": by, "adds": result["adds"], "version": result["version"], "file": os.path.relpath(path, HERE)}


def preview(name: str) -> dict:
    result = _apply(read_proposal(name))
    result.pop("files")
    return result


def approve(name: str, by: str) -> dict:
    p = read_proposal(name)
    result = _apply(p)
    if result["problems"]:
        raise SpecError("not approved, because the result has problems: " + "; ".join(result["problems"]))
    files = result.pop("files")
    for path, text in files.items():
        _write(path, text)
    done = os.path.join(PROPOSALS, "approved")
    os.makedirs(done, exist_ok=True)
    moved = os.path.join(done, os.path.basename(p["path"]))
    os.replace(p["path"], moved)
    result["approved_by"] = by
    result["commit"] = _commit(list(files) + [moved, p["path"]],
                               f"universe: add {name} (version {result['version'][1]})\n\n"
                               f"Approved by {by}. Proposed from {result['from']}.\n{result['why']}\n"
                               f"Adds: {', '.join(result['adds']) or 'no new nodes'}.")
    return result


def _commit(paths: list, message: str) -> str:
    def git(*args):
        return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True)
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        return "not committed: this folder is not a git repository. Run 'git init' once to keep the history."
    git("add", "-A", "--", *[os.path.relpath(p, HERE) for p in paths])
    made = git("commit", "-m", message)
    if made.returncode != 0:
        return "not committed: " + (made.stderr.strip() or made.stdout.strip())[:200]
    return git("rev-parse", "--short", "HEAD").stdout.strip()
