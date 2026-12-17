# Prism's contract, as a source

A copy of Hyperswitch Prism's contract (its proto services, messages and enums), taken from
`juspay/hyperswitch-prism` at commit `e95bc1a`. `connectors/prism.spec` points at these files
as its evidence, and the tool opens them to confirm every name it quotes.

| File | What it holds |
|---|---|
| `operations.yaml` | One entry per call: its request, its response, the fields that are always required |
| `records.yaml` | Every message with its fields |
| `choices.yaml` | Every enum and oneof with its alternatives |
| `meta.yaml` | Where the copy came from, and counts |

These files were generated, so do not edit them by hand. The script that generated them
belonged to the first proof of concept and is no longer in this folder; it is in git under
the tag `before-cleanup`, as `gen/gen_skeleton.py`. Refreshing this copy from a newer Prism
needs that script brought back or rewritten.
