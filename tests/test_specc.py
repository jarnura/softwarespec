import json, os, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The tests run on a frozen copy of the files, so approving a proposal never breaks them.
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "v1")
os.environ["SPECC_ROOT"] = FIXTURE
sys.path.insert(0, ROOT)
from collections import Counter
from specc import DEFAULT, SpecError, check, load, parse, queries
from specc.cypher import export
from specc.lang import structure

G = load()
UNIT = "arg a: x | y\narg b: p | q\nunit u\n  from s\n"


class Language(unittest.TestCase):
    def test_the_universe_file(self):
        kinds = Counter(d["kind"] for d in G.nodes.values())
        self.assertEqual(dict(kinds), {"Arg": 11, "Option": 9, "Unit": 4, "State": 7, "Transition": 11, "Feature": 1})
        self.assertEqual({a[0] for a in G.arrows},
                         {"SOURCE", "VIA", "TARGET", "ALL_OF", "ONE_OF", "SELECTS", "PRODUCES"})
        self.assertEqual(check(G), [])

    def test_removing_every_at_line_leaves_the_graph_unchanged(self):
        with open(DEFAULT, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("@note", text)
        bare = "\n".join(l for l in text.splitlines() if not l.strip().startswith("@"))
        self.assertEqual(structure(parse(bare)), structure(G))
        self.assertEqual(G.nodes["authorize"]["meta"]["note"], "Asks the processor to approve a payment.")

    def test_is_points_at_an_option_that_exists(self):
        g = parse(UNIT + "  when a is x | y\n   and b is p\n  then t\n")
        self.assertEqual(sorted(g.into("u.1", "SELECTS")), ["p", "x", "y"])
        with self.assertRaisesRegex(SpecError, "not an option of a"):
            parse(UNIT + "  when a is p\n  then t\n")
        with self.assertRaisesRegex(SpecError, "appears twice"):
            parse(UNIT + "  when a is x\n   and a is y\n  then t\n")

    def test_a_comparison_makes_a_condition_node_that_reads_the_other_value(self):
        name = "capture_amount < authorized_amount"
        self.assertTrue(G.nodes[name]["condition"])
        self.assertEqual(G.out(name, "ONE_OF"), ["capture_amount"])
        self.assertEqual(G.into(name, "ALL_OF"), ["authorized_amount"])
        self.assertEqual(G.out(name, "SELECTS"), ["capture.2"])

    def test_mistakes_are_refused_with_the_line(self):
        for text, expect in [("widget u\n", "line 1"), (UNIT + "  then t\n", "needs a 'when'"),
                             (UNIT + "  when a is x\n  maybe t\n", "after 'when'"),
                             (UNIT + "  when a is x\n", "no 'then'"), ("@note hello\n", "indented")]:
            with self.assertRaisesRegex(SpecError, expect):
                parse(text)

    def test_two_when_blocks_of_one_unit_may_not_overlap(self):
        g = parse(UNIT + "  when a is x\n  then t\n  when b is p\n  then v\n")
        self.assertTrue(any("overlap" in p for p in check(g)))
        g = parse(UNIT + "  when a is x\n  then t\n  when a is y\n  then v\n  maybe w\n")
        self.assertFalse(any("overlap" in p for p in check(g)))

    def test_a_transition_back_to_its_from_state_is_a_problem(self):
        self.assertTrue(any("lands back" in p for p in check(parse("unit u\n  from s\n  maybe s\n"))))

    def test_gives_on_top_is_every_transition_and_gives_below_is_one(self):
        for t in G.out("authorize", "VIA"):
            self.assertIn("connector_transaction_id", G.out(t, "PRODUCES"))
        self.assertEqual(sorted(G.into("network_code", "PRODUCES")), ["authorize.1", "authorize.2"])
        self.assertEqual(G.out("create_order.1", "TARGET"), [])
        self.assertEqual(G.out("create_order.1", "PRODUCES"), ["order_id"])

    def test_accepts_is_an_optional_argument(self):
        g = parse("unit u\n  from s\n  needs a\n  accepts b\n  maybe t\n")
        self.assertEqual(queries.needs(g, "u")["accepts"], ["b"])
        self.assertEqual(g.into("u", "ALL_OF"), ["a"])


class Questions(unittest.TestCase):
    def test_authorize_has_six_combinations_and_maybe_is_always_possible(self):
        rows = queries.outcomes(G, "authorize")
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual({l["target"] for l in row["lands"] if l["chosen_by"] == "processor"}, {"pending", "failed"})
            chosen = [l["target"] for l in row["lands"] if l["chosen_by"] == "caller"]
            want = ("authentication_pending" if row["picked"]["authentication_type"] == "three_ds"
                    else "charged" if row["picked"]["capture_method"] == "automatic" else "authorized")
            self.assertEqual(chosen, [want])

    def test_a_choice_made_at_authorize_decides_where_get_status_lands(self):
        rows = {r["picked"]["capture_method"]: [l["target"] for l in r["lands"] if l["chosen_by"] == "caller"]
                for r in queries.outcomes(G, "get_status")}
        self.assertEqual(rows, {"automatic": ["charged"], "manual": ["authorized"], "manual_multiple": ["authorized"]})

    def test_the_table_view_has_one_row_per_transition(self):
        t = queries.table(G, "authorize")
        self.assertEqual(t["gives"], ["connector_transaction_id"])
        self.assertEqual([r["then"] for r in t["rows"]],
                         ["charged", "authorized", "authentication_pending", "pending", "failed"])
        self.assertEqual(t["rows"][2]["when"], {"authentication_type": ["three_ds"], "capture_method": None})
        self.assertEqual([r["caller_chooses"] for r in t["rows"]], [True, True, True, False, False])

    def test_paths_to_charged(self):
        rows = queries.paths(G, "charged")
        self.assertEqual(len(rows), 4)
        manual = [p for p in rows if [s["unit"] for s in p["steps"]] == ["authorize", "capture"]][0]
        supplied = [s["value"] for s in manual["caller_supplies"]]
        self.assertEqual(supplied, ["amount", "payment_method_details", "capture_amount"])   # the rest was given earlier

    def test_a_feature_is_a_goal_on_the_side(self):
        self.assertEqual(queries.features(G), [{"feature": "network_feature", "needs": "network_code",
                                                "produced_by": {"authorize": ["authorize.1", "authorize.2"]}}])

    def test_export_and_json_output(self):
        text = export(G)
        self.assertEqual(text.count("CREATE (:"), len(G.nodes))
        self.assertEqual(text.count("-[:"), len(G.arrows))
        out = subprocess.run([sys.executable, "-m", "specc", "table", "capture", "--format", "json"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["from"], ["authorized"])


from specc import connector as conn

AIRWALLEX = conn.load_connector("airwallex", G)
SUPPORT_ALL = """connector other
create_order: unsupported
authorize: supported
capture: supported
get_status: unknown
order is without_order: supported
capture_method is automatic: supported
capture_method is manual: unsupported
capture_method is manual_multiple: unsupported
authentication_type is no_three_ds: supported
capture_amount = authorized_amount: supported
gives network_code: unsupported
"""


class Connectors(unittest.TestCase):
    def test_a_connector_cannot_add_to_the_universe(self):
        for line, expect in [("refund: supported", "cannot add one"), ("order is maybe: supported", "no option"),
                             ("gives amount: supported", "nothing in the universe gives"),
                             ("authorize: fine", "write 'NODE: supported'")]:
            with self.assertRaisesRegex(SpecError, expect):
                conn.parse_connector("connector x\n" + line + "\n", G)
        before = structure(G)
        conn.coverage(G, AIRWALLEX)
        self.assertEqual(structure(G), before)

    def test_a_claim_needs_evidence_and_unknown_does_not(self):
        self.assertEqual(conn.check_connector(AIRWALLEX), [])
        c = conn.parse_connector("connector x\nauthorize: supported\ncapture: unknown\n", G)
        self.assertEqual(conn.check_connector(c), ["authorize: supported has no @evidence line"])

    def test_airwallex_needs_an_order_first(self):
        cov = conn.coverage(G, AIRWALLEX)
        verdicts = {state: g["verdict"] for state, g in cov["goals"].items()}
        self.assertEqual(verdicts.pop("partially_captured"), "unknown")       # the pages do not confirm partial capture
        self.assertEqual(set(verdicts.values()), {"buildable"})
        direct = cov["goals"]["charged"]["routes"][0]
        self.assertEqual(direct["run"], ["create_order", "authorize"])
        self.assertEqual(cov["features"]["network_feature"]["verdict"], "unknown")
        qs = conn.questions(G, AIRWALLEX)
        self.assertEqual([q["node"] for q in qs], ["capture_amount < authorized_amount", "gives network_code"])

    def test_the_template_has_every_slot_and_two_files_can_be_compared(self):
        form = conn.parse_connector(conn.template(G, "new"), G)
        self.assertEqual(len(form.verdicts), len(conn.slots(G)))
        self.assertEqual(set(v["verdict"] for v in form.verdicts.values()), {"unknown"})
        old = conn.load_connector("airwallex_old", G)
        self.assertIn({"slot": "capture_amount < authorized_amount", "first": "unknown", "second": "supported"},
                      conn.diff(AIRWALLEX, old, G))

    def test_another_connector_gets_different_verdicts_from_the_same_universe(self):
        other = conn.parse_connector(SUPPORT_ALL, G)
        cov = conn.coverage(G, other)
        direct = cov["goals"]["charged"]["routes"][0]
        self.assertEqual((direct["verdict"], direct["run"]), ("buildable", ["authorize"]))     # no order needed
        self.assertEqual(cov["goals"]["authorized"]["verdict"], "blocked")                     # no manual capture
        self.assertEqual(cov["goals"]["authentication_pending"]["verdict"], "unknown")         # 3DS not stated
        self.assertEqual(cov["features"]["network_feature"]["verdict"], "not available")
        self.assertEqual(cov["goals"]["charged"]["verdict"], "buildable")                      # the feature does not block it
        asked = [q["node"] for q in conn.questions(G, other)]
        self.assertIn("three_ds", asked)
        self.assertIn("get_status", asked)

    def test_things_outside_the_universe_are_proposals(self):
        self.assertIn("access_token", AIRWALLEX.outside)
        self.assertEqual(len(AIRWALLEX.outside), 8)
        self.assertNotIn("access_token", G.nodes)


class ReviewQueue(unittest.TestCase):
    def test_the_queue_lists_what_connectors_have_outside_the_universe(self):
        from specc import review
        rows = {r["proposal"]: r for r in review.pending(G)}
        self.assertEqual(len(rows), 9)                      # eight from airwallex, one from the contract overlay
        self.assertEqual(rows["address"]["from"], "contract")
        self.assertTrue(rows["access_token"]["draft"])
        self.assertFalse(rows["next_action"]["draft"])

    def test_a_preview_changes_nothing_and_shows_the_effect(self):
        from specc import review
        before = open(DEFAULT, encoding="utf-8").read()
        r = review.preview("access_token")
        self.assertEqual(open(DEFAULT, encoding="utf-8").read(), before)
        self.assertEqual(r["problems"], [])
        self.assertEqual(r["version"], [1, 2])
        self.assertEqual(r["adds"]["create_access_token"], "Unit")
        self.assertEqual(r["effects"]["airwallex"]["after"]["charged"]["run"],
                         ["create_access_token", "create_order", "authorize"])

    def test_approval_writes_the_universe_moves_the_draft_and_commits(self):
        import shutil, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            copy = os.path.join(tmp, "v2")
            shutil.copytree(FIXTURE, copy)
            run = lambda *a: subprocess.run(a, cwd=copy, capture_output=True, text=True)
            run("git", "init", "-q")
            run("git", "-c", "user.name=t", "-c", "user.email=t@example.com", "add", "-A")
            run("git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "start")
            env = dict(os.environ, SPECC_ROOT=copy, PYTHONPATH=ROOT, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
            out = subprocess.run([sys.executable, "-m", "specc", "approve", "access_token", "--by", "tester",
                                  "--format", "json"], cwd=ROOT, capture_output=True, text=True, env=env)
            data = json.loads(out.stdout)
            self.assertRegex(data["commit"], r"^[0-9a-f]{7,}$")
            log = run("git", "log", "--format=%s%n%b", "-1").stdout
            self.assertIn("universe: add access_token (version 2)", log)
            self.assertIn("Approved by tester", log)
            self.assertTrue(os.path.exists(os.path.join(copy, "proposals", "approved", "access_token.proposal")))
            check = subprocess.run([sys.executable, "-m", "specc", "check"], cwd=ROOT, capture_output=True, text=True, env=env)
            self.assertIn("0 problems", check.stdout)
            conn_out = subprocess.run([sys.executable, "-m", "specc", "connector", "airwallex", "--format", "json"],
                                      cwd=ROOT, capture_output=True, text=True, env=env)
            after = json.loads(conn_out.stdout)
            self.assertNotIn("access_token", after["outside"])
            self.assertEqual(after["verdicts"]["create_access_token"], "supported")
            self.assertEqual(run("git", "status", "--porcelain").stdout.strip(), "")


class TwoOverlays(unittest.TestCase):
    def test_evidence_in_a_file_is_opened_and_every_name_looked_for(self):
        contract = conn.load_connector("contract", G)
        self.assertEqual(conn.check_connector(contract), [])
        bad = conn.parse_connector("connector x\nauthorize: supported\n  @evidence contract/messages.txt :: NoSuchName\n"
                                   "capture: supported\n  @evidence contract/missing.txt :: x\n", G)
        problems = conn.check_connector(bad)
        self.assertIn("authorize: 'NoSuchName' is not in contract/messages.txt", problems)
        self.assertTrue(any("is neither" in p for p in problems))

    def test_two_overlays_on_one_node_give_one_line_of_the_translation(self):
        contract = conn.load_connector("contract", G)
        data = conn.pair(G, contract, AIRWALLEX, "charged")
        self.assertEqual(data["route"], {"run": ["create_order", "authorize"], "contract": "buildable", "airwallex": "buildable"})
        rows = {r["slot"]: r for r in data["rows"]}
        self.assertEqual(rows["authorize"]["status"], "pair")
        self.assertEqual((rows["authorize"]["first"]["name"], rows["authorize"]["second"]["name"]),
                         ("PaymentService.Authorize", "confirm a payment intent"))
        self.assertEqual(rows["gives order_id"]["first"]["name"], "connector_order_id")
        self.assertNotIn("capture", rows)                                       # not on this route
        everything = {r["slot"]: r["status"] for r in conn.pair(G, contract, AIRWALLEX)["rows"]}
        self.assertEqual(everything["order is without_order"], "only first")    # the contract allows it, airwallex does not
        self.assertEqual(everything["capture"], "open")                         # the small overlay is silent on it
        self.assertEqual(data["outside"]["contract"], ["address"])


class HomePage(unittest.TestCase):
    def test_the_page_carries_everything_it_shows(self):
        from specc import ui
        d = ui.data()
        self.assertIn(["initiated", "authorize", "charged"], [list(m) for m in d["machine"]])
        self.assertEqual(d["units"]["authorize"]["table"]["rows"][0]["then"], "charged")
        self.assertIn("order_id", d["units"]["authorize"]["takes"])                 # through the option with_order
        self.assertEqual(d["connectors"]["airwallex"]["coverage"]["goals"]["charged"]["verdict"], "buildable")
        self.assertEqual(d["connectors"]["airwallex"]["verdicts"]["authorize"]["their_name"], "confirm a payment intent")
        self.assertEqual(d["graph"]["nodes"]["authorize"]["kind"], "Unit")
        self.assertIn(["SOURCE", "initiated", "authorize"], d["graph"]["arrows"])

    def test_the_queue_and_the_sources_come_from_the_files(self):
        from specc import ui
        d = ui.data()
        waiting = {p["proposal"]: p for p in d["proposals"]["waiting"]}
        self.assertEqual(waiting["access_token"]["preview"]["version"], [1, 2])
        self.assertEqual(waiting["access_token"]["verdicts"]["airwallex"]["create_access_token"], "supported")
        self.assertNotIn("preview", waiting["next_action"])                          # no draft, so nothing to preview
        self.assertIn("consequences", waiting["access_token"]["preview"])
        self.assertIn("unit authorize", d["language"]["example"])                    # the cheat sheet comes from the README
        kinds = {s["address"]: s["kind"] for s in d["sources"]}
        self.assertEqual(kinds["contract/messages.txt"], "file")
        self.assertTrue(any(k == "link" for k in kinds.values()))
        used = {s["address"]: s for s in d["sources"]}["contract/messages.txt"]
        self.assertEqual(used["connectors"], ["contract"])

    def test_a_connector_is_mapped_against_the_base_one(self):
        from specc import ui
        old = ui.BASE
        ui.BASE = "contract"
        try:
            m = ui.data()["connectors"]["airwallex"]["mapping"]
        finally:
            ui.BASE = old
        rows = {r["slot"]: r["status"] for r in m["rows"]}
        self.assertEqual((m["against"], rows["authorize"], rows["order is without_order"]), ("contract", "pair", "only first"))
        self.assertIn("authorize", m["goals"]["charged"])
        self.assertNotIn("capture", m["goals"]["charged"])

    def test_the_page_is_one_file_with_tokens_for_light_and_dark(self):
        from specc import ui
        html = ui.page()
        for mark in ("__DATA__", "__LIBRARY__", "__TOKENS__", "__STYLES__", "__APP__"):
            self.assertNotIn(mark, html)
        self.assertIn("Cytoscape Consortium", html)                                  # the drawing library travels inside the page
        self.assertIn('"version": 1', html)
        tokens = open(os.path.join(ROOT, "specc", "web", "tokens.css"), encoding="utf-8").read()
        light, dark = tokens.split('[data-theme="dark"]')
        import re
        names = lambda text: set(re.findall(r"(--(?:bg|surface|line|text|accent|ok|warn|bad|g)[a-z0-9-]*):", text))
        self.assertEqual(names(light) - names(dark), set())                           # every colour has a dark value
        for name in ("app.css", "app.js", "map.js"):
            text = open(os.path.join(ROOT, "specc", "web", name), encoding="utf-8").read()
            self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", text), [], name)      # no page uses a raw colour


VOID = "unit void\n  from authorized\n  needs connector_transaction_id\n\n  maybe voided\n  maybe failed\n"


class RaisedByAPerson(unittest.TestCase):
    def test_the_map_has_a_spring_for_every_kind_of_arrow_the_language_writes(self):
        import re
        from specc import lang
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        kinds = set(re.findall(r'g\.arrow\("([A-Z_]+)"', open(lang.__file__).read())) | {"ALL_OF", "ACCEPTS"}
        springs = re.search(r"const REST = \{([^}]*)\}", open(os.path.join(here, "specc", "web", "map.js")).read()).group(1)
        self.assertEqual(kinds - set(re.findall(r"([A-Z_]+):", springs)), {"SOURCE"})      # SOURCE joins two big nodes, which never move

    def test_what_a_connector_listed_as_outside_leaves_that_list_once_it_is_a_node(self):
        from specc import review
        p = {"name": "addresses", "meta": {"from": "contract"}, "universe": "arg address\nunit authorize\n  accepts address\n",
             "connectors": {"contract": "# no new verdicts\n"}}
        after = review._apply(p)["files"][os.path.join(review.CONNECTORS, "contract.spec")]
        self.assertNotIn("outside address", after)                                 # the proposal is not called address, yet address is now inside

    def test_lines_are_checked_before_they_are_a_proposal_and_nothing_is_written(self):
        from specc import review
        before = sorted(os.listdir(review.PROPOSALS))
        r = review.check_draft(VOID)
        self.assertEqual((r["problems"], r["version"], r["adds"]["voided"], r["adds"]["void"]), ([], [1, 2], "State", "Unit"))
        asked = r["consequences"]["airwallex"]
        self.assertEqual([(s["state"], s["new"], s["verdict"], s["run"][-1]) for s in asked["states"]], [("voided", True, "unknown", "void")])
        self.assertEqual(len(asked["questions"]), 1)                              # does it have a call for void
        with self.assertRaisesRegex(SpecError, "^line 2: under a unit"):          # the error names the proposal's own line
            review.check_draft("unit void\n  frm authorized\n")
        self.assertEqual(sorted(os.listdir(review.PROPOSALS)), before)

    def test_a_person_adds_to_the_queue_and_the_universe_is_untouched(self):
        import shutil, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            copy = os.path.join(tmp, "v2")
            shutil.copytree(FIXTURE, copy)
            env = dict(os.environ, SPECC_ROOT=copy, PYTHONPATH=ROOT)
            lines = os.path.join(tmp, "void.spec")
            with open(lines, "w", encoding="utf-8") as fh:
                fh.write(VOID)
            run = lambda *a: subprocess.run([sys.executable, "-m", "specc", *a], cwd=ROOT, capture_output=True, text=True, env=env)
            universe = open(os.path.join(copy, "universe", "payments.spec"), encoding="utf-8").read()
            made = json.loads(run("propose", "void", "--by", "Asha", "--why", "seen in research", "--lines", lines, "--format", "json").stdout)
            self.assertEqual((made["name"], made["from"], made["version"]), ("void", "Asha", [1, 2]))
            self.assertEqual(open(os.path.join(copy, "universe", "payments.spec"), encoding="utf-8").read(), universe)
            queue = {r["proposal"]: r for r in json.loads(run("proposals", "--format", "json").stdout)}
            self.assertEqual((queue["void"]["from"], queue["void"]["person"], queue["void"]["draft"]), ("Asha", True, True))
            self.assertIn("already a proposal", run("propose", "void", "--by", "Asha", "--lines", lines).stderr)
            self.assertIn("lower case", run("propose", "Void!", "--by", "Asha", "--lines", lines).stderr)
            done = json.loads(run("approve", "void", "--by", "Asha", "--format", "json").stdout)       # the same person may approve, for now
            self.assertEqual(done["version"], [1, 2])
            self.assertIn("unit void", open(os.path.join(copy, "universe", "payments.spec"), encoding="utf-8").read())

    def test_only_a_page_the_running_tool_served_can_ask_it_to_write(self):
        import threading, urllib.request, urllib.error, re as _re
        from http.server import HTTPServer
        from specc import ui
        box = {}
        real = HTTPServer.serve_forever
        def grab(server, *a, **k):                       # start it on any free port, in the background
            box["server"] = server
            real(server, *a, **k)
        HTTPServer.serve_forever = grab
        try:
            t = threading.Thread(target=lambda: ui.serve(port=0), daemon=True)
            import io, contextlib
            with contextlib.redirect_stdout(io.StringIO()):
                t.start()
                while "server" not in box:
                    pass
            port = box["server"].server_address[1]
            html = urllib.request.urlopen(f"http://127.0.0.1:{port}/").read().decode()
            token = _re.search(r'"token": "([^"]+)"', html).group(1)
            def post(path, body, tok):
                req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                             headers={"Content-Type": "application/json", **({"X-Specc-Token": tok} if tok else {})})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())
            self.assertEqual(post("/api/check", {"lines": VOID}, None)[0], 403)
            self.assertEqual(post("/api/check", {"lines": VOID}, "guess")[0], 403)
            status, answer = post("/api/check", {"lines": VOID}, token)
            self.assertEqual((status, answer["ok"], answer["result"]["adds"]["void"]), (200, True, "Unit"))
            status, answer = post("/api/check", {"lines": "banana"}, token)
            self.assertEqual((answer["ok"], answer["error"][:7]), (False, "line 1:"))
        finally:
            HTTPServer.serve_forever = real
            box["server"].shutdown()


class Drift(unittest.TestCase):
    """The universe file keeps its history, a connector file records the version it was checked against,
    and the difference between the two is drift."""
    TWO = ("version 1\nunit u\n  from s\n  needs a\n  gives v\n\n  maybe t\n\n"
           "version 2\n  @proposal more\narg b: x | y\nunit u\n  needs b\n")

    def test_everything_under_a_version_line_came_in_at_that_version(self):
        from specc import lang
        g = parse(self.TWO)
        self.assertEqual((g.version, g.since["u"], g.since["x"], g.versions[2]), (2, 1, 2, {"proposal": "more"}))
        self.assertEqual(g.since[("PRODUCES", "u.1", "v")], 1)                    # written at 1, though it is resolved at the end
        self.assertNotIn("b", parse(lang.at(self.TWO, 1)).nodes)                  # the universe as it was at version 1
        with self.assertRaisesRegex(SpecError, "must be a larger number"):
            parse(self.TWO + "version 2\n")

    def test_a_line_is_drift_when_it_is_newer_than_the_file_and_has_no_verdict(self):
        g = parse(self.TWO)
        text = "connector c\n  @universe 1\nu: supported\n  @evidence https://x.example/a :: u\n"
        d = conn.drift(g, conn.parse_connector(text, g), text, self.TWO)
        self.assertEqual([(l["line"], l["since"], l["proposal"]) for l in d["lines"]], [("b is x", 2, "more"), ("b is y", 2, "more")])
        self.assertEqual([(r["state"], r["was"]["verdict"], r["verdict"]) for r in d["routes"]], [("t", "buildable", "unknown")])
        level = conn.stamped(text + "b is x: unknown\nb is y: unknown\n", 2)
        self.assertEqual(level.splitlines()[:2], ["connector c", "  @universe 2"])
        self.assertFalse(conn.drift(g, conn.parse_connector(level, g), level, self.TWO)["drift"])

    def test_from_approval_to_drift_to_stamp_on_a_copy_of_the_files(self):
        import shutil, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            copy = os.path.join(tmp, "copy")
            shutil.copytree(FIXTURE, copy)
            env = dict(os.environ, SPECC_ROOT=copy, PYTHONPATH=ROOT)
            run = lambda *a: subprocess.run([sys.executable, "-m", "specc", *a], cwd=ROOT, capture_output=True, text=True, env=env)
            self.assertIn("not stamped: 4 new lines", run("stamp", "airwallex_old").stderr)        # a line with no verdict blocks the stamp
            self.assertIn("version 1", run("stamp", "airwallex").stdout)
            self.assertEqual(run("approve", "access_token", "--by", "tester").returncode, 0)
            universe = open(os.path.join(copy, "universe", "payments.spec")).read()
            self.assertIn("\nversion 2\n  @proposal access_token\n", universe)                   # the file keeps its own history
            d = json.loads(run("drift", "airwallex", "--format", "json").stdout)
            self.assertEqual((d["checked"], d["universe"], d["drift"]), (2, 2, False))             # it raised the proposal, so it has nothing new to answer
            lines = os.path.join(tmp, "void.txt")
            with open(lines, "w") as fh:
                fh.write(VOID)
            self.assertEqual(run("propose", "void", "--by", "tester", "--lines", lines).returncode, 0)
            self.assertEqual(run("approve", "void", "--by", "tester").returncode, 0)       # no connector answered this one
            d = json.loads(run("drift", "airwallex", "--format", "json").stdout)
            self.assertEqual((d["checked"], d["universe"], d["drift"]), (2, 3, True))
            self.assertEqual([(l["line"], l["since"], l["proposal"]) for l in d["lines"]], [("void", 3, "void")])
            self.assertEqual([(r["state"], r["new"]) for r in d["routes"]], [("voided", True)])
            self.assertIn("not stamped", run("stamp", "airwallex").stderr)
            with open(os.path.join(copy, "connectors", "airwallex.spec"), "a") as fh:
                fh.write("".join(f"{l['line']}: unknown\n" for l in d["lines"]))
            self.assertIn("version 3 (was 2)", run("stamp", "airwallex").stdout)
            self.assertFalse(json.loads(run("drift", "airwallex", "--format", "json").stdout)["drift"])
            self.assertIn("@universe 3", run("template", "new_one").stdout)                        # a new file starts level with the universe

    def test_the_page_carries_each_connectors_drift(self):
        from specc import ui
        d = ui.data()["connectors"]["airwallex_old"]["drift"]
        self.assertEqual((d["checked"], d["drift"], len(d["lines"])), (0, True, 4))


class TheRealFiles(unittest.TestCase):
    """Whatever the universe and the connector files hold today, they are well formed and every claim has evidence."""

    def test_the_universe_and_every_connector_file_pass_their_checks(self):
        env = {k: v for k, v in os.environ.items() if k != "SPECC_ROOT"}
        run = lambda *a: subprocess.run([sys.executable, "-m", "specc", *a], cwd=ROOT, capture_output=True, text=True, env=env)
        self.assertIn(" 0 problems", run("check").stdout)
        for f in sorted(os.listdir(os.path.join(ROOT, "connectors"))):
            if f.endswith(".spec"):
                out = run("connector", f[:-5])
                self.assertEqual(out.returncode, 0, f + ": " + out.stdout)


if __name__ == "__main__":
    unittest.main()
