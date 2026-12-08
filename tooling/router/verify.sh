#!/bin/bash
# Verify the skill router end to end. Exit 1 on a failed check.
#
#   tooling/router/verify.sh            # wiring + retriever + telemetry
#   tooling/router/verify.sh --eval     # also run the offline accuracy eval
#   tooling/router/verify.sh --measure  # also print the recorded prompt cost
#
# Checks are ordered cheapest first so a break shows up before the eval run.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1

ROUTER=tooling/router
EXT=.pi/extensions/skill-router.ts
LOG=$(python3 -c "import json;print(json.load(open('$ROUTER/config.json')).get('log_path','/workspace/dev/router.log'))")
MODE=$(python3 -c "import json;print(json.load(open('$ROUTER/config.json')).get('mode','shadow'))")
fail=0
ok()   { printf '  ok    %s\n' "$1"; }
bad()  { printf '  FAIL  %s\n' "$1"; fail=1; }
warn() { printf '  warn  %s\n' "$1"; }

echo "1. retriever (route.py)"
out=$(printf 'review this diff' | python3 "$ROUTER/route.py" --k 8 2>&1)
if ! python3 -c "import json,sys;d=json.loads(sys.argv[1]);assert d['shortlist'],'empty';assert d['catalog_size']>0" "$out" 2>/dev/null; then
    bad "route.py did not return a usable shortlist: $out"
else
    ok "route.py -> catalog_size=$(python3 -c "import json,sys;print(json.loads(sys.argv[1])['catalog_size'])" "$out")"
    ok "sample shortlist: $(python3 -c "import json,sys;print(','.join(json.loads(sys.argv[1])['shortlist'][:4]))" "$out")"
fi

echo "2. catalog vs the skills pi actually loads"
drift=$(python3 - "$ROUTER" <<'PY'
import json, pathlib, sys
sys.path.insert(0, sys.argv[1])
import route
catalog = {n for n, _ in route.load_catalog()}
loaded = {p.name for p in pathlib.Path('.pi/skills').iterdir() if p.is_dir()}
loaded |= {p.name for p in (pathlib.Path.home() / '.pi/agent/skills').iterdir() if p.is_dir()}
extra = sorted(catalog - loaded)   # routed but never passed: wasted shortlist slot
missing = sorted(loaded - catalog) # passed but unroutable: never in a shortlist
print(json.dumps({"catalog": len(catalog), "loaded": len(loaded),
                  "in_catalog_not_loaded": extra, "loaded_not_in_catalog": missing}))
PY
)
echo "  $drift"
if python3 -c "import json,sys;d=json.loads(sys.argv[1]);sys.exit(0 if not d['in_catalog_not_loaded'] and not d['loaded_not_in_catalog'] else 1)" "$drift"; then
    ok "catalog and loaded set agree"
else
    bad "catalog/loaded drift - names in the catalog must match the skill directory names pi renders"
fi

echo "2b. every SKILL.md frontmatter parses"
# A malformed description or an unquoted colon silently removes the skill from
# pi's prompt and from the router catalog. Cheap to check, expensive to miss.
if python3 - <<'PY'
import pathlib, re, sys, yaml
bad = []
for root in ('agent-skills/skills', 'tooling/skills'):
    for f in pathlib.Path(root).glob('*/SKILL.md'):
        if f.is_symlink() or f.parent.is_symlink():
            continue
        m = re.search(r'^---\n(.*?)\n---', f.read_text(), re.S)
        if not m:
            bad.append(f"{f}: no frontmatter"); continue
        try:
            fm = yaml.safe_load(m.group(1)) or {}
        except Exception as e:
            bad.append(f"{f}: {str(e).splitlines()[0]}"); continue
        if not fm.get('name') or not fm.get('description'):
            bad.append(f"{f}: missing name or description")
print("\n".join(bad))
sys.exit(1 if bad else 0)
PY
then
    ok "all frontmatter parses"
else
    bad "a SKILL.md has invalid frontmatter; that skill is silently unavailable"
fi

echo "2c. one home per skill"
# tooling/skills/ is a drop-in point and holds only README.md. A skill directory
# there means the same skill lives twice, and the copies drift: the router and pi
# read the clone, so the tracked copy is read by nothing and misleads the next
# reader.
strays=$(find tooling/skills -mindepth 1 -maxdepth 1 ! -name README.md | wc -l)
if [ "$strays" -eq 0 ]; then
    ok "tooling/skills holds only README.md"
else
    bad "$strays entr(y|ies) in tooling/skills/ besides README.md: $(find tooling/skills -mindepth 1 -maxdepth 1 ! -name README.md -printf '%f ')"
fi

echo "3. hook wiring"
if diff -q "$ROUTER/skill-router.ts" "$EXT" >/dev/null 2>&1; then
    ok "$EXT is in sync with $ROUTER/skill-router.ts"
else
    bad "$EXT differs from $ROUTER/skill-router.ts (entrypoint copies it at boot)"
fi
if python3 -c "import json,sys;print('\n'.join(json.load(open('.pi/settings.json'))['extensions']))" | grep -qx "$EXT"; then
    ok "$EXT is registered in .pi/settings.json"
else
    bad "$EXT is not listed in .pi/settings.json extensions"
fi

echo "4. per-turn log ($LOG)"
if [ ! -f "$LOG" ]; then
    bad "no log file, the hook has never run a turn"
else
    python3 - "$LOG" "$MODE" <<'PY'
import json, sys
path, mode = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for l in open(path) if l.strip()]
modes = {r.get("mode") for r in rows}
print(f"  lines={len(rows)} modes={sorted(modes)} config_mode={mode}")
if modes and modes != {mode}:
    print("  FAIL  log disagrees with config.json; a stale hook or env override is in play")
    sys.exit(1)
short = sum(1 for r in rows if r.get("shortlist"))
inv = sum(1 for r in rows if r.get("invoked"))
hit = sum(1 for r in rows if r.get("hit"))
print(f"  shortlist non-empty on {short}/{len(rows)} turns")
print(f"  invoked detected on {inv}/{len(rows)} turns, hit on {hit}")
if inv * 10 < len(rows):
    print(f"  warn  invoked fires on {inv}/{len(rows)}: hit rate is not measurable until this climbs")
PY
    [ $? -eq 0 ] && ok "log is consistent with config" || bad "log/config mismatch"
fi

echo "5. mode effect on the prompt"
if [ "$MODE" != "active" ]; then
    warn "mode=$MODE: the router does NOT touch the prompt, so it cannot change token use"
else
    warn "mode=active: changing this section per turn invalidates the provider prefix cache"
fi

if [ "${1:-}" = "--eval" ]; then
    echo "6. offline accuracy"
    python3 "$ROUTER/eval/eval_fts5.py" --intents 2>&1 | tail -8
fi

if [ "${1:-}" = "--measure" ]; then
    echo "7. recorded prompt cost (newest session)"
    python3 - <<'PY'
import glob, json
files = sorted(glob.glob('/home/tool/.pi/agent/sessions/*/*.jsonl'))
if not files:
    print("  no session file found"); raise SystemExit
for line in open(files[-1]):
    o = json.loads(line)
    if o.get("type") != "message" or o["message"].get("role") != "system":
        continue
    secs = o["message"].get("sections", {})
    total = sum(len(json.dumps(v)) for v in secs.values())
    for k, v in sorted(secs.items(), key=lambda kv: -len(json.dumps(kv[1])))[:4]:
        print(f"  {len(json.dumps(v)):6d} chars  {k}")
    print(f"  {total:6d} chars total  (~{total//4} tokens per request before the transcript)")
    break
PY
fi

echo
[ "$fail" -eq 0 ] && echo "router checks passed" || echo "router checks FAILED"
exit "$fail"
