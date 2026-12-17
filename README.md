# Payment spec graph

A machine-readable description of the payments domain, written as a graph, with a tool
that answers questions on it.

- **The universe** says what can exist in payments: the units of work (authorize, capture),
  the states a payment moves through, what each unit needs and what it gives. It names no
  processor.
- **A connector file** says what one processor does about each node of the universe:
  supported, unsupported or unknown, with evidence for every claim.
- **The tool, `specc`,** reads both and answers: which payment flows a processor can
  build, what is still unknown, what to ask it, and what it has that the universe lacks.
- **Nothing enters the universe without approval.** Additions go through a review queue,
  and each approval is one commit.

## How to contribute

- **Add a connector:** give a model the skill and a documentation link. See "Adding a connector".
- **Add to the universe:** raise a proposal. See "Adding to the universe".
- **Before you commit:** `python3 -m specc check` and `python3 -m unittest discover -s tests`.

## Getting started

It needs Python 3.9 or later and nothing else. On a Mac the command is `python3`.
Run every command from this folder.

```bash
python3 -m specc check                  # 50 nodes, 80 arrows, 0 problems
python3 -m unittest discover -s tests   # 34 tests
python3 -m specc ui                     # then open http://localhost:8765
```

Then, in this order:

1. **Open the app** and look at the graph, then at the page for `authorize`.
2. **Read the universe.** Open `universe/payments.spec`. It is about a hundred lines.
3. **Ask the universe a question:** `python3 -m specc paths charged`
4. **Look at one processor:** `python3 -m specc coverage airwallex`
5. **See what is still unknown for it:** `python3 -m specc questions airwallex`

## What is where

| Folder or file | What it holds |
|---|---|
| `universe/payments.spec` | The universe, in the spec language. The source of truth. |
| `connectors/` | One file per connector. `prism.spec` is Hyperswitch Prism's contract, laid over the universe like any other. |
| `proposals/` | The review queue: drafts waiting, and `approved/` for what went in. |
| `sources/` | Files that evidence points at. `sources/prism` is a copy of Prism's contract. |
| `specc/` | The tool: the language, the questions, the review queue, and the app in `specc/web`. |
| `.claude/skills/payment-spec-connector/SKILL.md` | The skill: the procedure a model follows to fill a connector file from a documentation link. Claude Code loads it by itself in this folder. |
| `tests/` | The tests, and a frozen copy of the files they run on. |
| `viz/universe.cypher` | The universe as a script for Neo4j, for looking at it there. |
| `WALKTHROUGH.md` | The model rebuilt in Neo4j one node at a time, with the reason for each step. Use it to explain the idea to someone new. |

The first proof of concept (the `specgraph` tool, its 128 generated connector files and
its back-tests against Prism) was removed from this folder. It is kept in git under the
tag `before-cleanup`.

## Every command

```bash
python3 -m specc check                 # is the spec file well formed
python3 -m specc stats                 # how many of each kind
python3 -m specc table authorize       # a unit as a decision table
python3 -m specc needs authorize       # what a unit needs before it can run
python3 -m specc outcomes authorize    # where it lands, for every combination of options
python3 -m specc machine               # the state machine, transitions collapsed out
python3 -m specc paths charged         # every route to a state, and what each one needs
python3 -m specc features              # what each feature needs, and where it comes from
python3 -m specc connector airwallex   # check one connector file; list what it proposes
python3 -m specc coverage airwallex    # every state and feature, judged for one connector
python3 -m specc questions airwallex   # every unknown on a route, as a question
python3 -m specc template stripe       # an empty connector file to fill from documentation
python3 -m specc diff NAME OTHER       # where two connector files disagree
python3 -m specc drift                 # which connector files the universe has moved past
python3 -m specc drift airwallex       # the new lines one file has no verdict on yet
python3 -m specc stamp airwallex       # record that the file is checked against the universe now
python3 -m specc cypher                # write viz/universe.cypher for Neo4j
```

Add `--format json` to any command for output a program can read, and
`--spec FILE` to read another spec file.

## View it in Neo4j

`universe/payments.spec` is the source of truth. Neo4j is a view rebuilt from it.
**The script starts by deleting everything in the database it is loaded into.**

The commands below read the database password from `NEO4J_PASSWORD`. Choose your own, at
least 8 characters, and set it once in the terminal you are using. It is never written in
this repository.

```bash
export NEO4J_PASSWORD='choose-your-own'

python3 -m specc cypher                        # the universe
python3 -m specc cypher --connector airwallex  # or: the universe plus one connector's layer

docker start specgraph-neo4j                   # if the container already exists
cat viz/universe.cypher | docker exec --interactive specgraph-neo4j cypher-shell -u neo4j -p "$NEO4J_PASSWORD"
```

If `docker` is not found and you use OrbStack, start OrbStack and run
`export PATH="$HOME/.orbstack/bin:$PATH"` first. If the container does not exist yet:

```bash
docker run --name specgraph-neo4j --publish 7474:7474 --publish 7687:7687 \
    --env NEO4J_AUTH="neo4j/$NEO4J_PASSWORD" neo4j
```

Open http://localhost:7474, sign in as `neo4j` with the password you chose, and run:

```cypher
MATCH (n) OPTIONAL MATCH (n)-[r]->(m) RETURN n, r, m
```

With a connector layer loaded, this shows what it says about each node:

```cypher
MATCH (c:Connector)-[s:SAYS]->(n) RETURN c.name, n.name, s.verdict, s.their_name ORDER BY s.verdict
```

The export script and these queries have not been run in a live Neo4j by their author.

## Adding to the universe

Nothing is written into `universe/payments.spec` by hand. An addition is raised as a
proposal, previewed, and approved; the approval writes the lines, raises the universe
version and makes one commit. Raise one from the app (Proposals, then "New proposal") or
with `python3 -m specc propose`. See "The review queue" below.

## The language

Every unit has the same shape. The top is its signature: where it starts, what it
needs, what it gives. The body is the ways it can go.

```text
arg capture_method: automatic | manual      a choice: exactly one option is picked
arg order: with_order | without_order
  with_order needs order_id                 an option can need a value

unit authorize
  @note Asks the processor to approve.      metadata: never part of the graph
  from initiated                            the state it starts from (a | b for several)
  needs amount, capture_method              required (all of)
  accepts description                       optional
  gives connector_transaction_id            given whichever way it goes

  when capture_method is automatic          one condition per line
   and authentication_type is no_three_ds   'and' joins different args
  then charged                              the state it lands in
  gives network_code                        given on this way only

  maybe pending                             the caller cannot choose this
  maybe failed

feature network_feature needs network_code  an add-on that needs given values
```

| You write | It means | In the graph |
| --- | --- | --- |
| `from S` | the unit starts from S | S SOURCE unit |
| `needs a` / `accepts a` | required / optional argument | a ALL_OF unit / a ACCEPTS unit |
| `arg a: x \| y` | a takes exactly one of x, y | x ONE_OF a |
| `when a is x \| y` | this way is taken when a is x or y | x SELECTS transition |
| `when a < b` | a condition on values; the parser makes its node | Option:Condition, ONE_OF a, b ALL_OF it |
| `then S` / `maybe S` | lands in S, chosen by the caller / not | unit VIA transition, transition TARGET S |
| `gives a` | on top: every way; under a `then`: that way | transition PRODUCES a |
| `@note ...` | describes the thing above | nothing |
| `version N` | everything below it came into the universe at version N | nothing |

Rules the parser and `check` enforce:

- `is` must name options that exist and belong to that arg. An arg appears once per `when`.
- Two `when` blocks of one unit may not both fit the same choices. There is no order
  and no "else": each `when` stands alone.
- A transition may not land back in a state its unit starts from.
- A unit with `gives` and no body changes no state: it gets one transition with no target.
- Removing every `@` line leaves the graph exactly the same. A test checks this.

Transitions are named by the parser: `authorize.1` is the first `then` or `maybe` of authorize.

## Connector files

`connectors/airwallex.spec` is one processor's verdict on each node of the universe.
The universe is never changed by a connector.

```text
connector airwallex
  @universe 3

authorize: supported
  @their_name confirm a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: /api/v1/pa/payment_intents/{id}/confirm, auto_capture

order is with_order: supported
order is without_order: unsupported
capture_amount < authorized_amount: supported
gives network_code: unknown

outside access_token
  @note Every call needs a bearer token obtained from a login call first.
```

- A verdict is `supported`, `unsupported` or `unknown`. Anything not listed is unknown.
- `@universe 3` is the universe version the file was last checked against. The tool writes it
  (`template` and `stamp`). See "Drift" below.
- A verdict can be on a unit, on an option (`ARG is option`), on a condition, or on a
  value the processor returns (`gives VALUE`).
- A line that names something the universe does not have is refused. What the processor
  has beyond the universe goes under `outside`, as a proposal.
- `supported` and `unsupported` need an `@evidence` line: a page, then `::`, then the
  exact names found on it. `check_connector` reports any that lack one.

```bash
python3 -m specc connector airwallex    # check the file; list what it proposes
python3 -m specc coverage airwallex     # every state and feature, with a verdict
python3 -m specc questions airwallex    # every unknown on a route, as a question
python3 -m specc cypher --connector airwallex   # the universe plus this connector's layer
```

A route is buildable when every unit on it, one usable option per choice, and every
unit that must run first are supported; blocked when one of them is unsupported; and
unknown otherwise. A feature is judged on its own and never blocks a route.

For Airwallex this derives `create_order > authorize` for every route, because it
supports only `order is with_order`, and that option needs an order id.

## Adding a connector

A connector file is filled from the processor's documentation by a model that follows the
skill, and then checked by the tool. The skill is `.claude/skills/payment-spec-connector/SKILL.md`.

**In Claude Code.** Open this folder. The skill is a project skill, so every session started
here has it. Either ask in plain words, or run it by name and give the link and the name you
want for the connector in the same message:

```text
/payment-spec-connector  https://docs.example.com/api-reference  Call the connector example.
```

**In any other assistant.** Give it this folder, so it can run the tool, and say:

```text
Read .claude/skills/payment-spec-connector/SKILL.md and follow it for this documentation link:
https://docs.example.com/api-reference
Call the connector example. Do not open any existing file in connectors/.
```

The last sentence keeps the run honest: the answers must come from the documentation, not
from another connector's file.

**What comes out** is `connectors/example.spec`: a verdict of supported, unsupported or
unknown for every node of the universe, each claim with the page it rests on, and a list
of what the processor has that the universe lacks. Then:

```bash
python3 -m specc connector example    # the file is well formed, and every claim has evidence
python3 -m specc coverage example     # which states it can reach, and by which calls
python3 -m specc questions example    # what is still unknown, as questions to ask the processor
python3 -m specc proposals            # what it has that the universe has no node for
python3 -m specc ui                   # it now shows under Connectors, and on the graph
```

A connector only gives verdicts on nodes that exist. It never changes the universe: what it
has beyond the universe waits in the review queue until someone approves it.

To fill a file by hand instead, start from the empty form:
`python3 -m specc template example > connectors/example.spec`

`connectors/airwallex.spec` is the first run of the skill, from five pages fetched
on 17 December 2026. `connectors/airwallex_old.spec` is the earlier hand-written file,
kept for comparison: `python3 -m specc diff airwallex airwallex_old`.

## The review queue: how the universe grows

Nothing enters the universe without a person approving it.

```bash
python3 -m specc proposals                       # what processors have that the universe lacks
python3 -m specc preview access_token            # the lines it would add, and what changes
python3 -m specc approve access_token --by NAME  # write it in, raise the version, commit
```

- A connector lists what does not fit under `outside`. `proposals` gathers those.
- A draft is a file in `proposals/`: the spec lines to add to the universe, and the verdict
  lines that replace the connector's `outside` entry.
- `preview` changes nothing. It shows the new nodes and how each connector's routes change.
- `approve` appends a `version N` line and the new lines to the universe file, updates the
  connector file, moves the draft to `proposals/approved/`, and makes one git commit that says
  what was added, who approved it and where it came from. Undoing it is `git revert`.
- If the folder is not a git repository, the change is still made and the tool says it
  was not committed. Run `git init` once to keep the history.
- A requirement that only some processors have is proposed as a choice, so the universe
  stays true for every processor.

## Drift: when the universe moves past a connector file

The universe file keeps its own history. Each approval adds a `version N` line, and
everything below that line came in at that version. A connector file records the version
it was checked against, as `@universe N`.

A connector file has drift when a line came into the universe after its version and the
file has no verdict on it, or when a route it could build is no longer what it was.

```bash
python3 -m specc drift             # every connector: up to date, or how many lines and routes
python3 -m specc drift airwallex   # the new lines, grouped by the proposal that brought them in
python3 -m specc stamp airwallex   # once every new line has a verdict, record the new version
```

- The app shows drift and does not fix it: a column on the connectors list, a strip on the
  connector's page, and a "Drift" view under "Every verdict".
- Fixing it means reading documentation, so it is the skill's work. In Claude Code:
  `/payment-spec-connector fix drift airwallex`. It answers only the new lines, leaves the
  older verdicts as they are, and stamps the file.
- `stamp` refuses while a new line has no verdict. `unknown` is a verdict.
- On approval, a connector file with nothing new to answer is stamped by the tool.

## Prism as a second overlay

Prism is not a separate graph. `connectors/prism.spec` is one more connector file: Prism's
names for the universe's nodes, and whether its contract has each one. It is a thin slice
so far, covering only the route `create_access_token > create_order > authorize`.

```bash
python3 -m specc connector prism                       # check the file and its evidence
python3 -m specc pair prism airwallex --goal charged   # the two overlays on one route
python3 -m specc pair prism airwallex                  # the same, for every node
```

`pair` puts two connector files side by side on the universe's nodes:

- **Both have it.** The two names for one node are one line of the translation between them.
- **Only one has it.** A gap, and the heading says on which side.
- **Not settled.** At least one side is unknown.

What Prism has that the universe lacks is listed under `outside` in its file, so it shows
up in `python3 -m specc proposals` next to Airwallex's, and goes through the same approval.

Evidence for Prism is a file, not a web page: the copy of Prism's contract in
`sources/prism`, generated from one Prism commit. For evidence in a file, the tool
opens the file and looks for every name after `::`, and reports any it does not find.

The tests run on a frozen copy of the files in `tests/fixtures/v1`, so approving a
proposal does not break them. `SPECC_ROOT=FOLDER` points the tool at another folder.

## The app

```bash
python3 -m specc ui
```

Then open http://localhost:8765 in a browser. It needs nothing but Python. It is rebuilt from the spec files on every load, so refresh after a change.
`python3 -m specc ui --out page.html` writes the whole app as one file you can send to someone.

The left bar has four places:

- **Universe.** The graph as a map, and a page for every unit, state, argument and feature. An option
  lives inside its argument's page.
- **Connectors.** The list, with a filter ("show only connectors that support manual three_ds"), and a
  home for each connector: what it can build, its mapping against Prism, its pipeline, every verdict.
- **Proposals.** The queue, and one page per proposal: why, the lines it adds, what changes.
- **Sources.** Every address that evidence points at.

Pick a connector in the top bar and every Universe page shows that connector's answer in the centre:
its verdict, the calls it has to run with the value each passes on, and its open questions. With no
connector chosen the same pages show only what the universe says.

How it is put together, in `specc/web`:

| File | What it holds |
|---|---|
| `tokens.css` | The design tokens: every colour, size and space by name, with a light and a dark value |
| `app.css` | The parts every page is built from: table, tag, tabs, summary, the connector block |
| `app.js` | The pages, built from those parts, and the address bar routing |
| `map.js` | The map: where each node goes, and how it is drawn |
| `index.html` | The shell the server fills in |

No page uses a raw colour; a test checks it. To change the look, change `tokens.css`. The picture is
drawn by Cytoscape.js, copied into `specc/vendor`, so there is nothing to install and no network is needed.

**The one thing the page can write.** "New proposal", on the Proposals page, is how something enters
the queue without a connector asking for it: research first. You give it a name, say who raises it and
why, and write the spec lines. The lines are checked as you type: problems, what they add, and what
changes for every connector. Type the first word of a line (`unit`, `arg`, `feature`, `state`) and Tab
inserts its skeleton. "Add to the queue" writes `proposals/NAME.proposal`; the universe changes only when
that proposal is approved. The same thing from the command line:

```bash
python3 -m specc propose void --by YOUR_NAME --why "seen in research" --lines void.spec
```

Writing needs the running tool (`python3 -m specc ui`): a page saved with `--out` can only read. The
running tool listens on this computer only, and accepts a write only from a page it served itself.

Shown but not built yet: saving a note or an answer on a question, approving a proposal from the page,
adding a connector from the page, the request as curl, the sandbox run, and the history tab. Where the
command line can already do it, the page shows the command.

## Not built yet

- Verdicts on a single transition, for a processor that supports two options but not together.
- Checking evidence against a stored copy of a web page. Evidence in a file is already checked.
- A stored copy of documentation pages.
- Reading each line back as a plain sentence, for checking what was written.
- Renaming or removing a universe node through the tool, with every connector file updated.
- Capturing again from `partially_captured`, which is the first loop.
- From the app: approving a proposal, saving a note or an answer on a question, adding a connector.
- The later stages of the pipeline: the request as curl and as a collection, the sandbox run,
  the Rust unit built alone, the pull request to Prism and its tests.
- The full Prism contract as a connector file. `connectors/prism.spec` covers three calls.
- A way to refresh `sources/prism` from a Prism checkout. The script that made it went with
  the first proof of concept.
