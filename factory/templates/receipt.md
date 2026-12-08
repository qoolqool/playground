# Receipt skeleton

Mechanical stages do work that leaves no markdown behind: a vector index, a
server submission. The receipt is the plain-text proof that the work happened,
and it is what the stage gate reads. Never let a binary artefact be the only
evidence of a stage.

Format: `- key: value` lines, one per fact. A repeated key is a list.

```markdown
# Index receipt

- stage: 30_index
- at: <YYYY-MM-DDTHH:MM:SSZ>
- context: <project|baseline>
- entries_in_bundle: <count>
- entries_in_index: <count>
- embedding_model: <model name>
- dims: <dimension>
- source: <command that produced this>
```

Required keys per stage:

| Stage | Required keys |
|-------|---------------|
| `30_index` | `context`, `entries_in_bundle`, `entries_in_index`, `embedding_model` |
| `40_submit` | `context`, `accepted`, `duplicate`, `errors`, `server_health` |

`context` is `project` or `baseline`. The gate refuses a receipt that does not
say which bundle it processed, because a project receipt and a baseline receipt
are not interchangeable.

`40_submit` sets `server_health: ok` only after `kb health` returned success in
the same run. Copying the value forward from an earlier receipt is a lie the gate
cannot catch, so do not do it.
