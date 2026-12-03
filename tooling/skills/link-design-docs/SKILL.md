---
name: link-design-docs
description: Link a set of design docs into one navigable, cross-referenced set and find which design docs are missing. Inventories the built system (job spec, scripts, decision records, requirement IDs), maps each design area to a doc, produces or updates the design index and coverage matrix, adds Depends on / Required by / Supersedes links, and lists gaps as stubs. Use whenever the user wants to link design docs, check design coverage, make sure no design doc is missing, build a design index or reading order, find undocumented design areas, or reconcile the design docs with the implementation, even if they never say "coverage" or "traceability".
---

# Link design docs and find the missing ones

A set of design docs fails in two ways that are invisible from inside any single doc: a design area has no doc at all, and the docs that exist do not point at each other. Reading the docs cannot reveal the first, because an absent doc leaves no trace. So coverage has to be measured against something outside the docs: the built system and its records.

This skill makes that measurement, links the docs, and reports gaps. It does not write the missing docs. It produces stubs, and `write-forward-design-doc` (if available) writes them.

## Honesty rule

"No missing design doc" is a claim about completeness, and completeness can only be claimed against a stated inventory. Never report coverage as complete. Report it as: "every item in the inventory below maps to a doc", and show the inventory. When the inventory could not be built from some source (no access, nothing found), say so. A thin inventory gives false assurance.


## Repository setup (this workspace)

This skill is configured for a layered documentation set. Point `--design-dir` at your
own layout; the shape below is what the checker expects:

- **Design directory:** `<docs-root>/02-design/`, with one numbered subdirectory per layer (for example `01-infrastructure`, `02-dlt`, `03-application`, `04-test-strategy`, `05-participant-transport`, `06-observability-and-security`) and files numbered in date order inside each layer.
- **Index:** `00-reading-order.md` beside the design directory. It holds the chronological register for analyses, designs and plans. Coverage, dependency and gap sections are appended to it rather than kept in a separate `README.md`.
- **Metadata:** YAML properties at the top of each document (`title`, `date`, `type`, `status`, `scope`, `derived_from`, `implementation`). The checker reads those, not bold header lines.
- **Links:** relative to the document. A sibling is `./<file>.md`; another layer is `../<layer>/<file>.md`.
- **Checker invocation:** `python3 scripts/check_design_links.py <design_dir> --index ../00-reading-order.md`.

The index is also the published reading order, so keep the coverage matrix below the register and do not duplicate the register in it.

## Workflow

1. **Locate** the design directory and any existing index. Default: `02-design/` beside the docs root, with `../00-reading-order.md`. Ask only if neither exists.
2. **Inventory the design areas** from the built system (see "Building the inventory"). Keep the inventory as its own list with the source of each item.
3. **Read the existing docs**: header block, requirements, decisions, related-design lines, and what each doc says its scope is. Record each doc's design question in one line.
4. **Map** inventory items to docs, one of: Covered, Partial (mentioned but no decision or requirement), Uncovered, or Not design (pure operations, no design decision). Every Partial and Uncovered item becomes a gap.
5. **Check the other direction**: every doc should map to at least one inventory item or requirement. A doc with none is an orphan or a plan, and goes in the report.
6. **Link.** Add or update `## Related designs` at the end of each doc (format below) and add the coverage matrix, dependency map and gap list below the register in the index.
7. **Run the checker**: `python3 scripts/check_design_links.py <design_dir> --index ../00-reading-order.md`. Fix errors until it exits 0. Warnings are advisory.
8. **Report** the gaps as stubs and tell the user what the inventory covered and what it could not.

## Building the inventory

Pull items from every source available. Each item is a design area, meaning a place where a choice was made or a constraint holds. Use these lenses so absences show up, not only things you already know about:

- **Structure**: job groups, task lifecycles, shared volumes, networks, services, and what each is responsible for.
- **Cross-cutting concerns**: identity and trust, secrets, provisioning and configuration, startup ordering and readiness, discovery and naming, addressing and size limits, observability, failure and diagnosis, security boundary, data and state, deployment and rollback, testing and verification, migration.
- **Records**: decision records, evaluation reports, benchmark reports, requirement IDs cited in code comments or specs, TODO or "workaround" comments (a workaround usually marks an undocumented constraint).
- **Variability**: configuration variables and feature flags. A flag that changes behaviour is a design decision.
- **Seams between docs**: anything one doc says it depends on but does not own ("the config-provisioner writes the headscale config" is a dependency that must land in the provisioning doc).

For each item record: name, source (file or record), and the one-line question it answers. Do not invent items to fill a lens. An empty lens is reported as "nothing found in <sources>".

## Link format

Add this section to every doc (before any Implementation reference section). Use relative links.

```
## Related designs
- Depends on: [Provisioning and configuration contract](../01-infrastructure/03-provisioning-and-configuration.md)
- Required by: [Overlay adoption](../01-infrastructure/01-overlay-adoption.md)
- Supersedes: (none)
- Superseded by: (none)
```

Rules:
- Relations are reciprocal. If A depends on B, B lists A under Required by. The checker enforces this.
- "Depends on" means A's correctness assumes B's contract holds, not "A mentions B".
- Cross-doc references to a requirement or decision are qualified with the doc: `provisioning-config#R4`, never bare `R4`. Local IDs repeat across docs, so a bare ID is ambiguous.
- A superseded doc keeps its text and gains a Superseded by line at the top of Status.

## Index format

The index is the source of truth for coverage. Use `references/index-template.md`. It holds the reading order, the coverage matrix, the gaps list and the inventory sources.

## Gap stubs

For each gap, give the user a stub they can hand to the writing step:

```
Gap G1: <design area>
Question: <the one design question it would answer>
Why it is a gap: Uncovered | Partial (where it is mentioned)
Evidence in the system: <file, record, or flag>
Likely neighbours: Depends on <doc>; Required by <doc>
Rationale sources available: <records found, or "none, will need your input">
```

## Reply

Summarise: inventory size and sources, counts by Covered / Partial / Uncovered / Not design, orphan docs, link fixes made, checker result, and the gap stubs. Say plainly what the inventory could not see.

For the template and a worked example on a real set of docs, read `references/index-template.md` and `references/worked-example.md`.
