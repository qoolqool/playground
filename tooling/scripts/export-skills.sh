#!/usr/bin/env bash
# Copy the skills this repo still tracks into the private skills clone.
#
#   ./tooling/scripts/export-skills.sh ~/lab/skills
#
# Run once, from the host, after cloning the private repo. It copies
# tooling/skills/<name>/ into <clone>/skills/<name>/ and prints the git command
# that removes them from the public tree. It deletes nothing itself, so a bad
# destination path costs a re-copy, not the skills.
#
# After copying: commit and push in the skills repo, then run the printed git
# command here and commit. See doc/skills-source.md.
set -euo pipefail

dest=${1:-}
if [ -z "$dest" ]; then
    echo "usage: $0 <private-skills-clone>" >&2
    echo "  e.g. $0 ~/lab/skills" >&2
    exit 2
fi
if [ ! -d "$dest" ]; then
    echo "error: destination does not exist: $dest" >&2
    echo "  clone the private repo first, then re-run" >&2
    exit 2
fi

src="$(cd "$(dirname "$0")/.." && pwd)/skills"
if [ ! -d "$src" ]; then
    echo "error: no skills directory at $src" >&2
    exit 1
fi

mkdir -p "$dest/skills"
copied=0
skipped=0
for dir in "$src"/*/; do
    name="$(basename "${dir%/}")"
    if [ -L "${dir%/}" ]; then
        echo "skip $name (symlink, provided by the clone already)"
        skipped=$((skipped + 1))
        continue
    fi
    [ -d "$dir" ] || continue
    [ -f "${dir}SKILL.md" ] || continue
    mkdir -p "$dest/skills/$name"
    cp -a "$dir." "$dest/skills/$name/"
    copied=$((copied + 1))
done

echo "copied $copied skills into $dest/skills (skipped $skipped symlinks)"
echo
echo "Next, in the skills repo:"
echo "  cd $dest && git add skills && git commit -m 'move skills out of the public tooling repo'"
echo
echo "Then here, once the skills are pushed:"
echo "  for d in tooling/skills/*/; do git rm -r -q \"\${d%/}\"; done"
echo "  git add tooling/skills/README.md && git commit -m 'skills: keep only the drop-in README'"
echo
echo "Verify after removal:"
echo "  SKILLS_DIR=$dest python3 tooling/scripts/kb_paths.py skills"
echo "  echo 'turn this into slides' | python3 tooling/router/route.py --k 8"
