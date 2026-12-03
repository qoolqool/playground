# Redaction scope — design

> **Implementation status (2026-12-03):** implemented through M4. Where this document
> conflicts with the implementation, the implementation is authoritative. Key deltas:
> surrogates are 8 hex (not 6); scope file has a category column; regex patterns
> supported; runtime wrap covers hookless paths (D3 alone was insufficient — see
> Phase 0 findings); restorer ported to TypeScript (no anonproxy dependency); M4 fires
> in tool_result for write/edit only. See tooling/redaction/README.md for
> operator-facing docs.

This document is the decision record, not the current state. Operator docs live in
`tooling/redaction/README.md`; the code lives in `tooling/extensions/redact-scope.ts`.

## 1. Goal and non-goals

**Goal.** No outbound provider payload contains an enumerated internal identifier:
company name, internal IP ranges, internal hostnames/domains, project names and
keywords. The local transcript keeps real values. The agent works normally.

**Non-goals.** Prompt injection; exfiltration by a steered agent; egress control;
non-text content (images); unlisted identifiers (regex cannot infer that a name is
sensitive — the term list is the control); provider-side correlation across turns;
provider training without a breach (contractual); `/share` and `/export` (separate
HTTP paths no extension can reach).

## 2. Threat model in one line

A compromised, curious, or breaching provider reading a request body. Not a hostile
local process, and not a manipulated model.

## 3. Decisions

| # | Decision | Alternatives rejected |
|---|---|---|
| D1 | Redact at the **wire** (`before_provider_request`), not in the conversation | The `context` hook would corrupt the local session and the on-disk transcript |
| D2 | Surrogate = **deterministic, derived** from the term | A persisted `real↔fake` vault is a new sensitive artifact; Anonproxy needs one because it invents surrogates |
| D3 | Restore at **`message_end`** and **`tool_call`** | Restoring only in `message_end` lets surrogates reach `edit`/`write` |
| D4 | Restore is exact + tolerant for case and markup; truncations and derived values are *detected*, not guessed | Guessing is how a file is silently corrupted |
| D5 | Scope file is gitignored runtime state, with a tracked example | Committing real company names defeats the purpose |
| D6 | Missing scope file ⇒ no-op + loud warning | Fail-closed makes the agent unusable if the mount is missing |
| D7 | No local model, no proxy process | Anonproxy's regex floor cannot be narrowed and over-redacts public infrastructure |

D3 proved insufficient on its own: three documented paths reach the provider without
firing `before_provider_request` (`/bug` summary, codemode, other extensions' direct
registry calls). A runtime wrap was added in Phase 1.75 — see the README coverage
table.

## 4. Surrogate scheme

`prefix = org | proj | host | net`, then `HMAC-SHA256(key, …)` truncated to **8 hex**
(collisions widen per category). Literals hash `category ␀ term`; regex matches hash
the matched substring, so `playground-prod` and `playground-dev` differ but stay
stable. Deterministic output keeps the prompt prefix byte-stable, so provider prompt
caching still works, and makes redaction idempotent.

Private IPv4 is rewritten arithmetically: octets 3 and 4 preserved, octets 1–2
replaced by a range marker plus the original second octet, covering `10/8`,
`172.16/12`, `192.168/16`, `100.64/10`. Restores without any stored mapping.

## 5. What is scanned

| Field | Redact | Why |
|---|---|---|
| `messages[].content` (string) | yes | user turns, tool results |
| `messages[].content[]` text blocks | yes | assistant text, tool results |
| `messages[].tool_calls[].function.arguments` | yes | a path or CIDR in an argument leaks |
| `tool_call_id`, `name` | no | identifiers, no content |
| `tools[].function.description` | validate only | redacting schemas breaks tool use |
| system message | yes | AGENTS.md, skills and paths carry project names |

Matching: longest term first, word and path-segment boundaries, case-insensitive by
default with a per-term opt-out, CIDR before bare IP, idempotent.

## 6. Components

```
tooling/extensions/redact-scope.ts     matcher, hook, runtime wrap, restorer, M4 belt
tooling/redaction/README.md            operator docs
tooling/redaction/design.md            this record
tooling/redaction/scope.example.txt    tracked placeholder scope
tooling/redaction/test.ts              unit checks (parity corpus included)
tooling/redaction/replay.ts            offline leak gate over captured payloads
tooling/redaction/status.ts            one-shot log report
.pi/redaction/{scope,allow,matches}.txt/jsonl  runtime state (gitignored)
.pi/redaction/key                      HMAC key (host-mounted, gitignored)
```

## 7. Milestones

| M | Deliverable | State |
|---|---|---|
| M1 | Matcher, wire redaction, replay gate, negative gate | done |
| M1.5 | Regex scope entries, allowlist, bounded match budget | done |
| M1.75 | Runtime wrap for hookless provider calls, fail-closed guard | done |
| M2a | Tolerant restorer ported to TypeScript, parity corpus | done |
| M2b | Restore wired into `message_end` and `tool_call` | done |
| M4 | Post-write safety belt for exact surrogates that bypassed `tool_call` | done |
| M5 | Operator docs, status command, end-to-end verification | done |

## 8. Risks

| Risk | Mitigation |
|---|---|
| A term is missed because it was never listed | log mode first; replay gate asserts every line; review the scope file per engagement |
| Over-broad term mangles prose | whole-token matching, minimum length, per-term case flag, log-mode review |
| Surrogate reaches a file via a derived value | warn-only belt; read-only profile for untrusted content |
| Streaming shows surrogates briefly | accepted: `message_update` is notification-only, so in-hook streaming restore is impossible |
| Scope file or key missing after a host reset | startup warning; key reported missing at boot; status command shows both |
| Pi upgrade renames a runtime method | fail-closed guard refuses to load and logs `GUARD_UNAVAILABLE` |

## 9. Open questions (resolved)

- Term list: starts from linter output plus the company name.
- System prompt: redacted, tool schemas validated only.
- Case: insensitive by default, per-term `case_sensitive` opt-out.
- TUI flash of surrogates: accepted for v1.
- Scope ownership: the user, per engagement, with linter suggestions.
- Default mode: `log`, flipped to `on` only after the replay gate and a reviewed log.

## 10. Corrections applied during implementation

- C1 surrogate width 8 hex; C2 category column; C3 key host-mounted (documented, mount
  is an operator step); C4 belt rewrites exact matches instead of only warning;
  C5 linter moved to M5 backlog as a scope-review aid; C6 system prompt redacted,
  `tools[].description` validate-only.
- `/bug` coverage required a runtime wrap because the summary request is built without
  `onPayload`; the correct long-term fix is upstream and is recorded as pending in
  MIGRATION.md.
