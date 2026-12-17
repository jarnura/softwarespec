"""Command line.

  python3 -m specc check                 is the spec file well formed
  python3 -m specc stats                 how many of each kind
  python3 -m specc table authorize       a unit as a decision table
  python3 -m specc needs authorize       what a unit needs before it can run
  python3 -m specc outcomes authorize    where a unit lands, for every combination of options
  python3 -m specc machine               the state machine, transitions collapsed out
  python3 -m specc paths charged         every route to a state, and what each one needs
  python3 -m specc features              what each feature needs, and where it comes from
  python3 -m specc cypher                write viz/universe.cypher for Neo4j
                                         (add --connector airwallex to include its layer)

  python3 -m specc coverage airwallex    every state and feature, judged for one connector
  python3 -m specc questions airwallex   every unknown, as a question for the processor
  python3 -m specc connector airwallex   check one connector file, and list what it proposes
  python3 -m specc template stripe       print an empty connector file to fill from documentation
  python3 -m specc diff NAME OTHER       where two connector files disagree
  python3 -m specc pair prism airwallex --goal charged
                                         two connector files side by side: the names each has
                                         for the same node, and what only one of them has

  python3 -m specc drift                 which connector files the universe has moved past, and by how much
  python3 -m specc drift airwallex       the new lines one connector file has no verdict on yet
  python3 -m specc stamp airwallex       record that the file is checked against the universe as it is now

  python3 -m specc proposals             what processors have that the universe lacks
  python3 -m specc preview access_token  what one proposal would add, and what it changes
  python3 -m specc approve access_token --by YOUR_NAME
                                         write it into the universe, and commit
  python3 -m specc propose void --by YOUR_NAME --why "..." --lines FILE
                                         raise a proposal yourself: the spec lines in FILE join the queue

  python3 -m specc ui                    the app: universe, connectors, proposals and sources, in a browser
                                         (--port 8765 to change the port, --out FILE to write one file)

Add --format json for output a program can read, and --spec FILE to read another spec file.
"""
import argparse
import json
import os
import sys
from collections import Counter

from . import DEFAULT, HERE, SpecError, check, load, queries
from .cypher import export, export_connector
from . import connector as conn


def _table(t: dict) -> str:
    lines = [f"unit {t['unit']}", f"  from    {' | '.join(t['from'])}", f"  needs   {', '.join(t['needs']) or '-'}"]
    if t["accepts"]:
        lines.append(f"  accepts {', '.join(t['accepts'])}")
    lines += [f"  gives   {', '.join(t['gives']) or '-'}", ""]
    head = t["columns"] + ["then", "gives as well", ""]
    rows = []
    for r in t["rows"]:
        cells = [" | ".join(r["when"][a]) if r["when"][a] else "any" for a in t["columns"]]
        note = "" if r["caller_chooses"] else "maybe: the caller cannot choose this"
        rows.append(cells + [r["then"] or "(no state change)", ", ".join(r["gives"]), note])
    widths = [max(len(str(x[i])) for x in [head] + rows) for i in range(len(head))]
    for row in [head, ["-" * w for w in widths]] + rows:
        lines.append("  " + "  ".join(str(c).ljust(w) for c, w in zip(row, widths)).rstrip())
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="specc", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["check", "stats", "table", "needs", "outcomes", "machine", "paths",
                                        "features", "cypher", "coverage", "questions", "connector", "template", "diff", "pair", "drift", "stamp", "proposals", "preview", "approve", "propose", "ui"])
    ap.add_argument("name", nargs="?")
    ap.add_argument("other", nargs="?")
    ap.add_argument("--spec", default=DEFAULT)
    ap.add_argument("--format", choices=["text", "json"], default="text")
    ap.add_argument("--goal", help="with pair: only the nodes on the route to this state")
    ap.add_argument("--port", type=int, default=8765, help="with ui: the port to serve on")
    ap.add_argument("--out", help="with ui: write the page to this file and stop")
    ap.add_argument("--by", help="with approve: who approves. With propose: who raises it")
    ap.add_argument("--why", default="", help="with propose: what is missing, and where you saw it")
    ap.add_argument("--lines", help="with propose: a file holding the spec lines to add")
    ap.add_argument("--connector", action="append", default=[], help="with cypher: add this connector as a layer")
    args = ap.parse_args(argv)
    as_json = args.format == "json"

    def fail(message):
        sys.exit(json.dumps({"error": message}) if as_json else f"ERROR {message}")

    if args.command == "ui":
        from . import ui
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(ui.page(args.spec))
            print(f"wrote {args.out}")
        else:
            ui.serve(args.spec, args.port)
        return
    try:
        g = load(args.spec)
    except SpecError as e:
        fail(str(e))
    kind = {"needs": "Unit", "outcomes": "Unit", "table": "Unit", "paths": "State"}.get(args.command)
    if kind and (args.name not in g.nodes or g.nodes[args.name]["kind"] != kind):
        fail(f"Give a {kind.lower()}: {', '.join(g.of(kind))}")
    c, name = args.command, args.name
    if c == "propose":
        from . import review
        try:
            if not args.lines or not os.path.exists(args.lines):
                fail("Give the spec lines in a file: --lines FILE")
            with open(args.lines, encoding="utf-8") as fh:
                made = review.draft(name or "", args.by or "", args.why, fh.read())
        except SpecError as e:
            fail(str(e))
        print(json.dumps(made, indent=1) if as_json else
              f"proposal {made['name']} is in the queue ({made['file']}). It adds: {', '.join(made['adds']) or 'arrows only'}.\n"
              f"Nothing in the universe has changed. To look at it: python3 -m specc preview {made['name']}")
        return
    if c in ("drift", "stamp"):
        try:
            if c == "stamp":
                data = conn.stamp(g, name or "")
            else:
                data = conn.drift_of(g, name) if name else [conn.drift_of(g, n) for n in conn.names()]
        except SpecError as e:
            fail(str(e))
        if as_json:
            print(json.dumps(data, indent=1))
        elif c == "stamp":
            print(f"{data['connector']} is now checked against universe version {data['universe']} (was {data['was']}).")
        elif name:
            print((f"{name} was checked against universe version {data['checked']}." if data["checked"] else
                   f"{name} records no universe version yet.") + f" The universe is at version {data['universe']}.")
            if not data["drift"]:
                print("No drift: nothing new to answer, and no route changed.")
            by = {}
            for line in data["lines"]:
                by.setdefault((line["since"], line["proposal"]), []).append(line["line"])
            if data["lines"]:
                print(f"\n{len(data['lines'])} new lines have no verdict yet:")
            for (since, proposal), lines in sorted(by.items(), key=lambda kv: kv[0][0]):
                print(f"  version {since}" + (f", from proposal {proposal}" if proposal else ""))
                for line in lines:
                    print(f"    {line}")
            if data["routes"]:
                print(f"\n{len(data['routes'])} routes changed:")
            for r in data["routes"]:
                was = f"was {r['was']['verdict']}" if r["was"] else "new"
                print(f"  {r['state']:<24} {r['verdict']:<10} ({was})  {' > '.join(r['run'])}")
            if data["lines"]:
                print(f"\nGive each line a verdict in connectors/{name}.spec, then: python3 -m specc stamp {name}")
            elif data["checked"] < data["universe"]:
                print(f"\nEvery new line has a verdict. To record it: python3 -m specc stamp {name}")
        else:
            for d in data:
                mark = "drift" if d["drift"] else "up to date"
                detail = (f"{len(d['lines'])} lines to answer, {len(d['routes'])} routes changed" if d["drift"]
                          else "nothing new to answer")
                checked = f"checked against version {d['checked']}" if d["checked"] else "no version recorded"
                print(f"  {d['connector']:<16} {mark:<11} {checked}, universe at {d['universe']}: {detail}")
        return
    if c in ("proposals", "preview", "approve"):
        from . import review
        try:
            if c == "proposals":
                data = review.pending(g)
            elif c == "preview":
                data = review.preview(name or "")
            else:
                if not args.by:
                    fail("Say who approves: --by YOUR_NAME")
                data = review.approve(name or "", args.by)
        except SpecError as e:
            fail(str(e))
        if as_json:
            print(json.dumps(data, indent=1))
        elif c == "proposals":
            print(f"{len(data)} things connector files have that the universe has no node for\n")
            for r in data:
                mark = "draft ready" if r["draft"] else "no draft yet"
                print(f"  {r['proposal']:<22} from {r['from']:<12} [{mark}]\n      {r['note']}")
        else:
            print(f"proposal {data['name']}, from {data['from']}\n  why: {data['why']}\n")
            print("  It adds these lines to the universe:\n")
            print("\n".join("      " + l for l in data["lines"].splitlines()))
            print(f"\n  New nodes: " + ", ".join(f"{n} ({k})" for n, k in data["adds"].items()))
            print(f"  New arrows: {data['arrows_added']}.  Universe version {data['version'][0]} -> {data['version'][1]}")
            for cname, e in data["effects"].items():
                print(f"\n  What changes for {cname}:")
                for state, after in e["after"].items():
                    before = e["before"].get(state)
                    if before != after:
                        was = f"{before['verdict']}: {' > '.join(before['run'])}" if before else "new"
                        print(f"      {state:<24} {was}\n      {'':<24} -> {after['verdict']}: {' > '.join(after['run'])}")
            for x in data["problems"]:
                print("  PROBLEM", x)
            if c == "approve":
                print(f"\n  Approved by {data['approved_by']}. Commit: {data['commit']}")
            else:
                print("\n  Nothing has been changed. To accept it: python3 -m specc approve "
                      f"{data['name']} --by YOUR_NAME")
        return
    if c == "template":
        if not name:
            fail("Give the connector's name: python3 -m specc template stripe")
        print(conn.template(g, name))
        return
    if c in ("coverage", "questions", "connector", "diff", "pair"):
        try:
            who = conn.load_connector(name or "", g)
        except SpecError as e:
            fail(str(e))

    if c == "pair":
        try:
            data = conn.pair(g, who, conn.load_connector(args.other or "", g), args.goal)
        except SpecError as e:
            fail(str(e))
        if as_json:
            print(json.dumps(data, indent=1))
            return
        a, b = data["first"], data["second"]
        if data["route"]:
            r = data["route"]
            print(f"{a} and {b} on the route to {data['goal']}: {' > '.join(r['run'])}")
            print(f"  {b}: {r[b]}    {a}: {r[a]}\n")
        titles = {"pair": f"Both have it. Each line is one line of the translation between {a} and {b}.",
                  "only first": f"Only {a} has it.", "only second": f"Only {b} has it.",
                  "neither": "Neither has it.", "open": "Not settled: at least one side is unknown."}
        for status, title in titles.items():
            rows = [r for r in data["rows"] if r["status"] == status]
            if not rows:
                continue
            print(f"{title}  ({len(rows)})")
            if status == "open":
                for r in rows:
                    print(f"  {r['slot']:<36} {a}: {r['first']['verdict']:<12} {b}: {r['second']['verdict']}")
            else:
                w = max(len(r["first"]["name"] or "-") for r in rows)
                for r in rows:
                    print(f"  {r['slot']:<36} {(r['first']['name'] or '-'):<{w}}   {r['second']['name'] or '-'}")
            print()
        for cname, names in data["outside"].items():
            print(f"{cname} has these and the universe has no node for them: {', '.join(names) or 'nothing'}")
        return
    if c == "diff":
        try:
            second = conn.load_connector(args.other or "", g)
        except SpecError as e:
            fail(str(e))
        left, right = name, args.other
        rows = [{"slot": r["slot"], left: r["first"], right: r["second"]} for r in conn.diff(who, second, g)]
        if as_json:
            print(json.dumps(rows, indent=1))
        else:
            print(f"{len(rows)} slots differ between {left} and {right}\n")
            for r in rows:
                print(f"  {r['slot']:<40} {left}: {r[left]:<12} {right}: {r[right]}")
        return
    if c == "coverage":
        data = conn.coverage(g, who)
    elif c == "questions":
        data = conn.questions(g, who)
    elif c == "connector":
        data = {"connector": who.name, "verdicts": {k: v["verdict"] for k, v in who.verdicts.items()},
                "problems": conn.check_connector(who), "outside": who.outside}
    elif c == "check":
        data = {"nodes": len(g.nodes), "arrows": len(g.arrows), "problems": check(g)}
    elif c == "stats":
        data = {"nodes": dict(Counter(d["kind"] for d in g.nodes.values())),
                "arrows": dict(Counter(a[0] for a in g.arrows))}
    elif c == "cypher":
        out = os.path.join(HERE, "viz", "universe.cypher")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(export(g))
            for cname in args.connector:
                try:
                    fh.write(export_connector(conn.load_connector(cname, g)))
                except SpecError as e:
                    fail(str(e))
        data = {"wrote": out, "layers": ["universe"] + args.connector}
    else:
        fn = getattr(queries, {"machine": "state_machine"}.get(c, c))
        data = fn(g, name) if kind else fn(g)

    if as_json:
        print(json.dumps(data, indent=1))
    elif c == "check":
        for p in data["problems"]:
            print("PROBLEM", p)
        print(f"{data['nodes']} nodes, {data['arrows']} arrows, {len(data['problems'])} problems")
    elif c == "stats":
        for group in ("nodes", "arrows"):
            for k, n in data[group].items():
                print(f"  {k:<12}{n:>4}")
            print(f"  {'all ' + group:<12}{sum(data[group].values()):>4}\n")
    elif c == "cypher":
        print(f"wrote {data['wrote']} ({', '.join(data['layers'])})")
    elif c == "table":
        print(_table(data))
    elif c == "needs":
        print(f"{name} can start from: {' | '.join(data['from'])}")
        print("It needs all of:")
        for a, options in data["needs"].items():
            print(f"  {a}" + (", exactly one of:" if options else ""))
            for o, extra in options.items():
                print(f"      {o}" + (f"   (needs {', '.join(extra)})" if extra else ""))
        if data["accepts"]:
            print("It accepts: " + ", ".join(data["accepts"]))
        print("It can give: " + (", ".join(data["gives"]) or "nothing"))
    elif c == "outcomes":
        for row in data:
            print(", ".join(row["picked"].values()) or "(no options matter)")
            for l in row["lands"]:
                who = "" if l["chosen_by"] == "caller" else "   [maybe: the caller cannot choose this]"
                print(f"    {l['transition']:<16} -> {l['target'] or '(no state change)':<24}{who}")
    elif c == "machine":
        for a, u, b in data:
            print(f"  {a:<24} --{u}--> {b}")
    elif c == "paths":
        print(f"{len(data)} routes to {name}\n")
        for i, p in enumerate(data, 1):
            print(f"{i}. " + " > ".join(f"{s['unit']} ({s['transition']})" for s in p["steps"]))
            print("     states   " + " > ".join([p["steps"][0]["from"]] + [s["to"] for s in p["steps"]]))
            for a, v in p["options"].items():
                print(f"     when     {a} is {' | '.join(v)}" if not g.nodes[v[0]].get("condition") else f"     when     {' | '.join(v)}")
            for s in p["caller_supplies"]:
                alt = f", or run {' / '.join(s['or_produced_by'])} first" if s["or_produced_by"] else ""
                print(f"     supply   {s['value']} for {s['for']}{alt}")
    elif c == "features":
        for r in data:
            by = "; ".join(f"{u} ({', '.join(ts)})" for u, ts in r["produced_by"].items()) or "nothing yet"
            print(f"{r['feature']} needs {r['needs']}, given by {by}")
    elif c == "coverage":
        print(f"{data['connector']}\n")
        for state, goal in data["goals"].items():
            print(f"  {goal['verdict'].upper():<10} {state}")
            for r in goal["routes"]:
                print(f"      {r['verdict']:<10} {' > '.join(r['run'])}")
                for f in r["findings"]:
                    if f["status"] != "supported":
                        print(f"          {'?' if f['status'] == 'unknown' else 'x'} {f['node']}: {f['why']}")
        print()
        for feat, v in data["features"].items():
            needs = ", ".join(f"{n['needs']} ({n['status']})" for n in v["needs"])
            print(f"  {v['verdict'].upper():<14} feature {feat}: needs {needs}")
    elif c == "questions":
        print(f"{len(data)} questions for {name}\n")
        for i, q in enumerate(data, 1):
            print(f"{i}. {q['question']}\n     why:  {q['why']}" + (f"\n     note: {q['note']}" if q["note"] else ""))
    elif c == "connector":
        counts = Counter(data["verdicts"].values())
        print(f"{data['connector']}: " + ", ".join(f"{n} {v}" for v, n in counts.items()))
        for p in data["problems"]:
            print("PROBLEM", p)
        if data["outside"]:
            print("\nIt has these, and the universe has no node for them (proposals for the universe):")
            for o, e in data["outside"].items():
                print(f"  {o}" + (f": {e['meta']['note']}" if e.get("meta", {}).get("note") else ""))
    if c in ("check", "connector") and data["problems"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
