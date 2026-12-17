"""Write a graph as a Cypher script for Neo4j. Neo4j is a view; the spec file is the source."""
from .lang import Graph


def _q(value) -> str:
    return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'") + "'"


def export(g: Graph) -> str:
    lines = ["// Generated from the spec file. Do not edit: change the spec and export again.",
             "// WARNING: the next statement deletes everything in the database it is loaded into.",
             "MATCH (n) DETACH DELETE n;"]
    for name, d in g.nodes.items():
        labels = d["kind"] + (":Condition" if d.get("condition") else "")
        props = {"name": name, **{k: v for k, v in d.items() if k not in ("kind", "condition", "meta")},
                 **{k: v for k, v in d.get("meta", {}).items() if k != "name"}}
        lines.append(f"CREATE (:{labels} {{" + ", ".join(f"{k}: {_q(v)}" for k, v in props.items()) + "});")
    for kind, a, b in g.arrows:
        lines.append(f"MATCH (a {{name: {_q(a)}}}), (b {{name: {_q(b)}}}) CREATE (a)-[:{kind}]->(b);")
    return "\n".join(lines) + "\n"


def export_connector(c) -> str:
    """One connector as a layer: a Connector node and a SAYS arrow to each universe node it judges.
    Deleting the Connector node removes the whole layer and leaves the universe as it was."""
    lines = [f"CREATE (:Connector {{name: {_q(c.name)}}});"]
    for key, e in c.verdicts.items():
        node = key[6:] if key.startswith("gives ") else key
        props = {"verdict": e["verdict"], "about": "gives" if key.startswith("gives ") else "node",
                 **e.get("meta", {}), "evidence": "; ".join(v["url"] for v in e.get("evidence", []))}
        body = ", ".join(f"{k}: {_q(v)}" for k, v in props.items() if v)
        lines.append(f"MATCH (c:Connector {{name: {_q(c.name)}}}), (n {{name: {_q(node)}}}) "
                     f"CREATE (c)-[:SAYS {{{body}}}]->(n);")
    return "\n".join(lines) + "\n"
