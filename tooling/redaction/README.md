# Redaction scope

Wire-level redaction of enumerated internal identifiers (company, project,
internal hosts, private ranges) before a request reaches the provider. The
matcher lives in `tooling/extensions/redact-scope.ts`; this directory holds the
tracked example config and the gates that prove the control works.

Nothing here replaces an egress allowlist: redaction shrinks *what* the provider
learns, it does not stop a steered agent from posting a secret somewhere else.

## Coverage

| Path | Reaches the provider through | Covered by |
|---|---|---|
| Agent loop | `runtime.streamSimple` with `options.onPayload` | `before_provider_request` hook |
| Cache warmer (replays the last request with `maxTokens: 1`) | `runtime.streamSimple`, options carry `onPayload` | `before_provider_request` hook |
| codemode `models.classify()` / `models.generateImages()` | `ctx.modelRegistry.classify` / `.generateImages` → runtime | runtime wrap (Phase 1.75) |
| Other extensions calling `ctx.modelRegistry.*` | facade → runtime | runtime wrap (Phase 1.75) |
| `/bug` transcript summary | `runtime.streamSimple` via `agent.streamFunction`, **no** `onPayload` | runtime wrap (Phase 1.75) |
| `/share`, `/export` | separate HTTP paths, no extension API reaches them | **out of scope** — do not run these with real identifiers in a live session |
| Images, screenshots, non-text content | request bodies | **out of scope** — only text is rewritten |
| Provider training without a breach | provider policy | **out of scope** — contractual (ToS/DPA), not technical |

The wrap intercepts four terminal runtime methods (`stream`, `streamSimple`,
`classify`, `generateImages`). `complete` is not wrapped: it delegates to
`this.stream`, so wrapping it too would redact twice. Agent-loop calls are
passed through untouched when `onPayload` is present, which keeps the hook the
single redaction point for them and preserves the synchronous lazy stream the
cache warmer needs.

Fail-closed: if the runtime surface does not match (`_ModelRuntime`, four
methods on the prototype, none renamed), the extension loads inert, logs
`GUARD_UNAVAILABLE: <reason>`, and does not register the provider hook either. A
half-active extension that redacts the agent loop but not `/bug` would be worse
than one that redacts nothing and says so.

Upstream note: `/bug` should pass `onPayload` through its summarization
`requestOptions`; until it does, this wrap is the only thing covering it.

## Modes

`PI_REDACT_MODE=off|log|on` (default `log`).

| Mode | Agent loop | Hookless calls | Why |
|---|---|---|---|
| `off` | untouched | untouched | emergency switch |
| `log` | logged, forwarded unredacted | logged, forwarded unredacted | **dry run** — review before trusting it |
| `on` | redacted | redacted | production |

Log-mode warnings are printed to stderr so a dry run cannot be mistaken for
protection. `log` is the default on purpose.

## Scope file

Runtime file: `/project/.pi/redaction/scope.txt` (gitignored, real values).
Tracked example: `scope.example.txt` (placeholders only — never commit real
terms).

```
# category | pattern | flags
org  | Acme Test Corp | case_sensitive
proj | test-project
proj | /test-project-[a-z0-9-]+/
host | /[a-z0-9][a-z0-9-]*\.(internal|corp|lan|local)(?![a-z0-9-])/
net  | 10.99.99.0/24
```

- `/pattern/flags` is a regex; anything else is a literal. For a regex the body
  runs to the **last** slash on the line, so alternation (`(a|b)`) is legal. A
  literal cannot contain `|`.
- Literals: `case_sensitive` only. Regexes: `i m s u`, plus `case_sensitive` to
  opt out of the default case-insensitivity.
- Regex rails: 200 characters max, no nested quantifiers (`(\w+)+`), no bare
  `\w+` / `.*`, 50 ms per request, matches shorter than four characters ignored.
  More than 50 regexes logs a warning rather than blocking.
- Private IPv4 (10/8, 172.16/12, 192.168/16, 100.64/10) is redacted
  arithmetically whether or not it is listed, so `net` entries are advisory.

`allow.txt` (same syntax, seeded on first boot, never overwritten) holds
patterns that must never be redacted — currently `host.docker.internal` and
`host.containers.internal`. An allow match protects any candidate inside it.

## Surrogates

Literals hash `category + term`; regex matches hash the **matched substring**, so
`playground-prod` and `playground-dev` differ but stay stable. Eight hex chars,
category prefix, per-category collision widening. Literal mappings are
recomputable from the scope file; regex mappings are persisted to
`matches.jsonl` (0600, append-only) because their reverse map is unbounded.

Losing `matches.jsonl` (or the key) makes historical regex surrogates
unmappable — the same consequence as losing the key. Mount the key read-only
from the host so a container recreate does not orphan them.

## Gates

```bash
node tooling/redaction/test.ts                 # 71 unit checks
node tooling/redaction/replay.ts <fixtures…>   # leak + idempotency gate
node tooling/redaction/replay.ts <fixture> --require <term>   # caller-side assertion
```

`--require` matters: the leak check can only look for terms the scope lists, so
without it, deleting a term would silently weaken the gate instead of failing
it. Fixtures may be provider payloads, `Context` objects, or the JSONL
`{source:"hookless"}` dumps the wrap writes to `PI_REDACT_DUMP`.

Known false-negative in the gate: a narrow regex removed from the scope can be
masked by a broader literal that still redacts part of the same string. Require
a string that only the regex under test catches.

## Debugging

- `PI_REDACT_DUMP=<path>` — append the exact payload the hook hands to the
  provider (agent loop) and one `{source:"hookless", method, mode, payload}`
  record per wrapped runtime call.
- `PI_REDACT_LOG=<path>` — review log for log mode (default
  `.pi/redaction/log.jsonl`).
- `PI_REDACT_SCOPE`, `PI_REDACT_ALLOW`, `PI_REDACT_MATCHES`, `PI_REDACT_KEYFILE`
  — path overrides.

## Restore

`restoreText(text, map)` returns `{ restored, derived }`. It is an in-process
TypeScript port of anonproxy's tolerant restorer, **not** a dependency and not a
helper process.

Why a port rather than reuse or a sidecar:

- Anonproxy's restorer is Python; the hook is TypeScript. A persistent Python
  helper would put a second process on the `message_end` / `tool_call` hot path,
  where a crash or a slow start degrades silently.
- The surrogate vocabulary is bounded — `{org|proj|host|net}-<8+ hex>`, all
  present in `matches.jsonl` or recomputable from the literal scope. Tolerant
  matching is therefore normalize-then-lookup, not fuzzy matching, and ~120
  lines reproduce it.
- Anonproxy is not added as a dependency; the behaviour was reimplemented
  against a parity corpus built from real surrogates.

What tolerance means here: case folding (a capitalized surrogate carries its
capitalization onto the real value), markdown noise folded *inside* the token
(`` proj-`2a39a57f ``), typographic hyphens as the separator or inside it, and
trailing punctuation. Matching is still boundary-anchored, so `xproj-2a39a57f`
is not a token.

Restoration never guesses. A span shaped like a surrogate but absent from the
map — truncated (`proj-2a39`), prefix-only (`proj-`), or hex from a lost key —
comes back in `derived` for the caller to warn about. Substituting a guess is
how a file gets silently corrupted.

Known noise: a bare prefix followed by whitespace or punctuation (`proj-`,
`net-`) is reported as derived. Only a warning; it cannot corrupt anything, and
the alternative — not detecting prefix-only spans — would miss a real truncation
class.

Two limits worth stating plainly:

- **Key rotation invalidates historical surrogates in the transcript.** Anything
  minted under an old key no longer maps, so the restorer reports those spans as
  derived and never guesses a replacement.
- **A surrogate split across a line break will not restore.** The scanner does
  not reassemble whitespace inside tokens, because doing so would let it swallow
  neighbouring words.

### Wiring

Restore runs only in `on` mode. In `log` the provider saw real values (the
payload went out unredacted) and in `off` nothing was redacted, so there is
nothing to put back.

| Hook | What it touches | Returns |
|---|---|---|
| `message_end` | assistant `text` blocks only — `thinking` is left alone because the provider replays it with a signature over its bytes | a replacement `message` (this is what the transcript persists) |
| `tool_call` | every string value in `event.input`, recursively, keys untouched | nothing; the input is mutated in place before the tool runs |

Derived spans are logged, never rewritten: `message_end` records
`{context, derived, position}`, `tool_call` records
`{context, tool, path, derived}`. A tool still executes when its arguments
contain a derived span — the safety belt that catches the written file is a
separate step (M4).

## Known gaps

- Streaming restore: the TUI briefly shows surrogates for a message that
  contains one, because in-hook streaming restore is not possible (pi's
  `message_update` is notification-only). Accepted for v1.
- Restore is not wired into `message_end` / `tool_call` yet: the extension
  redacts outbound text only. Phase 2b.
