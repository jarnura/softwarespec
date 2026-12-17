/* The app. One page, many places: the address after # says which. Every number and
   name on screen comes from D, which the server worked out from the spec files. The one thing it
   can write is a new proposal, and only by asking the running tool. */

/* ---------- small helpers ---------- */
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat(Infinity)) if (k != null && k !== false && k !== "") e.append(k.nodeType ? k : document.createTextNode(String(k)));
  return e;
}
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const store = {
  get(key) { try { return localStorage.getItem("specgraph." + key); } catch (e) { return null; } },
  set(key, value) { try { value == null ? localStorage.removeItem("specgraph." + key) : localStorage.setItem("specgraph." + key, value); } catch (e) {} },
};

/* ---------- reading the graph ---------- */
const ARROWS = D.error ? [] : D.graph.arrows;
const into = (id, type) => ARROWS.filter(a => a[0] === type && a[2] === id).map(a => a[1]);
const out = (id, type) => ARROWS.filter(a => a[0] === type && a[1] === id).map(a => a[2]);
const kindOf = id => (D.graph.nodes[id] || {}).kind;
const noteOf = id => (D.graph.nodes[id] || {}).note || "";
const isCondition = id => !!(D.graph.nodes[id] || {}).condition;
const givenBy = id => [...new Set(into(id, "PRODUCES").map(t => into(t, "VIA")[0]))];
const idsOf = kind => Object.keys(D.graph.nodes).filter(id => kindOf(id) === kind);

/* ---------- the chosen connector ---------- */
let who = null;
const C = () => { const c = who ? D.connectors[who] : null; return c && c.verdicts ? c : null; };
const says = key => C() ? ((C().verdicts[key] || {}).verdict || "unknown") : null;
const entry = key => C() ? C().verdicts[key] : null;
const goal = state => C() ? C().coverage.goals[state] : null;
function verdictOf(id) {                                // what the chosen connector says about one node
  if (!C()) return null;
  const kind = kindOf(id);
  if (kind === "State") return goal(id) ? goal(id).verdict : null;
  if (kind === "Unit" || kind === "Option") return says(id);
  if (kind === "Feature") return C().coverage.features[id].verdict;
  if (kind === "Arg" && givenBy(id).length) return says("gives " + id);
  return null;
}
const RANK = ["buildable", "unknown", "blocked"];
function bestRoute(state) {                             // the route the connector can best take, and where it sits in the list
  const g = goal(state); if (!g) return null;
  let at = 0;
  g.routes.forEach((r, i) => { const a = g.routes[at]; if (RANK.indexOf(r.verdict) < RANK.indexOf(a.verdict) || (r.verdict === a.verdict && r.run.length < a.run.length)) at = i; });
  return {at, route: g.routes[at]};
}
function runTo(unit) {                                  // the calls the connector runs to get as far as this unit
  let best = null;
  for (const g of Object.values(C().coverage.goals)) for (const r of g.routes) {
    const i = r.run.indexOf(unit); if (i < 0) continue;
    const cut = r.run.slice(0, i + 1); if (!best || cut.length < best.length) best = cut;
  }
  return best || [unit];
}

/* ---------- addresses ---------- */
const PLACE = {Unit: "units", State: "states", Arg: "arguments", Feature: "features"};
const TITLE = {units: "Units", states: "States", arguments: "Arguments", features: "Features", graph: "Graph"};
function href(id) {
  const kind = kindOf(id);
  if (kind === "Option") return href(out(id, "ONE_OF")[0]);
  if (kind === "Transition") return href(into(id, "VIA")[0]);
  return `#/universe/${PLACE[kind]}/${encodeURIComponent(id)}`;
}
const link = (id, label) => h("a", {class: "mono", href: href(id)}, label || id);
const links = (ids, sep) => ids.map((id, i) => [i && sep ? h("span", {class: "soft"}, sep) : null, link(id)]);
const mono = text => h("span", {class: "mono"}, text);
const soft = text => h("span", {class: "soft"}, text);
const nameOf = c => c.charAt(0).toUpperCase() + c.slice(1).replace(/_/g, " ");
const parts = () => location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);

/* ---------- parts every page is built from ---------- */
const FAMILY = {supported: "ok", buildable: "ok", available: "ok", unknown: "warn", unsupported: "bad", blocked: "bad", "not available": "bad",
  done: "done", approved: "done", "ready to review": "done", "up to date": "done", drift: "warn"};
const Tag = v => h("span", {class: "tag " + (FAMILY[v] || "todo")}, v);
const Label = text => h("div", {class: "label"}, text);

function Table(cols, rows, max) {
  const tracks = cols.map(c => typeof c.w === "number" ? `minmax(0, ${c.w}fr)` : c.w || "minmax(0, 1fr)").join(" ");
  const style = `grid-template-columns: ${tracks}`;
  return h("div", {class: "table", style: max ? `max-height: ${max}px` : null},
    h("div", {class: "row head", style}, cols.map(c => h("div", {}, c.label))),
    rows.length ? rows.map(r => h("div", {class: "row", style}, r.map(cell => h("div", {}, cell)))) : h("div", {class: "row empty"}, "Nothing."));
}
const Section = (title, count, body, right) => h("section", {class: "section"},
  h("div", {class: "head"}, h("h2", {}, title), count != null ? h("span", {class: "count"}, count) : null, right ? h("span", {class: "right"}, right) : null), body);
function Summary({kind, name, isMono, note, tag, facts}) {
  return h("section", {class: "summary"}, kind ? Label(kind) : null,
    h("h1", {class: isMono ? "mono" : null}, name, tag || null), note ? h("p", {class: "note"}, note) : null,
    facts && facts.length ? h("div", {class: "facts"}, facts.map(f => h("div", {class: "fact"}, Label(f.label), h("div", {class: "value" + (f.big ? " big" : "")}, f.value)))) : null);
}
const Tabs = (items, at) => h("nav", {class: "tabs", "aria-label": "Views of this page"}, items.map((t, i) => h("a", {href: t.href, class: i === at ? "on" : null, "aria-current": i === at ? "page" : null}, t.label)));
const Notice = text => h("div", {class: "notice"}, text);
function Code(file, lines) { return h("div", {class: "code"}, file ? h("div", {class: "file"}, file) : null, h("div", {class: "body"}, lines)); }
const Evidence = list => (list || []).map(ev => {
  const short = ev.url.replace(/^https?:\/\/[^/]+\//, "").split("/").slice(-2).join("/");
  return ev.url.startsWith("http") ? h("a", {href: ev.url, target: "_blank", rel: "noopener", title: ev.url}, short) : h("span", {class: "mono", title: ev.url}, short);
});

function chainOf(run) {                                 // each call, and the value it hands to a later one
  return run.map((u, i) => {
    const need = new Set(run.slice(i + 1).flatMap(x => D.units[x].takes));
    return {unit: u, their: (entry(u) || {}).their_name, pass: D.units[u].gives.filter(v => need.has(v))};
  });
}
function Chain(run) {
  const steps = chainOf(run), kids = [];
  steps.forEach((s, i) => {
    kids.push(h("div", {class: "step" + (i === steps.length - 1 ? " now" : "")}, h("div", {}, h("span", {class: "n"}, i + 1), link(s.unit)), s.their ? h("div", {class: "their"}, s.their) : null));
    if (i < steps.length - 1) kids.push(h("div", {class: "pass"}, mono(s.pass.join(", ")), h("span", {class: "arrow"})));
  });
  return h("div", {class: "chain"}, kids);
}
function neededFor(q) { const m = /needed to reach (\S+)/.exec(q.why) || /feature (\S+)/.exec(q.why); return m ? m[1] : null; }
function Questions(list) {
  return h("div", {class: "questions"},
    h("div", {style: "display: flex; align-items: baseline; margin-bottom: var(--s2)"}, h("span", {class: "label", style: "margin: 0"}, "Open questions"), h("span", {class: "count"}, list.length)),
    list.length ? [h("div", {class: "q head"}, Label("Status"), Label("Question"), Label("Needed for"), h("span")),
      list.map(q => h("div", {class: "q"}, h("div", {}, Tag("open")), h("div", {}, q.question), h("div", {}, neededFor(q) ? link(neededFor(q)) : null),
        h("div", {class: "act"}, h("button", {class: "btn", disabled: true, title: "Saving a note or an answer from the page is not built yet"}, "Note or answer"))))] : null);
}
function Hero(fields, bits) {                           // the connector block: its answer, in the centre of the page
  return h("section", {class: "hero", "aria-label": `What ${nameOf(who)} says`},
    h("div", {class: "fields"}, fields.map(f => h("div", {}, Label(f.label), h("div", {class: f.who ? "who" : "value"}, f.value)))),
    bits.filter(Boolean).map((b, i) => h("div", {class: "part" + (b.plain ? " plain" : "")}, b.body)));
}
const when = (table, row) => table.columns.filter(a => row.when[a]).map(a => mono(isCondition(row.when[a][0]) ? row.when[a].join(" | ") : `${a} is ${row.when[a].join(" | ")}`));
const stack = items => h("div", {class: "stack"}, items);

async function ask(path, body) {                        // the running tool does the checking and the writing
  const r = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json", "X-Specc-Token": D.token || ""}, body: JSON.stringify(body)});
  return r.json();
}
const fromLink = p => D.connectors[p.from] ? h("a", {href: `#/connectors/${p.from}`}, nameOf(p.from)) : (p.from || soft("not said"));
function Consequences(cons) {                           // what a change to the universe means for every connector file
  const names = Object.keys(cons || {});
  const states = names.flatMap(c => cons[c].states.map(x => [h("a", {href: `#/connectors/${c}`}, nameOf(c)), [mono(x.state), x.new ? soft(" new") : null],
    x.was ? Tag(x.was.verdict) : soft("none"), Tag(x.verdict), mono(x.run.join(" > "))]));
  const questions = names.flatMap(c => cons[c].questions.map(q => [h("a", {href: `#/connectors/${c}`}, nameOf(c)), q]));
  if (!states.length && !questions.length) return h("p", {class: "hint"}, "No connector's route changes, and none gets a new question.");
  return [states.length ? Table([{label: "Connector"}, {label: "Route to"}, {label: "Today", w: "100px"}, {label: "After", w: "100px"}, {label: "Calls it would run", w: 2}], states, 320) : null,
    states.length && questions.length ? h("div", {style: "height: var(--s4)"}) : null,
    questions.length ? Table([{label: "Connector"}, {label: "New question", w: 3}], questions, 320) : null];
}

/* ---------- Universe: lists ---------- */
function listPage(place) {
  const c = C(), verdictCol = c ? [{label: nameOf(who), w: "110px"}] : [];
  let cols, rows;
  if (place === "units") {
    cols = [{label: "Unit"}, {label: "Starts from"}, {label: "Can land on", w: 2}, ...verdictCol];
    rows = idsOf("Unit").map(u => [stack([link(u), soft(noteOf(u))]), D.units[u].from.length ? links(D.units[u].from, ", ") : soft("any state"),
      links([...new Set(D.units[u].table.rows.map(r => r.then).filter(Boolean))], ", "), ...(c ? [Tag(says(u))] : [])]);
  } else if (place === "states") {
    cols = [{label: "State"}, {label: "Reached by"}, ...(c ? [{label: nameOf(who), w: "110px"}, {label: "Calls it runs", w: 2}] : [{label: "Routes to it", w: "110px"}])];
    rows = D.states.map(s => {
      const by = [...new Set(D.machine.filter(m => m[2] === s).map(m => m[1]))], best = c ? bestRoute(s) : null;
      return [link(s), by.length ? links(by, ", ") : soft("a payment starts here"),
        ...(c ? [best ? Tag(best.route.verdict) : soft("start"), best ? mono(best.route.run.join(" > ")) : null] : [String((D.paths[s] || []).length)])];
    });
  } else if (place === "arguments") {
    cols = [{label: "Argument"}, {label: "What it is", w: 2}, {label: "Comes from"}];
    rows = idsOf("Arg").map(a => { const options = into(a, "ONE_OF"), by = givenBy(a);
      return [stack([link(a), soft(noteOf(a))]), options.length ? [soft("one of "), mono(options.join(" | "))] : soft("a value"), by.length ? links(by, ", ") : soft("the caller")]; });
  } else {
    cols = [{label: "Feature"}, {label: "Needs", w: 2}, ...verdictCol];
    rows = idsOf("Feature").map(f => [stack([link(f), soft(noteOf(f))]), links(into(f, "ALL_OF"), ", "), ...(c ? [Tag(verdictOf(f))] : [])]);
  }
  return {crumbs: [["Universe", "#/universe/graph"], [TITLE[place]]],
    body: [Summary({name: TITLE[place]}), Table(cols, rows)]};
}

/* ---------- Universe: one unit ---------- */
function unitPage(u, tab) {
  const x = D.units[u]; if (!x) return missing(u);
  const c = C(), t = x.table, base = `#/universe/units/${encodeURIComponent(u)}`;
  const lands = [...new Set(t.rows.map(r => r.then).filter(Boolean))];
  const body = [Summary({kind: "Unit", name: u, isMono: true, note: x.note, facts: [
    {label: "Starts from", value: x.from.length ? links(x.from) : soft("any state")},
    {label: "Can land on", value: lands.length ? links(lands) : soft("it changes no state")}]})];
  if (c) {
    const e = entry(u) || {}, names = (e.evidence || []).flatMap(ev => ev.names), endpoint = names.find(n => /^(GET|POST|PUT|PATCH|DELETE) /.test(n));
    const options = Object.values(x.needs).flatMap(Object.keys);
    const mine = c.questions.filter(q => q.node === u || options.includes(q.node) || (q.node.startsWith("gives ") && x.gives.includes(q.node.slice(6))));
    const run = runTo(u);
    body.push(Hero([
      {label: "Connector", who: true, value: [nameOf(who), Tag(says(u))]},
      {label: "Known there as", value: e.their_name || soft("no name recorded")},
      {label: "Endpoint", value: endpoint ? mono(endpoint) : soft("not recorded")},
      {label: "Evidence", value: (e.evidence || []).length ? stack(Evidence(e.evidence)) : soft("none")}],
      [run.length > 1 ? {body: [Label(`Steps ${nameOf(who)} runs, and the value each one passes on`), Chain(run)]} : null,
       {plain: true, body: Questions(mine)}]));
  }
  const tabs = ["Overview", "Request and response", "Routes through it", "History"], keys = [null, "request", "routes", "history"];
  const at = Math.max(0, keys.indexOf(tab || null));
  body.push(Tabs(tabs.map((label, i) => ({label, href: keys[i] ? `${base}/${keys[i]}` : base})), at));
  if (at === 0) {
    const sig = [h("span", {class: "kw"}, "unit"), ` ${u}\n`, x.from.length ? [h("span", {class: "kw"}, "  from"), ` ${x.from.join(" | ")}\n`] : null,
      Object.keys(x.needs).length ? [h("span", {class: "kw"}, "  needs"), ` ${Object.keys(x.needs).join(", ")}\n`] : null,
      x.accepts.flatMap((_, i) => i % 4 ? [] : [[h("span", {class: "kw"}, "  accepts"), ` ${x.accepts.slice(i, i + 4).join(", ")}\n`]]),
      t.gives.length ? [h("span", {class: "kw"}, "  gives"), ` ${t.gives.join(", ")}`] : null];
    body.push(Section("Signature", null, Code(null, sig)));
    const rows = [];
    for (const [arg, options] of Object.entries(x.needs)) {
      const names = Object.keys(options);
      if (!names.length) rows.push([link(arg), soft("a value"), ...(c ? [soft("none needed"), null] : [null])]);
      names.forEach((o, i) => rows.push([i ? null : link(arg), mono(o),
        ...(c ? [Tag(says(o)), [(entry(o) || {}).their_name ? soft((entry(o) || {}).their_name) : null, options[o].length ? soft((entry(o) || {}).their_name ? ` · needs ${options[o].join(", ")}` : `needs ${options[o].join(", ")}`) : null]]
              : [options[o].length ? mono(options[o].join(", ")) : null])]));
    }
    body.push(Section("Inputs", Object.keys(x.needs).length, Table(c
      ? [{label: "Input"}, {label: "Option"}, {label: nameOf(who), w: "110px"}, {label: "Known there as", w: 1.3}]
      : [{label: "Input"}, {label: "Option"}, {label: "The option needs"}], rows, 340)));
    if (x.accepts.length) {
      const optional = [];
      for (const arg of x.accepts) {
        const names = into(arg, "ONE_OF");
        if (!names.length) optional.push([link(arg), soft("a value"), ...(c ? [null, null] : [soft(noteOf(arg))])]);
        names.forEach((o, i) => optional.push([i ? null : link(arg), mono(o),
          ...(c ? [Tag(says(o)), (entry(o) || {}).their_name ? soft(entry(o).their_name) : null] : [i ? null : soft(noteOf(arg))])]));
      }
      body.push(Section("Optional inputs", x.accepts.length, Table(c
        ? [{label: "Input"}, {label: "Option"}, {label: nameOf(who), w: "110px"}, {label: "Known there as", w: 1.3}]
        : [{label: "Input"}, {label: "Option"}, {label: "Note", w: 1.6}], optional, 340)));
    }
    body.push(Section("Outcomes", t.rows.length, Table([{label: "Lands on"}, {label: "When", w: 1.5}, {label: "Also gives"}],
      t.rows.map(r => [r.then ? link(r.then) : soft("no state change"), r.caller_chooses ? stack(when(t, r)) : soft("the processor decides"),
        r.gives.length ? stack(r.gives.map(v => link(v))) : soft("nothing more")]), 340)));
  } else if (at === 1) {
    body.push(Section("Response", x.gives.length, Table(c
      ? [{label: "Universe value"}, {label: `Returned by ${nameOf(who)} as`, w: 1.4}, {label: nameOf(who), w: "110px"}]
      : [{label: "Universe value"}, {label: "Given on", w: 2}],
      x.gives.map(v => c ? [link(v), (entry("gives " + v) || {}).their_name ? mono(entry("gives " + v).their_name) : soft("no name recorded"), Tag(says("gives " + v))]
        : [link(v), t.gives.includes(v) ? soft("every landing") : links(t.rows.filter(r => r.gives.includes(v)).map(r => r.then).filter(Boolean), ", ")]))));
    body.push(Section("Request", null, Notice("The request as it is sent, the call as curl, the route as one collection and the sandbox run are stages 6 and 7 of the pipeline. They are not built yet. What the unit needs is on the Overview tab, under Inputs.")));
  } else if (at === 2) {
    const seen = new Set(), rows = [];
    for (const s of D.states) (D.paths[s] || []).forEach((p, i) => {
      if (!p.steps.some(st => st.unit === u)) return;
      const key = p.steps.map(st => st.transition).join(">"); if (seen.has(key)) return; seen.add(key);
      rows.push([links(p.steps.map(st => st.unit), " > "), link(s), ...(c ? [Tag(goal(s).routes[i].verdict)] : [])]);
    });
    body.push(Section("Routes through it", rows.length, Table([{label: "Route", w: 2}, {label: "Lands on"}, ...(c ? [{label: nameOf(who), w: "110px"}] : [])], rows, 480)));
  } else body.push(Notice("The history of this unit, from the commits that changed it, is not built yet."));
  return {crumbs: [["Universe", "#/universe/graph"], ["Units", "#/universe/units"], [u]], body};
}

/* ---------- Universe: one state ---------- */
function statePage(s) {
  if (kindOf(s) !== "State") return missing(s);
  const c = C(), paths = D.paths[s] || [], moves = D.machine.filter(m => m[2] === s);
  const from = [...new Set(moves.map(m => m[0]))], by = [...new Set(moves.map(m => m[1]))], starts = [...new Set(D.machine.filter(m => m[0] === s).map(m => m[1]))];
  const body = [Summary({kind: "State", name: s, isMono: true, note: noteOf(s), facts: [
    {label: "Reached from", value: from.length ? links(from) : soft("a payment starts here")},
    ...(by.length ? [{label: "By the units", value: links(by)}] : []),
    ...(starts.length ? [{label: "Lets you start", value: links(starts)}] : [])]})];
  const g = goal(s);
  if (c && g) {
    const best = bestRoute(s), can = g.routes.filter(r => r.verdict === "buildable").length;
    body.push(Hero([
      {label: "Connector", who: true, value: [nameOf(who), Tag(g.verdict)]},
      {label: "Routes it can take", value: `${can} of ${g.routes.length}`},
      {label: "Shortest route", value: `${best.route.run.length} call${best.route.run.length === 1 ? "" : "s"}`},
      {label: "Blocked or unknown on", value: best.route.findings.filter(f => f.status !== "supported").length
        ? stack(best.route.findings.filter(f => f.status !== "supported").map(f => link(f.node))) : soft("nothing")}],
      [{body: [Label(`Steps ${nameOf(who)} runs, and the value each one passes on`), Chain(best.route.run)]},
       {plain: true, body: Questions(c.questions.filter(q => neededFor(q) === s))}]));
  }
  const rows = paths.map((p, i) => {
    const conditions = Object.entries(p.options).map(([arg, options]) => mono(isCondition(options[0]) ? options.join(" | ") : `${arg} is ${options.join(" | ")}`));
    return [links(p.steps.map(st => st.unit), " > "), conditions.length ? stack(conditions) : soft("always"),
      ...(c && g ? [Tag(g.routes[i].verdict), mono(g.routes[i].run.join(" > "))] : [stack(p.caller_supplies.map(v => mono(v.value)))])];
  });
  body.push(Section("Routes to it", paths.length, Table(c && g
    ? [{label: "Route"}, {label: "When", w: 1.5}, {label: nameOf(who), w: "100px"}, {label: "Calls it runs", w: 1.5}]
    : [{label: "Route"}, {label: "When", w: 1.5}, {label: "The caller supplies"}], rows, 420)));
  return {crumbs: [["Universe", "#/universe/graph"], ["States", "#/universe/states"], [s]], body};
}

/* ---------- Universe: one argument, with its options inside it ---------- */
function argPage(a) {
  if (kindOf(a) !== "Arg") return missing(a);
  const c = C(), options = into(a, "ONE_OF"), by = givenBy(a), accepted = out(a, "ACCEPTS"), users = [...out(a, "ALL_OF"), ...accepted];
  const body = [Summary({kind: "Argument", name: a, isMono: true, note: noteOf(a), tag: c && by.length ? Tag(says("gives " + a)) : null, facts: [
    {label: "What it is", value: options.length ? "A choice: exactly one option" : "A value"},
    {label: "Comes from", value: by.length ? links(by) : soft("the caller")},
    ...(c && by.length && (entry("gives " + a) || {}).their_name ? [{label: `Returned by ${nameOf(who)} as`, value: mono(entry("gives " + a).their_name)}] : [])]})];
  if (options.length) body.push(Section("Options", options.length, Table(c
    ? [{label: "Option"}, {label: "The option needs"}, {label: nameOf(who), w: "110px"}, {label: "Known there as", w: 1.3}]
    : [{label: "Option"}, {label: "The option needs"}, {label: "Decides the landing of"}],
    options.map(o => [mono(o), into(o, "ALL_OF").length ? links(into(o, "ALL_OF"), ", ") : soft("nothing"),
      ...(c ? [Tag(says(o)), (entry(o) || {}).their_name ? soft(entry(o).their_name) : null] : [links([...new Set(out(o, "SELECTS").map(t => into(t, "VIA")[0]))], ", ")])]))));
  if (by.length) body.push(Section("Given by", by.length, Table([{label: "Unit"}, {label: "On which landing", w: 2}],
    by.map(u => [link(u), D.units[u].table.gives.includes(a) ? soft("every landing") : links(D.units[u].table.rows.filter(r => r.gives.includes(a)).map(r => r.then).filter(Boolean), ", ")]))));
  body.push(Section("Used by", users.length, Table([{label: "Node"}, {label: "Kind", w: "110px"}, {label: "As", w: 2}],
    users.map(n => [link(n), kindOf(n) === "Option" ? "option" : kindOf(n).toLowerCase(),
      kindOf(n) === "Option" ? [soft("needed when "), mono(`${out(n, "ONE_OF")[0]} is ${n}`)] : kindOf(n) === "Feature" ? soft("what the feature needs") : soft(accepted.includes(n) ? "an optional input" : "an input")]))));
  return {crumbs: [["Universe", "#/universe/graph"], ["Arguments", "#/universe/arguments"], [a]], body};
}

function featurePage(f) {
  if (kindOf(f) !== "Feature") return missing(f);
  const c = C();
  const body = [Summary({kind: "Feature", name: f, isMono: true, note: noteOf(f), tag: c ? Tag(verdictOf(f)) : null}),
    Section("Needs", into(f, "ALL_OF").length, Table([{label: "Value"}, {label: "Given by", w: 2}, ...(c ? [{label: nameOf(who), w: "110px"}] : [])],
      into(f, "ALL_OF").map(v => [link(v), givenBy(v).length ? links(givenBy(v), ", ") : soft("nothing yet"), ...(c ? [Tag(says("gives " + v))] : [])])))];
  if (c) body.push(h("section", {class: "section"}, h("div", {class: "hero"}, h("div", {class: "part plain", style: "border-top: 0"}, Questions(c.questions.filter(q => neededFor(q) === f))))));
  return {crumbs: [["Universe", "#/universe/graph"], ["Features", "#/universe/features"], [f]], body};
}

/* ---------- Universe: the map ---------- */
function graphPage() {
  const bar = h("div", {class: "mapbar", id: "mapbar"});
  const fill = () => {
    const kids = [h("button", {class: "control", onclick: () => cy.fit(cy.nodes(".big"), 50)}, "Fit to screen")];
    if (mapSel) {
      const kind = kindOf(mapSel.id), n = (D.paths[mapSel.id] || []).length;
      kids.push(h("span", {class: "picked"}, soft(isCondition(mapSel.id) ? "condition" : kind === "Arg" ? "argument" : kind.toLowerCase()), mono(mapSel.id),
        verdictOf(mapSel.id) ? Tag(verdictOf(mapSel.id)) : null, h("a", {href: href(mapSel.id)}, "Open its page")));
      if (kind === "State" && n > 1) kids.push(h("label", {class: "control picker"}, h("span", {}, "Light up"),
        h("select", {onchange: e => { mapSel = {id: mapSel.id, route: e.target.value === "" ? null : +e.target.value}; paintMap(); fill(); }},
          h("option", {value: ""}, `all ${n} routes`), D.paths[mapSel.id].map((p, i) => h("option", {value: i, selected: mapSel.route === i}, p.steps.map(st => st.unit).join(" > "))))));
    } else kids.push(soft("Zoom in, or click a unit, to see what is inside it. Click a state to light up the routes to it."));
    bar.replaceChildren(...kids);
  };
  const key = (name, token) => h("span", {}, h("span", {class: "dot", style: `background: var(${token})`}), name);
  const legend = h("div", {class: "legend"}, C()
    ? [key("reachable, supported", "--ok-solid"), key("unknown", "--warn-solid"), key("blocked, unsupported", "--bad-solid"), key("no verdict to give", "--g-none")]
    : [key("state", "--g-state"), key("unit", "--g-unit"), key("transition", "--g-way"), key("argument", "--g-arg"), key("option", "--g-opt")]);
  const holder = h("div", {id: "cy", role: "img", "aria-label": "The map of the universe. Every node on it also has a page, reachable from the lists in the left bar."});
  fill();
  return {crumbs: [["Universe", "#/universe/graph"], ["Graph"]], body: [Summary({name: "Graph"}), bar, holder, legend], wide: true,
    after: () => buildMap(holder, id => { mapSel = id && !(mapSel && mapSel.id === id) ? {id} : null; paintMap(); fill(); })};
}

/* ---------- Connectors ---------- */
let filterText = "";
function connectorsPage() {
  const names = Object.keys(D.connectors);
  const wanted = filterText.split(/[\s,]+|\band\b/).filter(Boolean);
  const keyFor = word => kindOf(word) === "Unit" || kindOf(word) === "Option" ? word : null;
  const unknownWords = wanted.filter(w => !keyFor(w));
  const rows = names.filter(n => { const c = D.connectors[n]; return c.verdicts && wanted.filter(keyFor).every(w => (c.verdicts[w] || {}).verdict === "supported"); }).map(n => {
    const c = D.connectors[n], goals = Object.values(c.coverage.goals), can = goals.filter(g => g.verdict === "buildable").length;
    return [stack([h("a", {href: `#/connectors/${n}`}, nameOf(n)), soft(c.note)]), stack([`${can} of ${goals.length} buildable`,
      soft(["unknown", "blocked"].map(v => [goals.filter(g => g.verdict === v).length, v]).filter(x => x[0]).map(x => x.join(" ")).join(", "))]),
      stack([Tag(c.drift.drift ? "drift" : "up to date"), soft(c.drift.drift ? driftWords(c.drift) : c.drift.checked ? `checked against version ${c.drift.checked}` : "no version recorded")]), String(c.questions.length)];
  });
  const table = h("div", {id: "connector-rows"}, Table([{label: "Connector", w: 2}, {label: "States it can reach"}, {label: "Universe"}, {label: "Open questions", w: "130px"}], rows));
  const input = h("input", {type: "text", value: filterText, class: "mono", placeholder: "manual three_ds", oninput: e => { filterText = e.target.value; const p = connectorsPage(); document.getElementById("connector-rows").replaceWith(p.table); document.getElementById("filter-hint").replaceWith(p.hint); }});
  const hint = h("p", {class: "hint", id: "filter-hint"}, unknownWords.length ? `Not a unit or an option in the universe: ${unknownWords.join(", ")}` : "Type option or unit names, such as manual three_ds. A connector is shown when it supports every one.");
  return {crumbs: [["Connectors"]], table, hint, body: [Summary({name: "Connectors"}),
    h("section", {class: "section"}, h("label", {class: "field"}, Label("Show only connectors that support"), input), hint),
    Section("All connectors", rows.length, table),
    Section("Add a connector", null, [Code(null, "python3 -m specc template NAME > connectors/NAME.spec"),
      h("p", {class: "hint"}, "Adding one from the page is not built yet. This command writes an empty connector file; the skill file fills it from a documentation link.")])]};
}

/* ---------- drift: the universe has moved on since a connector file was checked against it ---------- */
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const driftWords = d => `${plural(d.lines.length, "line")}, ${d.routes.length ? plural(d.routes.length, "route") + " changed" : "no route changed"}`;
function DriftStrip(n, d) {                              // the app only shows it. The skill, run in Claude Code, does the fixing.
  const command = `/payment-spec-connector fix drift ${n}`;
  const copy = h("button", {class: "btn", type: "button", onclick: async e => {
    try { await navigator.clipboard.writeText(command); e.target.textContent = "Copied"; } catch (_) { e.target.textContent = "Select and copy"; }
  }}, "Copy");
  return h("section", {class: "drift", "aria-label": "Drift from the universe"},
    h("div", {class: "top"}, Tag("drift"), h("span", {}, (d.checked ? `Checked against universe version ${d.checked}.` : "This file records no universe version yet.") + ` The universe is now at version ${d.universe}.`),
      h("a", {href: `#/connectors/${n}/verdicts/drift`}, d.lines.length ? `See the ${plural(d.lines.length, "line")}` : "See what changed")),
    h("div", {class: "nums"},
      h("div", {}, Label("Lines to answer"), h("div", {class: "big"}, String(d.lines.length))),
      h("div", {}, Label("Routes changed"), h("div", {class: "big"}, String(d.routes.length))),
      h("div", {}, Label("To fix it, in Claude Code"), h("div", {class: "command"}, h("code", {class: "mono"}, command), copy))));
}

let mapGoal = "";
function connectorPage(n, tab, sub) {
  const c = D.connectors[n]; if (!c) return missing(n);
  const base = `#/connectors/${n}`;
  if (c.error) return {crumbs: [["Connectors", "#/connectors"], [nameOf(n)]], body: [Summary({kind: "Connector", name: nameOf(n)}), Notice("This connector file could not be read: " + c.error)]};
  const count = v => Object.values(c.verdicts).filter(x => x.verdict === v).length;
  const tabs = [["What it can build", null], ...(c.mapping ? [[`${nameOf(c.mapping.against)} mapping`, "mapping"]] : []), ["Pipeline", "pipeline"], ["Every verdict", "verdicts"]];
  const at = Math.max(0, tabs.findIndex(t => t[1] === (tab || null)));
  const body = [Summary({kind: "Connector", name: nameOf(n), note: c.note, facts: ["supported", "unsupported", "unknown"].map(v => ({label: v, big: true, value: String(count(v))}))}),
    c.drift.drift ? DriftStrip(n, c.drift) : null,
    Tabs(tabs.map(([label, key]) => ({label, href: key ? `${base}/${key}` : base})), at)];
  const was = who; who = n;                               // this page is about one connector, whatever the top bar says
  try {
    const key = tabs[at][1];
    if (!key) {
      if (c.problems.length) body.push(Section("Problems in this file", c.problems.length, Table([{label: "Problem"}], c.problems.map(p => [p]))));
      body.push(Section("States it can reach", Object.keys(c.coverage.goals).length, Table([{label: "State"}, {label: nameOf(n), w: "110px"}, {label: "Shortest route", w: 2}],
        Object.keys(c.coverage.goals).map(s => { const b = bestRoute(s); return [link(s), Tag(b.route.verdict), mono(b.route.run.join(" > "))]; }))));
      body.push(Section("Features", Object.keys(c.coverage.features).length, Table([{label: "Feature"}, {label: nameOf(n), w: "110px"}, {label: "Needs", w: 2}],
        Object.entries(c.coverage.features).map(([f, v]) => [link(f), Tag(v.verdict), links(v.needs.map(x => x.needs), ", ")]))));
      body.push(h("section", {class: "section"}, h("div", {class: "hero"}, h("div", {class: "part plain", style: "border-top: 0"}, Questions(c.questions)))));
      const outside = Object.entries(c.outside);
      body.push(Section("Not in the universe", outside.length, Table([{label: "Name"}, {label: "What it is", w: 2}, {label: "Evidence"}],
        outside.map(([name, o]) => [h("a", {class: "mono", href: `#/proposals/${name}`}, name), o.note || soft("no note in the file"), stack(Evidence(o.evidence))]), 320),
        h("a", {href: "#/proposals"}, "Review in Proposals")));
    } else if (key === "mapping") {
      const m = c.mapping, A = nameOf(m.against), B = nameOf(n), keep = mapGoal ? new Set(m.goals[mapGoal] || []) : null;
      const rows = m.rows.filter(r => !keep || keep.has(r.slot));
      const cell = side => side.name ? mono(side.name) : soft("no name recorded");
      const group = status => rows.filter(r => r.status === status);
      body.push(h("section", {class: "section"}, h("label", {class: "field", style: "max-width: 340px"}, Label("On the route to"),
        h("select", {onchange: e => { mapGoal = e.target.value; render(); }}, h("option", {value: ""}, "Every node"), Object.keys(m.goals).map(s => h("option", {value: s, selected: s === mapGoal}, s))))));
      const cols = [{label: A}, {label: "Universe node"}, {label: B}];
      body.push(Section("Both have it", group("pair").length, Table(cols, group("pair").map(r => [cell(r.first), mono(r.slot), cell(r.second)]), 420)));
      const tagged = list => list.map(r => [Tag(r.first.verdict), mono(r.slot), Tag(r.second.verdict)]);
      if (group("only first").length) body.push(Section(`Only ${A} has it`, group("only first").length, Table(cols, tagged(group("only first")))));
      if (group("only second").length) body.push(Section(`Only ${B} has it`, group("only second").length, Table(cols, tagged(group("only second")))));
      if (group("neither").length) body.push(Section("Neither has it", group("neither").length, Table(cols, tagged(group("neither")))));
      body.push(Section("Not settled", group("open").length, Table(cols, tagged(group("open")), 420)));
    } else if (key === "pipeline") {
      const mine = D.proposals.waiting.filter(p => p.from === n).length, done = D.proposals.approved.filter(p => p.from === n).length;
      const sources = D.sources.filter(s => s.connectors.includes(n)).length;
      const m = c.mapping, open = m ? m.rows.filter(r => r.status === "open").length : 0, matched = m ? m.rows.filter(r => r.status === "pair").length : 0;
      const later = [["Request", "The call as curl, and the route as one collection"], ["Sandbox check", `The call run against the sandbox, and the response checked against the verdicts`],
        ["Rust unit", "The one unit compiled and run alone, outside the full Prism build"], ["Pull request to Prism", "The working unit raised against Prism"], ["Prism tests", "Prism's own tests run on it"]];
      const stages = [
        ["Documentation", `${sources} source${sources === 1 ? "" : "s"} read`, sources ? "done" : "not started"],
        ["Connector file", `${count("supported")} supported, ${count("unsupported")} unsupported, ${count("unknown")} unknown.${c.drift.checked ? ` Checked against version ${c.drift.checked}.` : ""}`, c.problems.length ? "has problems" : c.drift.drift ? "drift" : "done"],
        ["Questions", `${c.questions.length} open`, c.questions.length ? "open" : "done"],
        ["Proposals", `${done} approved, ${mine} waiting`, mine ? "waiting" : "done"],
        [`${nameOf(D.base)} mapping`, m ? `${matched} nodes matched, ${open} not settled` : "This is the connector the others are mapped against", m ? (open ? "not settled" : "done") : "done"],
        ...later.map(([a, b]) => [a, b, "not built yet"])];
      body.push(Section("From documentation to Prism", `${stages.length} stages`, Table([{label: "Stage"}, {label: `For ${nameOf(n)}`, w: 2}, {label: "Status", w: "130px"}],
        stages.map(([a, b, status], i) => [`${i + 1}. ${a}`, soft(b), Tag(status)]))));
      const status = u => m ? (m.rows.find(r => r.slot === u) || {}).status : null;
      body.push(Section("Units", idsOf("Unit").length, Table([{label: "Unit"}, {label: "Stage reached"}, {label: "Next stage"}], idsOf("Unit").map(u => {
        const ok = says(u) === "supported", mapped = !m || status(u) === "pair";
        return [link(u), ok ? (mapped ? `5. ${nameOf(D.base)} mapping` : "2. Connector file") : "1. Documentation",
          ok ? (mapped ? "6. Request" : `5. ${nameOf(D.base)} mapping`) : "2. Connector file"]; }))));
    } else if (sub === "drift" || !sub) {
      const d = c.drift, every = Object.keys(c.verdicts).length;
      body.push(h("nav", {class: "seg", "aria-label": "Which lines"},
        h("a", {href: `${base}/verdicts`, class: sub ? null : "on", "aria-current": sub ? null : "true"}, "Every line ", h("span", {}, String(every))),
        h("a", {href: `${base}/verdicts/drift`, class: sub ? "on" : null, "aria-current": sub ? "true" : null}, "Drift ", h("span", {}, String(d.lines.length)))));
      if (sub && !d.drift) body.push(Notice(`No drift. ${nameOf(n)} is checked against universe version ${d.checked}, and the universe is at version ${d.universe}.`));
      if (sub && d.lines.length) body.push(Section(d.checked ? `New since version ${d.checked}` : "No verdict yet", d.lines.length, Table([{label: "Universe line", w: 2}, {label: "Brought in by"}, {label: nameOf(n), w: "110px"}],
        d.lines.map(l => [mono(l.line), l.proposal ? [h("a", {href: `#/proposals/${l.proposal}`}, l.proposal), soft(` version ${l.since}`)] : soft(`version ${l.since}`), Tag("no answer")]), 480)));
      if (sub && d.routes.length) body.push(Section("Routes changed", d.routes.length, Table([{label: "State"}, {label: "Now", w: "110px"}, {label: "Before", w: "110px"}, {label: "Shortest route", w: 2}],
        d.routes.map(r => [link(r.state), Tag(r.verdict), r.was ? Tag(r.was.verdict) : soft("new"), mono(r.run.join(" > "))]))));
      if (!sub) body.push(Section("Every verdict", every, Table([{label: "Universe node"}, {label: nameOf(n), w: "110px"}, {label: "Known there as", w: 1.4}, {label: "Evidence"}],
        Object.entries(c.verdicts).map(([k, v]) => [k.startsWith("gives ") ? [soft("gives "), link(k.slice(6))] : link(k, isCondition(k) ? k : kindOf(k) === "Option" ? `${out(k, "ONE_OF")[0]} is ${k}` : k),
          Tag(v.verdict), stack([v.their_name ? mono(v.their_name) : null, v.note ? soft(v.note) : null]), stack(Evidence(v.evidence))]))));
    }
  } finally { who = was; }
  return {crumbs: [["Connectors", "#/connectors"], [nameOf(n), tabs[at][1] ? base : null], ...(tabs[at][1] ? [[tabs[at][0]]] : [])], body};
}

/* ---------- Proposals ---------- */
const statusOf = p => p.draft ? "ready to review" : "needs a draft";
function proposalsPage(tab) {
  const w = D.proposals.waiting, a = D.proposals.approved, at = tab === "approved" ? 1 : 0;
  const body = [Summary({name: "Proposals", tag: h("a", {class: "btn", href: "#/proposals/new", style: "margin-left: auto; display: inline-flex; align-items: center; text-decoration: none; font-size: var(--t-sm); font-weight: 400; color: var(--text)"}, "New proposal"),
    facts: [{label: "Ready to review", big: true, value: String(w.filter(p => p.draft).length)},
    {label: "Need a draft", big: true, value: String(w.filter(p => !p.draft).length)}, {label: "Approved", big: true, value: String(a.length)}]}),
    Tabs([{label: "Waiting", href: "#/proposals"}, {label: "Approved", href: "#/proposals/approved"}], at)];
  const cols = [{label: "Proposal"}, {label: "Raised by", w: "130px"}, {label: "Status", w: "140px"}];
  const row = (p, status) => [stack([h("a", {class: "mono", href: `#/proposals/${p.proposal}`}, p.proposal), soft(p.note || p.why || "no note in the file")]),
    fromLink(p), Tag(status)];
  body.push(at ? Table(cols, a.map(p => row(p, "approved"))) : Table(cols, [...w].sort((x, y) => y.draft - x.draft).map(p => row(p, statusOf(p)))));
  return {crumbs: [["Proposals"]], body};
}
function proposalPage(name) {
  const waiting = D.proposals.waiting.find(p => p.proposal === name), approved = D.proposals.approved.find(p => p.proposal === name);
  const p = waiting || approved; if (!p) return missing(name);
  const pre = p.preview, lines = (pre ? pre.lines : p.lines) || "";
  const body = [Summary({kind: "Proposal", name, isMono: true, tag: Tag(approved ? "approved" : statusOf(p)), facts: [
    {label: "Raised by", value: fromLink(p)},
    ...(pre ? [{label: "Universe version", value: `${pre.version[0]} to ${pre.version[1]}`}, {label: "Adds", value: `${Object.keys(pre.adds).length} nodes, ${pre.arrows_added} arrows`}] : [])]})];
  body.push(Section("Why", null, [h("p", {style: "margin: 0 0 var(--s2); max-width: 760px"}, (pre && pre.why) || p.why || p.note || "No reason was given."),
    p.evidence && p.evidence.length ? h("div", {style: "display: flex; flex-wrap: wrap; gap: var(--s1) var(--s4)"}, soft("Evidence"), Evidence(p.evidence.map(url => ({url, names: []})))) : null]));
  if (p.preview_error) body.push(Section("The draft has a problem", null, Notice(p.preview_error)));
  if (lines) body.push(Section(approved ? "What it added" : "What it adds", null, Code("universe/payments.spec", lines.split("\n").map(l => h("span", {class: "add"}, l || " ")))));
  else body.push(Section("What it adds", null, Notice(`No draft yet. A draft is a file, proposals/${name}.proposal, with the spec lines to add.`)));
  if (pre) {
    body.push(Section("What changes if it is approved", null, [
      Table([{label: "New node"}, {label: "Kind"}], Object.entries(pre.adds).map(([id, kind]) => [mono(id), kind === "Arg" ? "argument" : kind.toLowerCase()]), 320),
      h("div", {style: "height: var(--s4)"}),
      Object.keys(p.verdicts || {}).length ? Table([{label: "Connector"}, {label: "Universe node"}, {label: "Verdict it comes with", w: "160px"}],
        Object.entries(p.verdicts).flatMap(([c, vs]) => Object.entries(vs).map(([k, v]) => [h("a", {href: `#/connectors/${c}`}, nameOf(c)), mono(k), Tag(v)])), 320) : null,
      h("div", {style: "height: var(--s4)"}), Consequences(pre.consequences),
      pre.problems.length ? [h("div", {style: "height: var(--s4)"}), Table([{label: "Problem"}], pre.problems.map(x => [x]))] : null]));
    body.push(Section("Approve it", null, [Code(null, `python3 -m specc approve ${name} --by YOUR_NAME`),
      h("p", {class: "hint"}, "Approving from the page is not built yet. This command writes the lines into the universe, raises its version and makes one commit.")]));
  }
  return {crumbs: [["Proposals", "#/proposals"], [name]], body};
}

const SKELETON = {
  unit: "unit NAME\n  @note What it does.\n  from STATE\n  needs VALUE\n  gives VALUE\n\n  when ARG is OPTION\n  then STATE\n\n  maybe STATE",
  arg: "arg NAME: OPTION | OPTION\n  @note What the choice is.\n  OPTION needs VALUE",
  feature: "feature NAME needs VALUE",
  state: "state NAME",
};
const draft = {name: "", by: store.get("by") || "", why: "", lines: "", result: null, error: null, said: null};
function newProposalPage() {
  const out = h("div", {}), offer = h("div", {class: "offer"}), add = h("button", {class: "btn primary", type: "button"}, "Add to the queue");
  let timer = null, offered = null, asked = 0;
  const nameOk = () => /^[a-z][a-z0-9_]*$/.test(draft.name);
  const ready = () => D.live && nameOk() && draft.by.trim() && draft.result && !draft.result.problems.length && !draft.error;
  const paint = () => {
    add.disabled = !ready();
    const kids = [];
    if (!D.live) kids.push(Notice("Checking the lines and adding to the queue need the running tool. Start it with: python3 -m specc ui"));
    else if (!draft.lines.trim()) kids.push(h("p", {class: "hint"}, "The check runs as you type."));
    else if (draft.error) kids.push(Section("Check", null, Notice(draft.error)));
    else if (draft.result) {
      const r = draft.result;
      kids.push(Section("Check", null, h("div", {class: "table"}, h("div", {class: "facts", style: "margin: 0; padding: var(--s3) var(--s4); border: 0"},
        [["Problems", String(r.problems.length), true], ["Universe version", `${r.version[0]} to ${r.version[1]}`], ["Adds", `${Object.keys(r.adds).length} nodes, ${r.arrows_added} arrows`]]
          .map(([label, value, big]) => h("div", {class: "fact"}, Label(label), h("div", {class: "value" + (big ? " big" : "")}, value)))))));
      if (r.problems.length) kids.push(Section("Problems", r.problems.length, Table([{label: "Problem"}], r.problems.map(x => [x]))));
      kids.push(Section("What changes if it is approved", null, [
        Table([{label: "New node"}, {label: "Kind"}], Object.entries(r.adds).map(([id, kind]) => [mono(id), kind === "Arg" ? "argument" : kind.toLowerCase()]), 320),
        h("div", {style: "height: var(--s4)"}), Consequences(r.consequences)]));
    }
    if (draft.said) kids.push(Notice(draft.said));
    out.replaceChildren(...kids.flat(Infinity).filter(Boolean));
  };
  const check = async () => {
    if (!D.live || !draft.lines.trim()) { draft.result = draft.error = null; return paint(); }
    const mine = ++asked, answer = await ask("/api/check", {lines: draft.lines}).catch(e => ({ok: false, error: "The running tool did not answer. Is it still running?"}));
    if (mine !== asked) return;                         // a newer check is on its way
    draft.result = answer.ok ? answer.result : null; draft.error = answer.ok ? null : answer.error; paint();
  };
  const area = h("textarea", {class: "editor", rows: 12, spellcheck: "false", "aria-label": "The spec lines to add", placeholder: "unit"});
  area.value = draft.lines;
  const lineAt = () => { const at = area.selectionStart, start = area.value.lastIndexOf("\n", at - 1) + 1; let end = area.value.indexOf("\n", at); if (end < 0) end = area.value.length; return {start, end, text: area.value.slice(start, end)}; };
  const look = () => {                                  // the first word of a line, alone on it, offers that line's skeleton
    const line = lineAt(); offered = SKELETON[line.text] ? line : null;
    offer.replaceChildren(...(offered ? [h("span", {class: "key"}, "Tab"), ` inserts the skeleton of ${line.text === "arg" ? "an argument" : "a " + line.text}. `, h("span", {class: "key"}, "Esc"), " keeps what you typed."]
      : ["Type the first word of a line and its skeleton is offered: ", ...["unit", "arg", "feature", "state"].flatMap(w => [mono(w), " "])]));
  };
  area.addEventListener("input", () => { draft.lines = area.value; draft.said = null; look(); clearTimeout(timer); timer = setTimeout(check, 350); });
  area.addEventListener("keyup", look); area.addEventListener("click", look);
  area.addEventListener("keydown", e => {
    if (e.key === "Escape" && offered) { offered = null; offer.replaceChildren(); }
    if (e.key !== "Tab" || !offered || e.shiftKey) return;
    e.preventDefault();
    const text = SKELETON[offered.text];
    area.setRangeText(text, offered.start, offered.end, "end");
    const first = area.value.indexOf("NAME", offered.start); if (first >= 0) area.setSelectionRange(first, first + 4);
    area.dispatchEvent(new Event("input"));
  });
  const field = (label, key, placeholder, isMono) => { const i = h("input", {type: "text", placeholder, class: isMono ? "mono" : null}); i.value = draft[key];
    i.addEventListener("input", () => { draft[key] = i.value; draft.said = null; paint(); }); return h("label", {class: "field"}, Label(label), i); };
  const why = h("textarea", {rows: 2, placeholder: "What is missing from the universe, and where you saw it"}); why.value = draft.why;
  why.addEventListener("input", () => { draft.why = why.value; });
  add.addEventListener("click", async () => {
    add.disabled = true;
    const answer = await ask("/api/propose", {name: draft.name, by: draft.by, why: draft.why, lines: draft.lines}).catch(e => ({ok: false, error: "The running tool did not answer. Is it still running?"}));
    if (!answer.ok) { draft.said = "Not added: " + answer.error; return paint(); }
    store.set("by", draft.by.trim());
    const made = answer.result.name; Object.assign(draft, {name: "", why: "", lines: "", result: null, error: null, said: null});
    location.hash = `#/proposals/${made}`; location.reload();              // the page is rebuilt from the files, now with the new proposal
  });
  look();
  return {crumbs: [["Proposals", "#/proposals"], ["New proposal"]], after: () => { paint(); if (draft.lines.trim()) check(); }, body: [Summary({name: "New proposal"}),
    h("section", {class: "section"}, h("div", {class: "form3"}, field("Name", "name", "void", true), field("Raised by", "by", "Your name"), h("span")),
      h("label", {class: "field", style: "margin-top: var(--s4)"}, Label("Why"), why)),
    Section("What it adds", null, h("div", {class: "code"}, h("div", {class: "file"}, "universe/payments.spec"), area, offer), h("a", {href: "#/language"}, "Language cheat sheet")),
    out,
    h("section", {class: "section", style: "display: flex; gap: var(--s2); align-items: center; padding-top: var(--s4); border-top: 1px solid var(--line)"}, add,
      h("a", {class: "btn", href: "#/proposals", style: "display: inline-flex; align-items: center; text-decoration: none; color: var(--text); border-color: var(--line)"}, "Cancel"),
      h("span", {class: "hint", style: "margin: 0 0 0 var(--s3)"}, "It joins the queue. The universe changes only when the proposal is approved."))]};
}
function languagePage() {
  const L = D.language || {};
  return {crumbs: [["The language"]], body: [Summary({name: "The language", note: "Every unit has the same shape: its signature on top, then the ways it can go."}),
    L.example ? Section("One of everything", null, Code(null, L.example)) : Notice("The language section of the README was not found."),
    (L.rows || []).length ? Section("What each line means", null, Table([{label: "You write"}, {label: "It means", w: 1.5}, {label: "In the graph", w: 1.5}], L.rows.map(r => [mono(r[0]), r[1], mono(r[2])]))) : null,
    (L.rules || []).length ? Section("Rules the tool enforces", null, h("ul", {class: "list"}, L.rules.map(r => h("li", {}, r)))) : null]};
}

/* ---------- Sources ---------- */
function sourcesPage() {
  return {crumbs: [["Sources"]], body: [Summary({name: "Sources"}), h("ul", {class: "list"}, D.sources.map(s => h("li", {}, Tag(s.kind),
    s.kind === "link" ? h("a", {class: "addr mono", href: s.address, target: "_blank", rel: "noopener"}, s.address) : h("span", {class: "addr mono"}, s.address),
    h("span", {class: "end"}, "no stored copy yet"))))]};
}
const missing = name => ({crumbs: [["Not found"]], body: [Summary({name: "Not found"}), Notice(`Nothing in the spec files is called "${name}".`)]});

/* ---------- the shell ---------- */
function route() {
  const p = parts();
  if (!p.length) return graphPage();
  if (p[0] === "universe") {
    if (!p[1] || p[1] === "graph") return graphPage();
    if (!p[2]) return TITLE[p[1]] ? listPage(p[1]) : missing(p[1]);
    return p[1] === "units" ? unitPage(p[2], p[3]) : p[1] === "states" ? statePage(p[2]) : p[1] === "arguments" ? argPage(p[2]) : p[1] === "features" ? featurePage(p[2]) : missing(p[2]);
  }
  if (p[0] === "connectors") return p[1] ? connectorPage(p[1], p[2], p[3]) : connectorsPage();
  if (p[0] === "proposals") return p[1] === "new" ? newProposalPage() : !p[1] || p[1] === "approved" ? proposalsPage(p[1]) : proposalPage(p[1]);
  if (p[0] === "language") return languagePage();
  if (p[0] === "sources") return sourcesPage();
  return missing(p.join("/"));
}
function sideBar() {
  const p = parts(), place = p[0] || "universe", sub = place === "universe" ? (p[1] || "graph") : null;
  const item = (label, to, on, n, isSub) => h("a", {href: to, class: (isSub ? "sub " : "") + (on ? "on" : ""), "aria-current": on ? "page" : null}, h("span", {}, label), n != null ? h("span", {class: "n"}, n) : null);
  document.getElementById("side").replaceChildren(
    item("Universe", "#/universe/graph", false), item("Graph", "#/universe/graph", sub === "graph", null, true),
    item("Units", "#/universe/units", sub === "units", idsOf("Unit").length, true), item("States", "#/universe/states", sub === "states", D.states.length, true),
    item("Arguments", "#/universe/arguments", sub === "arguments", idsOf("Arg").length, true), item("Features", "#/universe/features", sub === "features", idsOf("Feature").length, true),
    h("div", {class: "gap"}),
    item("Connectors", "#/connectors", place === "connectors", Object.keys(D.connectors).length), item("Proposals", "#/proposals", place === "proposals", D.proposals.waiting.length),
    item("Sources", "#/sources", place === "sources", D.sources.length),
    h("div", {class: "foot"}, `Universe version ${D.version}`, h("br"), `${Object.keys(D.graph.nodes).length} nodes, ${D.arrows} arrows`, h("br"), `${D.problems.length} problem${D.problems.length === 1 ? "" : "s"}`));
}
function render() {
  if (cy) { clearInterval(pulse); pulse = null; cy.destroy(); cy = null; }
  const p = route();
  document.getElementById("crumbs").replaceChildren(...p.crumbs.flatMap(([label, to], i) => [i ? " / " : "", to ? h("a", {href: to}, label) : h("span", {class: i === p.crumbs.length - 1 ? "here" : null}, label)]));
  const box = document.getElementById("in");
  box.style.maxWidth = p.wide ? "none" : "";
  box.replaceChildren(...p.body.flat(Infinity).filter(Boolean));
  document.title = p.crumbs.map(c => c[0]).reverse().join(" · ") + " · Spec graph";
  sideBar();
  if (p.after) p.after();
}
function setTheme(mode) {
  document.documentElement.dataset.theme = mode;
  document.getElementById("theme").textContent = mode === "dark" ? "Light mode" : "Dark mode";
  if (cy) { cy.style(mapSheet()); level(); paintMap(); }
}

if (D.error) {
  document.getElementById("in").replaceChildren(Summary({name: "The spec file could not be read"}), Notice(D.error));
} else {
  const pick = document.getElementById("who");
  pick.append(h("option", {value: ""}, "None"), ...Object.keys(D.connectors).map(n => h("option", {value: n}, nameOf(n))));
  who = D.connectors[store.get("connector")] ? store.get("connector") : null;
  pick.value = who || "";
  pick.addEventListener("change", () => { who = pick.value || null; store.set("connector", who); render(); });
  const places = {};
  Object.keys(D.graph.nodes).forEach(id => { if (kindOf(id) !== "Transition") places[id] = href(id); });
  Object.keys(D.connectors).forEach(n => places[nameOf(n)] = `#/connectors/${n}`);
  D.proposals.waiting.concat(D.proposals.approved).forEach(p => { if (!places[p.proposal]) places[p.proposal] = `#/proposals/${p.proposal}`; });
  document.getElementById("names").append(...Object.keys(places).sort().map(n => h("option", {value: n})));
  const search = document.getElementById("search");
  search.addEventListener("change", () => { const to = places[search.value.trim()]; if (to) { search.value = ""; location.hash = to; } });
  document.getElementById("toggle-side").addEventListener("click", () => { const app = document.getElementById("app"); app.classList.toggle("closed"); store.set("side", app.classList.contains("closed") ? "closed" : null); if (cy) cy.resize(); });
  if (store.get("side") === "closed") document.getElementById("app").classList.add("closed");
  document.getElementById("theme").addEventListener("click", () => { const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; store.set("theme", next); setTheme(next); });
  setTheme(store.get("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  addEventListener("hashchange", () => { document.getElementById("page").scrollTop = 0; render(); });
  render();
}
