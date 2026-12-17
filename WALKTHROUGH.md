# Walkthrough: building the universe one node at a time

This is the path we took to arrive at the model, replayed from an empty database.
Use it to explain the idea to someone new. Each step adds a few nodes, says why,
and shows the same fact in the spec language.

You need Neo4j running and its browser open (see "View it in Neo4j" in `README.md`).
Paste each block marked **Add** into the browser, then the block marked **Look**.
Nothing here needs the Python tool.

The whole graph at any point:

```cypher
MATCH (n) OPTIONAL MATCH (n)-[r]->(m) RETURN n, r, m
```

## Step 0. Start empty

This deletes everything in the database.

```cypher
MATCH (n) DETACH DELETE n
```

## Step 1. An execution unit

Everything starts from one idea: something that runs. An API call, a function. We
call it a unit. It knows nothing yet.

**Add**

```cypher
// build
CREATE (:Unit {name: 'authorize'})
```

In the language: `unit authorize`

## Step 2. The state it starts from

A unit cannot run at any time. Authorize can only run on a payment that has been
initiated. So a state is a node, and it points into the unit.

**Add**

```cypher
// build
MATCH (u:Unit {name: 'authorize'})
CREATE (s:State {name: 'initiated'})
CREATE (s)-[:SOURCE]->(u)
```

In the language: `from initiated`

**The rule that came out of this:** everything a unit requires before it can run
points into it. Everything it produces points out of it.

## Step 3. What it needs

A unit needs arguments. They are requirements, so they point in too. Several arrows
of this kind into one unit mean all of them are needed. That is the AND.

There is no "request" node wrapping them. The set of arrows is the request. A node
has to earn its place.

**Add**

```cypher
// build
MATCH (u:Unit {name: 'authorize'})
CREATE (a1:Arg {name: 'amount'})
CREATE (a2:Arg {name: 'payment_method_details'})
CREATE (a1)-[:ALL_OF]->(u)
CREATE (a2)-[:ALL_OF]->(u)
```

In the language: `needs amount, payment_method_details`

**Look:** everything authorize requires is everything pointing into it.

```cypher
MATCH (x)-[r]->(u:Unit {name: 'authorize'}) RETURN x, r, u
```

## Step 4. Choices

Some arguments are a choice. The capture method is automatic, manual or manual
multiple, and exactly one is picked. That is the OR. Each option points into its
argument.

**Add**

```cypher
// build
MATCH (u:Unit {name: 'authorize'})
CREATE (cm:Arg {name: 'capture_method'})
CREATE (at:Arg {name: 'authentication_type'})
CREATE (cm)-[:ALL_OF]->(u)
CREATE (at)-[:ALL_OF]->(u)
CREATE (o1:Option {name: 'automatic'})
CREATE (o2:Option {name: 'manual'})
CREATE (o3:Option {name: 'manual_multiple'})
CREATE (o4:Option {name: 'three_ds'})
CREATE (o5:Option {name: 'no_three_ds'})
CREATE (o1)-[:ONE_OF]->(cm)
CREATE (o2)-[:ONE_OF]->(cm)
CREATE (o3)-[:ONE_OF]->(cm)
CREATE (o4)-[:ONE_OF]->(at)
CREATE (o5)-[:ONE_OF]->(at)
```

In the language:

```text
arg capture_method: automatic | manual | manual_multiple
arg authentication_type: three_ds | no_three_ds
```

Three options times two options is six ways to run authorize. Nobody lists them;
they follow from the graph.

**Look**

```cypher
MATCH (c:Option)-[:ONE_OF]->(:Arg {name: 'capture_method'})
MATCH (a:Option)-[:ONE_OF]->(:Arg {name: 'authentication_type'})
RETURN c.name AS capture, a.name AS authentication
```

## Step 5. Where it lands depends on the choice

Authorize does not always end in the same state. With automatic capture the money
is taken and the payment is charged. With manual capture it is only authorized.
With 3DS it waits for the customer.

One arrow cannot say "this unit, with these options, lands there": that fact joins
three things. So here a new node earns its place. A transition is one way a unit
can end. Options select it, and it points to the state.

**Add**

```cypher
// build
MATCH (u:Unit {name: 'authorize'})
MATCH (auto:Option {name: 'automatic'}), (man:Option {name: 'manual'}), (multi:Option {name: 'manual_multiple'})
MATCH (tds:Option {name: 'three_ds'}), (no:Option {name: 'no_three_ds'})
CREATE (charged:State {name: 'charged'})
CREATE (authorized:State {name: 'authorized'})
CREATE (ap:State {name: 'authentication_pending'})
CREATE (t1:Transition {name: 'authorize.1'})
CREATE (t2:Transition {name: 'authorize.2'})
CREATE (t3:Transition {name: 'authorize.3'})
CREATE (u)-[:VIA]->(t1)
CREATE (u)-[:VIA]->(t2)
CREATE (u)-[:VIA]->(t3)
CREATE (t1)-[:TARGET]->(charged)
CREATE (t2)-[:TARGET]->(authorized)
CREATE (t3)-[:TARGET]->(ap)
CREATE (auto)-[:SELECTS]->(t1)
CREATE (no)-[:SELECTS]->(t1)
CREATE (man)-[:SELECTS]->(t2)
CREATE (multi)-[:SELECTS]->(t2)
CREATE (no)-[:SELECTS]->(t2)
CREATE (tds)-[:SELECTS]->(t3)
```

In the language:

```text
when capture_method is automatic
 and authentication_type is no_three_ds
then charged

when capture_method is manual | manual_multiple
 and authentication_type is no_three_ds
then authorized

when authentication_type is three_ds
then authentication_pending
```

**The rule for reading the selecting arrows:** options of the same argument mean
either; options of different arguments mean both. So authorize.2 is selected by
(manual or manual multiple) and no 3DS.

**Look:** where authorize lands for each of the six combinations.

```cypher
MATCH (c:Option)-[:ONE_OF]->(:Arg {name: 'capture_method'})
MATCH (a:Option)-[:ONE_OF]->(:Arg {name: 'authentication_type'})
MATCH (:Unit {name: 'authorize'})-[:VIA]->(t:Transition)-[:TARGET]->(s:State)
WHERE all(arg IN [(o)-[:SELECTS]->(t) | [(o)-[:ONE_OF]->(x) | x.name][0]]
          WHERE any(o IN [c, a] WHERE (o)-[:SELECTS]->(t) AND (o)-[:ONE_OF]->(:Arg {name: arg})))
RETURN c.name AS capture, a.name AS authentication, t.name AS transition, s.name AS lands_in
ORDER BY authentication, capture
```

## Step 6. What it gives, and the next unit

A unit produces values. The transaction id comes back from authorize, and capture
cannot run without it. So the value hangs on the transition that produces it, and
the same node is required by the next unit. That one node is what joins two units.

The authorized amount is also a value authorize gives, when it lands in authorized.

**Add**

```cypher
// build
MATCH (t1:Transition {name: 'authorize.1'}), (t2:Transition {name: 'authorize.2'}), (t3:Transition {name: 'authorize.3'})
MATCH (authorized:State {name: 'authorized'}), (charged:State {name: 'charged'})
CREATE (ref:Arg {name: 'connector_transaction_id'})
CREATE (aamt:Arg {name: 'authorized_amount'})
CREATE (t1)-[:PRODUCES]->(ref)
CREATE (t2)-[:PRODUCES]->(ref)
CREATE (t3)-[:PRODUCES]->(ref)
CREATE (t2)-[:PRODUCES]->(aamt)
CREATE (cap:Unit {name: 'capture'})
CREATE (camt:Arg {name: 'capture_amount'})
CREATE (net:Arg {name: 'net_charged_amount'})
CREATE (authorized)-[:SOURCE]->(cap)
CREATE (ref)-[:ALL_OF]->(cap)
CREATE (camt)-[:ALL_OF]->(cap)
```

In the language:

```text
unit authorize
  gives connector_transaction_id

unit capture
  from authorized
  needs connector_transaction_id, capture_amount
```

Capture has no transitions yet. Step 9 adds them.

## Step 7. What the caller cannot choose

Sometimes the processor has not decided yet, and authorize lands in pending. Or it
fails. No option selects these: the caller sent everything correctly and it can
still happen. A transition with no selecting arrow means exactly that.

From pending, a status call moves the payment on. Where it lands is decided by the
capture method picked earlier at authorize: the same option node selects a
transition of the later unit. A choice reaches forward.

If the status call runs and the payment is still pending, nothing changed, so there
is no transition back to pending. The unit is simply still enabled. The graph has
no loop.

**Add**

```cypher
// build
MATCH (u:Unit {name: 'authorize'}), (ref:Arg {name: 'connector_transaction_id'}), (aamt:Arg {name: 'authorized_amount'})
MATCH (authorized:State {name: 'authorized'}), (charged:State {name: 'charged'})
MATCH (auto:Option {name: 'automatic'}), (man:Option {name: 'manual'}), (multi:Option {name: 'manual_multiple'})
CREATE (pending:State {name: 'pending'})
CREATE (failed:State {name: 'failed'})
CREATE (t4:Transition {name: 'authorize.4'})
CREATE (t5:Transition {name: 'authorize.5'})
CREATE (u)-[:VIA]->(t4)
CREATE (u)-[:VIA]->(t5)
CREATE (t4)-[:TARGET]->(pending)
CREATE (t5)-[:TARGET]->(failed)
CREATE (t4)-[:PRODUCES]->(ref)
CREATE (t5)-[:PRODUCES]->(ref)
CREATE (gs:Unit {name: 'get_status'})
CREATE (pending)-[:SOURCE]->(gs)
CREATE (ref)-[:ALL_OF]->(gs)
CREATE (g1:Transition {name: 'get_status.1'})
CREATE (g2:Transition {name: 'get_status.2'})
CREATE (g3:Transition {name: 'get_status.3'})
CREATE (gs)-[:VIA]->(g1)
CREATE (gs)-[:VIA]->(g2)
CREATE (gs)-[:VIA]->(g3)
CREATE (g1)-[:TARGET]->(charged)
CREATE (g2)-[:TARGET]->(authorized)
CREATE (g3)-[:TARGET]->(failed)
CREATE (auto)-[:SELECTS]->(g1)
CREATE (man)-[:SELECTS]->(g2)
CREATE (multi)-[:SELECTS]->(g2)
CREATE (g2)-[:PRODUCES]->(aamt)
```

In the language:

```text
unit authorize
  maybe pending
  maybe failed

unit get_status
  from pending
  needs connector_transaction_id
  when capture_method is automatic
  then charged
  when capture_method is manual | manual_multiple
  then authorized
  gives authorized_amount
  maybe failed
```

## Step 8. An option that needs something, and a unit that changes no state

Some processors want an order created before the payment. Others do not. If the
universe said "authorize needs an order id", that would be false for the second
kind. So it is a choice: with order, or without order. Only the "with order" option
needs the order id, so the value points into the option.

The order id is given by a create-order unit. That unit changes no state. It only
gives a value, so its transition has no target.

Whether the caller already holds the order id or has to run create order first is
not written anywhere. Walking back from the value finds the unit that gives it.

**Add**

```cypher
// build
MATCH (u:Unit {name: 'authorize'}), (init:State {name: 'initiated'}), (amt:Arg {name: 'amount'})
CREATE (ord:Arg {name: 'order'})
CREATE (w:Option {name: 'with_order'})
CREATE (wo:Option {name: 'without_order'})
CREATE (oid:Arg {name: 'order_id'})
CREATE (ord)-[:ALL_OF]->(u)
CREATE (w)-[:ONE_OF]->(ord)
CREATE (wo)-[:ONE_OF]->(ord)
CREATE (oid)-[:ALL_OF]->(w)
CREATE (co:Unit {name: 'create_order'})
CREATE (c1:Transition {name: 'create_order.1'})
CREATE (init)-[:SOURCE]->(co)
CREATE (amt)-[:ALL_OF]->(co)
CREATE (co)-[:VIA]->(c1)
CREATE (c1)-[:PRODUCES]->(oid)
```

In the language:

```text
arg order: with_order | without_order
  with_order needs order_id

unit create_order
  from initiated
  needs amount
  gives order_id
```

**Look:** what "with order" needs, and who can give it.

```cypher
MATCH (o:Option {name: 'with_order'})<-[:ALL_OF]-(v:Arg)
OPTIONAL MATCH (v)<-[:PRODUCES]-(:Transition)<-[:VIA]-(u:Unit)
RETURN o.name AS option, v.name AS needs, collect(u.name) AS can_be_given_by
```

## Step 9. A condition on a value

Capture lands in charged when the full amount is captured, and in partially
captured when less is. That does not depend on an option the caller names. It
depends on the value they send.

A condition behaves exactly like an option: exactly one holds, and it selects a
transition. So it is an option of the capture amount, with a second label saying it
is a condition. It reads the authorized amount, so that value points into it.

**Add**

```cypher
// build
MATCH (cap:Unit {name: 'capture'}), (camt:Arg {name: 'capture_amount'}), (aamt:Arg {name: 'authorized_amount'})
MATCH (charged:State {name: 'charged'}), (net:Arg {name: 'net_charged_amount'})
CREATE (pc:State {name: 'partially_captured'})
CREATE (full:Option:Condition {name: 'capture_amount = authorized_amount'})
CREATE (part:Option:Condition {name: 'capture_amount < authorized_amount'})
CREATE (full)-[:ONE_OF]->(camt)
CREATE (part)-[:ONE_OF]->(camt)
CREATE (aamt)-[:ALL_OF]->(full)
CREATE (aamt)-[:ALL_OF]->(part)
CREATE (k1:Transition {name: 'capture.1'})
CREATE (k2:Transition {name: 'capture.2'})
CREATE (cap)-[:VIA]->(k1)
CREATE (cap)-[:VIA]->(k2)
CREATE (k1)-[:TARGET]->(charged)
CREATE (k2)-[:TARGET]->(pc)
CREATE (full)-[:SELECTS]->(k1)
CREATE (part)-[:SELECTS]->(k2)
CREATE (k1)-[:PRODUCES]->(net)
CREATE (k2)-[:PRODUCES]->(net)
```

In the language:

```text
unit capture
  gives net_charged_amount

  when capture_amount = authorized_amount
  then charged

  when capture_amount < authorized_amount
  then partially_captured
```

## Step 10. A feature

A feature is an add-on. A network feature works only when authorize returns a
network code. The caller does not supply the code, so it is not an input. The
transition gives it, and it points into a feature node.

Nothing on the route from initiated to charged needs the network code. So
"optional" needs no marker: required means a node sits on the walk back from your
goal. The feature is a second goal with its own answer.

**Add**

```cypher
// build
MATCH (t1:Transition {name: 'authorize.1'}), (t2:Transition {name: 'authorize.2'})
CREATE (nc:Arg {name: 'network_code'})
CREATE (f:Feature {name: 'network_feature'})
CREATE (nc)-[:ALL_OF]->(f)
CREATE (t1)-[:PRODUCES]->(nc)
CREATE (t2)-[:PRODUCES]->(nc)
```

In the language: `feature network_feature needs network_code`

**Look:** what a response must carry for the feature.

```cypher
MATCH (f:Feature)<-[:ALL_OF]-(v:Arg)<-[:PRODUCES]-(t:Transition)<-[:VIA]-(u:Unit)
RETURN f.name AS feature, v.name AS response_must_have, u.name AS unit, collect(t.name) AS transitions
```

## Step 11. Reading it

The graph now has 43 nodes: 4 units, 7 states, 11 arguments, 9 options,
11 transitions and 1 feature. Seven kinds of arrow connect them.

One route, manual capture with no 3DS, from initiated to charged, with what each
step requires and what selects it:

```cypher
MATCH p = (:State {name: 'initiated'})-[:SOURCE]->(:Unit {name: 'authorize'})
  -[:VIA]->(:Transition {name: 'authorize.2'})-[:TARGET]->(:State {name: 'authorized'})
  -[:SOURCE]->(:Unit {name: 'capture'})-[:VIA]->(:Transition {name: 'capture.1'})
  -[:TARGET]->(:State {name: 'charged'})
UNWIND nodes(p) AS n
OPTIONAL MATCH q = (x)-[:ALL_OF|SELECTS]->(n)
RETURN p, q
```

People who do not know about transitions can still read the state machine. Collapse
the transition out:

```cypher
MATCH (s1:State)-[:SOURCE]->(u:Unit)-[:VIA]->(:Transition)-[:TARGET]->(s2:State)
RETURN DISTINCT s1.name AS from_state, u.name AS unit, s2.name AS to_state
```

## Step 12. The same thing as a file

Everything built above is `universe/payments.spec`, about seventy lines of text. The
file is the source of truth; Neo4j is a view rebuilt from it. From here on, see
`README.md`: the tool reads the file, answers the same questions without Cypher, and
judges each route for a processor such as Airwallex.

## What we decided along the way, in one place

| Decision | Why |
| --- | --- |
| Start from the unit, not from "payment" | The idea is generic: anything that runs, from a state, with arguments |
| What a unit requires points in; what it gives points out | One look at a unit shows its preconditions and its results |
| No request node | The arrows are the request. A node must earn its place |
| A transition is a node | "This unit, with these options, lands there" joins three things |
| Same argument means either, different arguments mean both | One arrow type can then express every selection |
| No selecting arrow means the caller cannot choose | Pending and failed can happen under any choice |
| No transition back to the same state | A step that changes nothing is not a step. The graph stays free of loops |
| A requirement only some processors have is an option | The universe must be true for every processor |
| A condition is an option picked by value | It behaves the same, so it needs no new kind of node |
| A feature hangs off the side | It never blocks the basic flow, and gets its own answer |
| A processor only gives verdicts | The universe is never changed by a connector |
