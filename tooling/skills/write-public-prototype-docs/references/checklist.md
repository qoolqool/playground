# Release checklist

Run the scripts first. They cover the mechanical checks. Then review the judgment
items by hand. A clean script is not a release approval.

## Reserved namespaces

Use one set across the whole documentation set, and say on the front door that
the names are reserved.

| Kind | Use |
| --- | --- |
| Hostnames | `example.com`, `example.net`, `example.org`, and their subdomains, such as `node-a.example.com` |
| Special-use names | `.invalid`, `.test`, `.example`, `.localhost` |
| IPv4 | `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `127.0.0.1` |
| IPv6 | `2001:db8::/32` and `::1` |
| Ports | A placeholder such as `<port>`, or an unassigned high port when a number is needed |
| Tokens and keys | A placeholder such as `<token>`, `<credential>` or `<key-id>` |
| MAC addresses | `00:00:5e:00:53:xx` when a documentation MAC is needed |
| Paths | A role path such as `/srv/<component>/config`, never a real checkout path |

Do not use a real public domain, a real cloud hostname, a private address range
as if it were an example, or a real ticket number.

## 1. Mechanical checks

From the documentation set's root:

```bash
python3 <skill-dir>/scripts/check_public_docs.py . \
  --index SUMMARY.md --index llms.txt \
  --archify-dir archify \
  --require-status

python3 <skill-dir>/scripts/anonymity_sweep.py . \
  --deny-list <path-outside-the-tree>/deny-list.txt
```

The checker reports:

- pages missing from an index, and index entries with no page;
- local links and anchors that do not resolve;
- em dashes, en dashes and curly quotes;
- first-person wording;
- headings that look title case;
- IP addresses outside the documentation ranges;
- URLs and hostnames outside the reserved example namespaces;
- shell fences that need a runnable-snippet review;
- leftover candidate, receipt, browser-check, log, raw capture or review files;
- missing light or dark PNG pairs, and PNGs not linked to their HTML;
- missing status or written-against revision lines when `--require-status` is on.

The anonymity sweep reports:

- deny-list terms in the working tree, filenames and alt text;
- PNG text chunks, EXIF presence and HTML or SVG metadata;
- deny-list terms in git history and historical filenames;
- commit author and email metadata;
- personal email domains in commit identities.

Keep the deny-list outside the published tree. It is the authoritative list of
real names, hosts, paths, tickets, domains and tokens. A clean tree with a dirty
history is not anonymous.

Metadata warnings are review prompts, not automatic leaks. A diagram title such
as "The path lifecycle" is fine. A title or PNG comment that carries a customer,
host, path or ticket is not.

## 2. Manual judgment

These are the checks a script cannot settle.

1. **Reader action.** Can the stated reader configure, call, operate or judge the
   thing from the page alone? If not, reframe the paragraph as guidance or a
   requirement, or remove it.
2. **Runnable snippet.** Does the snippet contain a real host, a real credential,
   a complete invocation that would succeed, or a copy-paste sequence with no
   placeholder? If yes, replace it with a shape or a numbered procedure. See the
   runnable definition in the main skill.
3. **Procedure completeness.** Does every procedure use numbered steps,
   placeholders, an expected outcome, and a sentence naming what is deliberately
   omitted?
4. **Truth.** Is every interface name, shape, default and error verified against
   the stated revision? Does the page say what happens when the system wins?
5. **Measurement.** Does every figure name its configuration, repetitions,
   percentile and layer? Is a single run labelled as one run? Is a path-layer
   figure kept away from a payment-layer bound?
6. **Body and remark.** Is the design in the body and the production requirement
   in the remark, with no sentence carrying both?
7. **Scope and disclosure.** Does the scope page state what is demonstrated, what
   is simulated, and the trigger for revisiting each simplification? Does a page
   that names a weak trust anchor describe it at design level without exploit
   steps?
8. **Diagram judgment.** Is the diagram legible at its rendered width? Does it
   answer one question, with labels the page supports? Was the PNG inspected, not
   just generated?
9. **Maintenance.** Does every page carry a status and revision? Does the ledger
   cover the claims that carry a decision? Does the changelog record every added,
   renamed or removed page? Does every renamed or removed page have a redirect or
   tombstone? Does every cross-reference use an explicit anchor rather than a
   heading alone?
10. **Index and page job.** Does every page appear in both indexes, and does each
    page do one job: explanation, how-to, reference, or worked example?

## 3. Security disclosure review

A page that names a trust anchor, a weak default or a bypass is a disclosure in
practice, even when it reads as design commentary.

- Describe the weakness at design level. No exploit steps, payloads, or
  reproduction recipes.
- Say what the mitigation is and what condition triggers a revisit.
- If the weakness is exploitable, do not publish the exploit. Publish the
  mitigation and the residual risk.
- Give that page a separate release review before it goes public.
- Record the review in the unpublished ledger with the reviewer role and date.

## 4. Repo-level anonymity sweep

The working tree is only one surface. Before release, also check:

- git history, because an earlier commit may contain a name, host, path or ticket
  even when the current tree is clean;
- commit author and email metadata;
- PNG text chunks and EXIF, HTML `<title>` and `<meta>`, and SVG `<title>` and
  `<desc>`;
- alt text and image filenames;
- the deny-list file, kept outside the tree.

If the repository has no usable history or metadata, say that in the review.
Silence is not evidence of cleanliness.

## 5. The judgment rule

If the checker and the manual review disagree, the manual review wins. The
checker knows syntax, not truth. If a warning is a false positive, record why.
If a page cannot be verified, change its status rather than inventing support.
