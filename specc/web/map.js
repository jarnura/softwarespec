/* ---------- where the states go: layers left to right, a unit between a state and where it can land ---------- */
function layout() {
  const moves = D.machine.map(([a, u, b]) => ({a, u, b}));
  const layer = {};
  D.states.forEach(s => layer[s] = 0);
  for (let i = 0; i < D.states.length; i++) for (const m of moves) layer[m.b] = Math.max(layer[m.b], layer[m.a] + 1);
  const onPicture = new Set(moves.flatMap(m => [m.a, m.b]));
  const depth = Math.max(0, ...Object.values(layer));
  const cols = Array.from({length: depth + 1}, () => []);
  const item = {};
  D.states.filter(s => onPicture.has(s)).forEach(s => { item[s] = {id: s, kind: "state", up: [], down: []}; cols[layer[s]].push(item[s]); });
  const edges = [];
  for (const m of moves) {                           // a long edge gets a waypoint in every layer it crosses
    const chain = [item[m.a]];
    for (let l = layer[m.a] + 1; l < layer[m.b]; l++) { const d = {id: m.u + ">" + m.b + "@" + l, kind: "way", up: [], down: []}; cols[l].push(d); chain.push(d); }
    chain.push(item[m.b]);
    for (let i = 1; i < chain.length; i++) { chain[i].up.push(chain[i - 1]); chain[i - 1].down.push(chain[i]); }
    edges.push({...m, ways: chain.slice(1, -1)});
  }
  cols.forEach(col => col.forEach((it, i) => it.order = i));
  const mean = list => list.length ? list.reduce((t, x) => t + x.order, 0) / list.length : null;
  for (let pass = 0; pass < 6; pass++) {
    for (const col of (pass % 2 ? cols.slice().reverse() : cols)) {
      col.forEach(it => { const v = mean(pass % 2 ? it.down : it.up); it.key = v == null ? it.order : v; });
      col.sort((p, q) => p.key - q.key || p.order - q.order);
      col.forEach((it, i) => it.order = i);
    }
  }
  const GAP = {state: 70, way: 30}, COL = 380;
  const heights = cols.map(col => col.reduce((t, it) => t + GAP[it.kind], 0));
  const tall = Math.max(...heights);
  cols.forEach((col, l) => {
    let y = (tall - heights[l]) / 2;
    col.forEach(it => { it.x = l * COL; it.y = y + GAP[it.kind] / 2; y += GAP[it.kind]; });
  });
  const units = {}, bySource = {};
  for (const m of moves) (bySource[m.a] = bySource[m.a] || new Set()).add(m.u);
  for (const [s, set] of Object.entries(bySource))
    [...set].forEach((u, i, list) => units[s + ">" + u] = {unit: u, from: s, x: item[s].x + COL / 2 - 20, y: item[s].y + (i - (list.length - 1) / 2) * 52});
  return {item, edges, units};
}

function maybeEdge(unit, target) {                   // every transition to this state is one the caller cannot choose
  const rows = D.units[unit].table.rows.filter(r => r.then === target);
  return rows.length > 0 && rows.every(r => !r.caller_chooses);
}

/* ---------- the map: every node a dot, in a place that never changes ---------- */
const SIZE = {State: 46, Unit: 40, Feature: 34, Transition: 13, Arg: 15, Option: 10};
const BIG = k => k === "State" || k === "Unit" || k === "Feature";

function mapPositions() {
  const L = layout(), P = {}, fixed = new Set(), SX = 1.35, SY = 2.3;
  const put = (id, x, y, pin) => { P[id] = {x, y}; if (pin) fixed.add(id); };
  for (const it of Object.values(L.item)) put(it.id, it.x * SX, it.y * SY, true);
  for (const u of Object.values(L.units)) if (!P[u.unit]) put(u.unit, u.x * SX, u.y * SY, true);
  const ys = Object.values(P).map(p => p.y), top = Math.min(...ys), bottom = Math.max(...ys);
  const ids = Object.keys(D.graph.nodes), kind = id => D.graph.nodes[id].kind;
  ids.filter(id => kind(id) === "Unit" && !P[id]).forEach((u, i) => put(u, 150 + i * 420, bottom + 300, true));   // units that change no state
  ids.filter(id => kind(id) === "Feature").forEach((f, i) => put(f, 700 + i * 380, top - 250, true));
  ids.filter(id => kind(id) === "State" && !P[id]).forEach((st, i) => put(st, i * 300, bottom + 560, true));
  const arrows = D.graph.arrows, next = (id, type, out) => arrows.filter(a => a[0] === type && a[out ? 1 : 2] === id).map(a => a[out ? 2 : 1]);
  const spin = (i, r) => ({x: Math.cos(i * 2.399963) * r, y: Math.sin(i * 2.399963) * r});      // the golden angle: spread, and the same every time
  ids.filter(id => kind(id) === "Transition").forEach((t, i) => {
    const u = P[next(t, "VIA", false)[0]], to = P[next(t, "TARGET", true)[0]];
    if (to) put(t, u.x + (to.x - u.x) * 0.42, u.y + (to.y - u.y) * 0.42 + (i % 2 ? 14 : -14)); else put(t, u.x + 40, u.y + 120);
  });
  const near = id => arrows.filter(a => (a[1] === id || a[2] === id)).map(a => a[1] === id ? a[2] : a[1]).filter(n => P[n]);
  const centre = list => ({x: list.reduce((t, n) => t + P[n].x, 0) / list.length, y: list.reduce((t, n) => t + P[n].y, 0) / list.length});
  ids.filter(id => kind(id) === "Arg").forEach((a, i) => { const c = centre(near(a).length ? near(a) : Object.keys(P)), o = spin(i, 150); put(a, c.x + o.x, c.y + o.y); });
  ids.filter(id => kind(id) === "Option").forEach((o, i) => { const c = centre(near(o).length ? near(o) : Object.keys(P)), d = spin(i, 70); put(o, c.x + d.x, c.y + d.y); });
  // Settle the small nodes: they push each other apart, and each arrow pulls like a spring. Big nodes do not move.
  const REST = {ONE_OF: 62, ALL_OF: 150, ACCEPTS: 260, VIA: 120, TARGET: 170, PRODUCES: 110, SELECTS: 190}, PULL = {SELECTS: 0.006, ACCEPTS: 0.03};
  const free = ids.filter(id => !fixed.has(id));
  for (let step = 0; step < 420; step++) {
    const F = {}; free.forEach(id => F[id] = {x: 0, y: 0});
    const heat = 14 * (1 - step / 420) + 0.5;
    for (const a of free) for (const b of ids) {
      if (a === b) continue;
      let dx = P[a].x - P[b].x, dy = P[a].y - P[b].y, d2 = dx * dx + dy * dy || 1;
      const push = (BIG(kind(b)) ? 5200 : 2600) / d2, d = Math.sqrt(d2);
      F[a].x += dx / d * push * 10; F[a].y += dy / d * push * 10;
    }
    for (const [type, a, b] of arrows) {
      if (!(type in REST)) continue;
      const dx = P[b].x - P[a].x, dy = P[b].y - P[a].y, d = Math.sqrt(dx * dx + dy * dy) || 1, f = (d - REST[type]) * (PULL[type] || 0.05);
      if (F[a]) { F[a].x += dx / d * f; F[a].y += dy / d * f; }
      if (F[b]) { F[b].x -= dx / d * f; F[b].y -= dy / d * f; }
    }
    for (const id of free) {
      const m = Math.sqrt(F[id].x ** 2 + F[id].y ** 2) || 1, k = Math.min(m, heat) / m;
      P[id].x += F[id].x * k; P[id].y += F[id].y * k;
    }
  }
  return P;
}

function elementsOfMap() {
  const P = mapPositions(), out = [];
  for (const [id, n] of Object.entries(D.graph.nodes))
    out.push({data: {id, label: id, kind: n.kind, s: SIZE[n.kind]}, position: P[id], classes: BIG(n.kind) ? "big" : "small"});
  D.graph.arrows.forEach(([type, a, b], i) => out.push({data: {id: `a${i}`, source: a, target: b, type},
    classes: (BIG(kindOf(a)) && BIG(kindOf(b)) ? "road" : "lane")}));
  for (const [a, u, b] of D.machine)                 // far away, a unit points straight at where it can land
    out.push({data: {id: `move ${u} ${b}`, source: u, target: b, type: "MOVES_TO"}, classes: "road far-only" + (maybeEdge(u, b) ? " maybe" : "")});
  return out;
}


/* ---------- the map, drawn with the tokens of the current theme ---------- */
const NEAR = 0.62;                                   // zoom at which the small nodes appear
let cy = null, mapSel = null, pulse = null, flown = null;

function mapSheet() {
  const dot = (kind, c) => ({selector: `node[kind = "${kind}"]`, style: {"background-color": css(c)}});
  const verdict = (name, c) => ({selector: `node.${name}`, style: {"background-color": css(c), "border-color": css(c)}});
  return [
    {selector: "node", style: {shape: "ellipse", width: "data(s)", height: "data(s)", label: "data(label)", "border-width": 0,
      color: css("--text"), "font-size": 13, "text-valign": "bottom", "text-margin-y": 5, "font-family": css("--font"),
      "text-background-color": css("--surface"), "text-background-opacity": 0.85, "text-background-padding": 2, "text-background-shape": "roundrectangle"}},
    {selector: "node.big", style: {"font-size": 21, "font-weight": 600, "text-margin-y": 7}},
    {selector: 'node[kind = "Unit"]', style: {"font-family": css("--mono"), "font-size": 19}},
    {selector: "node.small", style: {"font-size": 11, color: css("--text-2"), "text-margin-y": 3, "min-zoomed-font-size": 8}},
    dot("State", "--g-state"), dot("Unit", "--g-unit"), dot("Transition", "--g-way"), dot("Arg", "--g-arg"), dot("Option", "--g-opt"),
    {selector: 'node[kind = "Feature"]', style: {"background-color": css("--surface"), "border-width": 4, "border-color": css("--g-unit")}},
    {selector: "node.plain", style: {"background-color": css("--g-none"), "border-color": css("--g-none")}},
    verdict("supported", "--ok-solid"), verdict("buildable", "--ok-solid"), verdict("available", "--ok-solid"), verdict("unknown", "--warn-solid"),
    verdict("unsupported", "--bad-solid"), verdict("blocked", "--bad-solid"), verdict("notavailable", "--bad-solid"),
    {selector: "edge", style: {width: 1, "line-color": css("--line"), "curve-style": "straight", "target-arrow-shape": "none"}},
    {selector: "edge.road", style: {width: 2.5, "line-color": css("--g-road"), "target-arrow-shape": "triangle", "target-arrow-color": css("--g-road"), "arrow-scale": 0.8}},
    {selector: 'edge[type = "VIA"], edge[type = "TARGET"]', style: {width: 1.6, "line-color": css("--g-road")}},
    {selector: 'edge[type = "TARGET"]', style: {"target-arrow-shape": "triangle", "target-arrow-color": css("--g-road"), "arrow-scale": 0.7}},
    {selector: 'edge[type = "SELECTS"]', style: {"line-style": "dotted"}},
    {selector: 'edge[type = "ACCEPTS"]', style: {"line-style": "dashed", "line-dash-pattern": [2, 4]}},
    {selector: "edge.maybe", style: {"line-style": "dashed"}},
    {selector: ".dim", style: {opacity: 0.13, "text-opacity": 0}},
    {selector: ".gone", style: {opacity: 0, "text-opacity": 0, events: "no"}},
    {selector: "node.sel", style: {"underlay-color": css("--accent"), "underlay-opacity": 0.28, "underlay-padding": 9, "underlay-shape": "ellipse"}},
    {selector: "edge.hot", style: {width: 3, "line-color": css("--accent"), "target-arrow-color": css("--accent"), "z-index": 9}},
    {selector: "node.pulse", style: {"underlay-color": css("--accent"), "underlay-opacity": 0.55, "underlay-padding": 15, "underlay-shape": "ellipse"}},
    {selector: "edge.pulse", style: {width: 5}},
  ];
}

/* Far away only the big nodes show. Close up the small ones appear, and the straight roads give way to the real arrows. */
function level() {
  if (!cy) return;
  const close = cy.zoom() >= NEAR;
  cy.batch(() => {
    cy.elements(".small, .lane").toggleClass("gone", !close);
    cy.elements(".far-only").toggleClass("gone", close);
  });
}

function buildMap(container, onPick) {
  clearInterval(pulse); pulse = null; flown = null;
  if (cy) cy.destroy();
  cy = cytoscape({container, elements: elementsOfMap(), style: mapSheet(), minZoom: 0.15, maxZoom: 3, layout: {name: "preset", padding: 40}});
  cy.on("tap", "node", ev => onPick(ev.target.id()));
  cy.on("tap", ev => { if (ev.target === cy) onPick(null); });
  cy.on("zoom", level);
  cy.fit(cy.nodes(".big"), 50);
  level();
  paintMap();
}

/* The nodes and arrows that the selection lights up; everything else is dimmed. */
function lit() {
  if (!mapSel || !cy.$id(mapSel.id).length) return null;
  if (kindOf(mapSel.id) !== "State") return cy.$id(mapSel.id).closedNeighborhood();
  const all = D.paths[mapSel.id] || [], routes = all.filter((p, i) => mapSel.route == null || mapSel.route === i);
  if (!routes.length) return cy.$id(mapSel.id);
  let hot = cy.collection();
  const judged = goal(mapSel.id);
  if (judged) routes.forEach(p => judged.routes[all.indexOf(p)].run.forEach(u => hot = hot.union(cy.$id(u))));
  for (const p of routes) for (const st of p.steps) {
    const chain = [st.from, st.unit, st.transition, st.to];
    hot = hot.union(cy.$id(st.unit).edgesTo(cy.$id(st.to)));
    chain.forEach((id, i) => { hot = hot.union(cy.$id(id)); if (i) hot = hot.union(cy.$id(chain[i - 1]).edgesTo(cy.$id(id))); });
  }
  return hot;
}

function paintMap() {
  if (!cy) return;
  cy.batch(() => {
    cy.elements().removeClass("dim hot sel plain supported unsupported unknown buildable blocked available notavailable");
    cy.nodes().forEach(n => { const v = verdictOf(n.id()); if (v) n.addClass(v.replace(/\s+/g, "")); else if (who) n.addClass("plain"); });
    const hot = lit();
    if (hot) { cy.elements().not(hot).addClass("dim"); hot.edges().addClass("hot"); }
    if (mapSel) cy.$id(mapSel.id).addClass("sel");
  });
  if (mapSel && cy.$id(mapSel.id).length) {            // fly to what was picked, close enough to see inside it
    const me = cy.$id(mapSel.id), inside = me.connectedEdges().not(".far-only").connectedNodes();
    const around = kindOf(mapSel.id) === "State" ? lit() : me.union(inside).union(inside.filter('[kind = "Arg"]').incomers('node[kind = "Option"]'));
    const key = mapSel.id + "/" + mapSel.route;
    if (flown !== key) {
      const box = around.boundingBox(), fits = Math.min(cy.width() / (box.w + 160), cy.height() / (box.h + 160));
      const zoom = kindOf(mapSel.id) === "State" ? fits : Math.min(1.5, Math.max(fits, NEAR * 1.2));
      cy.stop(); cy.animate({center: {eles: around}, zoom, duration: 400, complete: level});
    }
    flown = key;
  } else flown = null;
  travel();
}

/* The route to a goal, in the order it is travelled: for a connector, the calls it must run first are on it too. */
function travel() {
  clearInterval(pulse); pulse = null;
  if (!mapSel || kindOf(mapSel.id) !== "State" || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const paths = D.paths[mapSel.id] || [], i = mapSel.route == null ? 0 : mapSel.route, p = paths[i];
  if (!p) return;
  const judged = goal(mapSel.id) ? goal(mapSel.id).routes[i] : null, onPath = p.steps.map(st => st.unit);
  const first = judged ? judged.run.filter(u => !onPath.includes(u)) : [];
  const stops = [...first, ...p.steps.flatMap((st, j) => (j ? [] : [st.from]).concat([st.unit, st.transition, st.to]))];
  const run = () => stops.forEach((id, n) => setTimeout(() => {
    if (!cy || cy.destroyed()) return;
    const node = cy.$id(id); if (!node.length || node.hasClass("gone")) return;
    node.flashClass("pulse", 420);
    if (n) cy.$id(stops[n - 1]).edgesTo(node).flashClass("pulse", 420);
  }, n * 300));
  run(); pulse = setInterval(run, stops.length * 300 + 1200);
}
