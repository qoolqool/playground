# Redaction scope — operator docs

Enumerated internal identifiers (company, project, internal hosts, private ranges)
are rewritten on the way to the provider and restored on the way back. Only text
leaves the machine; the local transcript keeps real values and the agent works
normally.

**Threat model:** a compromised, curious, or breaching provider reading a request
body. Not a hostile local process, not a manipulated model. This is a
risk-reduction layer, not a privacy guarantee.

Nothing here replaces an egress allowlist: redaction shrinks *what* the provider
learns, it does not stop a steered agent from posting a secret somewhere else.

## Coverage

| Path | Covered by |
|---|---|
| Agent loop | `before_provider_request` hook |
| Cache warmer (replays the last request with `maxTokens: 1`) | `before_provider_request` hook |
| codemode `models.classify()` / `models.generateImages()` | runtime wrap |
| Other extensions' `ctx.modelRegistry.*` calls | runtime wrap |
| `/bug` transcript summary | runtime wrap (`runtime.streamSimple`) |
| `/share`, `/export` | **out of scope** — separate HTTP paths, no extension API reaches them |
| Non-text content (images, screenshots) | **out of scope** — only text is rewritten |
| Provider training without a breach | **out of scope** — contractual (ToS/DPA), not technical |

The wrap intercepts four terminal runtime methods (`stream`, `streamSimple`,
`classify`, `generateImages`). `complete` is not wrapped: it delegates to
`this.stream`, so wrapping it too would redact twice. Agent-loop calls carry
`onPayload` and are passed through untouched, which keeps the hook the single
redaction point for them and preserves the synchronous lazy stream the cache warmer
needs.

## Non-goals

Prompt injection · exfiltration by a steered agent · egress control · non-text
content · unlisted identifiers · provider-side correlation across turns · provider
training without a breach · `/share` · `/export`.

## Modes

`PI_REDACT_MODE=off|log|on` (default `log`).

| Mode | Agent loop | Hookless calls | Restore | Safety belt |
|---|---|---|---|---|
| `off` | untouched | untouched | no-op | no-op |
| `log` | logged, forwarded unredacted | logged, forwarded unredacted | no-op | no-op |
| `on` | redacted | redacted | active | active |

`log` is a **dry run**: it never changes what leaves the machine. Warnings go to
stderr so a dry run cannot be mistaken for protection. Restore and the belt only run
in `on` — in `log` the provider saw real values, so there is nothing to put back.

## Scope file

Runtime file `/project/.pi/redaction/scope.txt` (gitignored, real values). Tracked
example `scope.example.txt` — placeholders only, never commit real terms.

```
# category | pattern | flags
org  | Acme Test Corp | case_sensitive
proj | test-project
proj | /test-project-[a-z0-9-]+/
host | /[a-z0-9][a-z0-9-]*\.(internal|corp|lan|local)(?![a-z0-9-])/
net  | 10.99.99.0/24
```

- `/pattern/flags` is a regex; anything else is a literal. For a regex the body runs
  to the **last** slash on the line, so alternation (`(a|b)`) is legal. A literal
  cannot contain `|`.
- Literals accept `case_sensitive` only. Regexes accept `i m s u`, plus
  `case_sensitive` to opt out of the default case-insensitivity.
- Rails: 200 characters max, nested quantifiers (`(\w+)+`) rejected, bare `\w+` / `.*`
  rejected, matches shorter than four characters ignored, 50 ms budget per request
  (regexes are skipped for that request when it trips, literals still run), more than
  50 regexes logs a warning rather than blocking.
- Private IPv4 (`10/8`, `172.16/12`, `192.168/16`, `100.64/10`) is redacted
  arithmetically whether or not it is listed, so `net` entries are advisory.
- A broken entry aborts the load rather than degrading silently.

## Allowlist

`.pi/redaction/allow.txt`, same syntax, seeded on first boot, never overwritten.
Currently holds `host.docker.internal` and `host.containers.internal` — generic
container plumbing the model needs.

Use it when you need the literal text of something the matcher would otherwise catch.
In particular: **in `on` mode you cannot write the literal text of a known
surrogate.** If you need `proj-4f2c91a0` verbatim (for example, to document the
redaction system), add it to `allow.txt` for the duration. The allowlist overrides
both `tool_call` restore and the safety belt.

## Restore

`restoreText(text, map)` returns `{ restored, derived }`. In-process TypeScript, no
dependency, no helper process: the surrogate vocabulary is bounded
(`{org|proj|host|net}-<8+ hex>`), so tolerant matching is normalize-then-lookup, not
fuzzy matching. A helper on the `message_end` / `tool_call` hot path would add a
silent degradation mode for no benefit.

Tolerance: case folding (a capitalized surrogate carries its capitalization onto the
real value), markup folded *inside* the token (`` proj-`2a39a57f ``), typographic
hyphens, trailing punctuation. Matching stays boundary-anchored, so `xproj-4f2c91a0`
is not a token.

Restoration never guesses. A span shaped like a surrogate but absent from the map —
truncated (`proj-4f2c`), prefix-only (`proj-`), or hex from a lost key — comes back in
`derived` for the caller to warn about.

Wiring:

| Hook | What it touches | Mechanism |
|---|---|---|
| `message_end` | assistant `text` blocks only; `thinking` is left alone because the provider replays it with a signature over its bytes | returns a replacement `message`, which is what the transcript persists |
| `tool_call` | every string value in `event.input`, recursively, keys untouched | mutates the input in place before the tool runs |

## Reading the log — the coverage-gap signal

Log file: `.pi/redaction/log.jsonl` (override with `PI_REDACT_LOG`). One JSON object
per line: redaction entries (`where`, `kind`, `via`, `real`, `surrogate`), restore
warnings (`context: message_end | tool_call`, `derived`, plus `position` or
`tool`/`path`), and safety-belt entries (`context: safety_belt`, `action`, plus a
per-file summary).

**A `safety_belt` `rewrote` entry is a coverage-gap signal, not a routine event.**
`tool_call` restores every string in `write`/`edit` input before the tool runs, so a
file written that way in `on` mode cannot contain an exact surrogate. When you see a
`rewrote` entry, read it as "`tool_call` missed this, investigate", not "the belt did
its job."

Log-mode workflow: run with `log` for the first week, read the log, then flip to
`on`. What over-redaction looks like: prose mangled around a common word that was
added as a term, technical terms caught by a broad regex, public infrastructure
swallowed by an over-wide pattern. Every redaction entry names the term and the
surrogate, so the fix is a scope-file edit, not a code change.

The trade of `on` mode is the belt: it can rewrite files, and by shape rather than by
provenance (see Known gaps).

## Key rotation

The HMAC key lives at `.pi/redaction/key` (or `PI_REDACT_KEYFILE`). If it is lost or
rotated, every historical surrogate in the transcript becomes unmappable: the restorer
reports those spans as `derived` and never guesses a replacement. Treat key loss as a
reset event and log it. Mount the key read-only from the host so a container recreate
cannot orphan past surrogates.

## redact-status

One-shot report, no daemon:

```
node tooling/redaction/status.ts        # or: tooling/redaction/redact-status
```

Shows mode, scope entry count, whether the key exists, the `matches.jsonl` count, the
log's time range, per-context counts (redacted, warned, derived, rewrote,
skipped_outside_scope, skipped_binary, skipped_non_utf8, skipped_write_failed,
skipped_chown), a highlighted list of coverage-gap signals, and the ten most frequent
surrogates.

## Known gaps

- **bash write targets are not scanned.** `echo >`, `tee`, `sed -i`, heredocs and
  `docker run -v` are not inferred, by design: a wrong guess would rewrite an
  unintended file. Exact surrogates in a `bash.command` string are restored before
  execution, so the common `echo` case is covered; a surrogate *constructed* across
  tokens (`printf 'proj-%s' 2a39a57f`) evades both `tool_call` restore and the belt.
- **The transcript is not fully surrogate-free.** `toolCall.arguments` in the session
  JSONL still hold surrogates by design — `message_end` restores text blocks only.
  Grepping the transcript for a real value finds text blocks and misses tool-call
  arguments.
- **`tool_result` content is emitted pre-rewrite.** If a belt rewrite ever fires, check
  the tool result content during the gap investigation (`write` does not echo content;
  `edit` may include a diff).
- **The belt fires in `on` mode only.**
- **A bare prefix before whitespace** (`proj-`, `net-`) is reported as derived. It is a
  warning only; the alternative — not detecting prefix-only spans — would miss a real
  truncation class.
- **A surrogate split across a line break will not restore.** The scanner does not
  reassemble whitespace inside tokens, because that would let it swallow neighbouring
  words.

## Gates

```bash
node tooling/redaction/test.ts                 # unit checks (parity corpus included)
node tooling/redaction/replay.ts <fixtures…>   # offline leak + idempotency gate
node tooling/redaction/replay.ts <fixture> --require <term>   # caller-side assertion
```

`--require` matters: the leak check can only look for terms the scope lists, so
without it, deleting a term would silently weaken the gate instead of failing it.
Fixtures may be provider payloads, `Context` objects, or the JSONL
`{source:"hookless"}` dumps the wrap writes to `PI_REDACT_DUMP`.

Known false-negative in the gate: a narrow regex removed from the scope can be masked
by a broader literal that still redacts part of the same string. Require a string that
only the regex under test catches.

## Debugging

- `PI_REDACT_DUMP=<path>` — append the exact payload the hook hands to the provider
  (agent loop), and one `{source:"hookless", method, mode, payload}` record per
  wrapped runtime call.
- `PI_REDACT_LOG=<path>` — review log (default `.pi/redaction/log.jsonl`).
- `PI_REDACT_SCOPE`, `PI_REDACT_ALLOW`, `PI_REDACT_MATCHES`,
  `PI_REDACT_KEYFILE` — path overrides.

## Upstream limitation

`/bug`'s summarization request is built without `onPayload`, which is why the runtime
wrap exists. The correct long-term fix is upstream; until then the wrap is the only
thing covering that path.
