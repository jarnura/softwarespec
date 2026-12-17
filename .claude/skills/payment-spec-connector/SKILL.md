---
name: payment-spec-connector
description: Turn a payment processor's documentation into a connector file for the payment spec graph, then report which payment flows are buildable, what is unknown, and what the processor has that the universe lacks. Use when given a link to a processor's API documentation and asked to add, fill, check or compare a connector, or to answer what a processor supports. Also use for "fix drift NAME": the universe has grown since a connector file was checked, and only its new lines need answering. Works by running the specc tool in this repository; never by reasoning over the graph from memory.
---

# Filling a connector file from documentation

The universe (`universe/payments.spec`) says what can exist in payments. A connector
file (`connectors/NAME.spec`) says what one processor does about each node of it.
Your job is to fill a connector file from the processor's documentation. The tool
does the reasoning; you read pages and record what they say.

Run every command from the top folder of this repository. Add `--format json` when you want to read
the output as data.

## The steps

1. **Get the empty form.**
   `python3 -m specc template NAME > connectors/NAME.spec`
   It lists every slot, each set to `unknown`: units, options, conditions, and the
   values the processor returns. Its `@universe N` line records the universe version
   the file is checked against; leave it as the tool wrote it. Read the comments beside the slots so you know what
   each one means. For more on a unit: `python3 -m specc table UNIT`.

2. **Find the page for each unit.** Start from the link you were given. Look for the
   API reference page of each unit (for example the page for creating a payment, for
   capturing, for reading its status). Fetch the pages; do not work from what you
   remember about the processor.

3. **Ask one closed question per slot.** For a unit: is there a call that does this,
   what is its method and path? For an option: is there a field or value that asks for
   this, what is it called? For a value: which response field carries it? A long page
   may come back in parts; read the rest before you conclude that something is missing.

4. **Write the verdict.**
   - `supported`: the page shows it. Add `@evidence PAGE :: exact name, exact name`
     with names copied from the page (a path, a field, a value), and `@their_name`
     with what the processor calls it.
   - `unsupported`: the page shows it cannot be done. Evidence is required here too.
     Not finding something is never evidence that it is unsupported.
   - `unknown`: the page does not say. Add `@note` saying what you read and what was
     missing. This is the right answer whenever you are not sure.

5. **Record what does not fit.** Anything the processor has that no slot covers goes
   under `outside short_name`, with a note and evidence. Do not force it into the
   nearest slot. Do not edit the universe file: these are proposals for a person to
   approve.

6. **Let the tool check it.**
   `python3 -m specc connector NAME` refuses lines the universe does not have and
   reports claims without evidence. Fix what it reports.

7. **Read the result.**
   `python3 -m specc coverage NAME` gives a verdict for every state and feature.
   `python3 -m specc questions NAME` turns every unknown on a route into a question.

## Fix drift

Asked to "fix drift NAME": the universe has grown since `connectors/NAME.spec` was
checked against it. Answer only what is new. Do not redo the file.

1. **Ask the tool what drifted.** `python3 -m specc drift NAME`
   It prints the version the file was checked against, the universe's version now, the
   new lines the file has no verdict on, grouped by the proposal that brought them in,
   and the routes that changed. If it says there is no drift, say so and stop.
   For why a group of lines exists, read `proposals/approved/PROPOSAL.proposal`.

2. **Answer each new line, and only those.** Work as in steps 2 to 4 above: fetch the
   page, ask one closed question per line, write `supported`, `unsupported` or
   `unknown` with evidence or a note. Add the lines to the file under a comment saying
   which universe version they answer. Leave every older verdict exactly as it is: it
   already has its evidence.

3. **Check, then stamp.** `python3 -m specc connector NAME`, and fix what it reports.
   Then `python3 -m specc stamp NAME`. The tool writes the new `@universe N` line itself,
   and refuses while any new line has no verdict. Never write that line by hand.

4. **Report** the verdicts you added, the routes that changed (run
   `python3 -m specc drift NAME` before and after), any new questions from
   `python3 -m specc questions NAME`, and the pages you read.

To see every connector at once: `python3 -m specc drift`.

## What to report

1. How many slots are supported, unsupported and unknown.
2. Which states are buildable, unknown or blocked, and the order of calls the tool
   derived.
3. The questions, as the tool printed them. Do not answer them yourself.
4. The `outside` list: what the processor has that the universe lacks.
5. Which pages you read, and anything you could not read.

## Rules

- A verdict rests only on text you fetched in this run.
- Evidence is exact names, not a quotation and not a summary.
- When the universe's own meaning is unclear (for example which code a value refers
  to), say so in the note and leave the verdict `unknown`.
- The universe is never changed by a connector. A connector only gives verdicts.

## Other things you can ask the tool

```bash
python3 -m specc paths charged           # every route to a state, and what each needs
python3 -m specc outcomes authorize      # where a unit lands for each combination
python3 -m specc features                # what each feature needs
python3 -m specc diff NAME OTHER         # where two connector files disagree
```
