"""specc: the spec language, its graph, and the named questions on it."""
import os

from .lang import Graph, SpecError, check, parse

# The folder that holds universe/, connectors/ and proposals/. SPECC_ROOT points the tool at another one.
HERE = os.environ.get("SPECC_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(HERE, "universe", "payments.spec")


def load(path: str = DEFAULT) -> Graph:
    with open(path, encoding="utf-8") as fh:
        return parse(fh.read(), os.path.basename(path))
