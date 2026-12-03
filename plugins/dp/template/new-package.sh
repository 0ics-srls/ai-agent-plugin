#!/usr/bin/env bash
# Copies the package template to <target-dir> and fills in the names.
#   new-package.sh <name> <target-dir> <github-org>
#     <name>  the manifest name: lowercase kebab-case, at most 40 characters, without the dp- prefix (repo dp-<name>)
# The target folder must not exist or be empty. Prints the files it wrote.
set -euo pipefail
name="${1:?usage: new-package.sh <name> <target-dir> <github-org>}"
target="${2:?usage: new-package.sh <name> <target-dir> <github-org>}"
org="${3:?usage: new-package.sh <name> <target-dir> <github-org>}"
[[ "$name" =~ ^[a-z][a-z0-9]*(-[a-z0-9]+)*$ && ${#name} -le 40 && "$name" != ui && "$name" != registrations ]] \
  || { echo "Name '$name' is not valid: lowercase kebab-case, starts with a letter, at most 40 characters." >&2; exit 2; }
[[ "$name" != dp-* ]] || { echo "Drop the dp- prefix: the repo is dp-<name>, the manifest name is <name>." >&2; exit 2; }
if [[ -e "$target" && -n "$(ls -A "$target" 2>/dev/null)" ]]; then echo "$target exists and is not empty." >&2; exit 2; fi
snake="${name//-/_}"
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$target"
cp -R "$here/package/." "$target/"
find "$target" -type f | while IFS= read -r f; do
  sed -i.bak -e "s/__PKG_SNAKE__/$snake/g" -e "s/__PKG__/$name/g" -e "s/__ORG__/$org/g" "$f" && rm -f "$f.bak"
done
printf '__pycache__/\n*.pyc\n.venv/\nnode_modules/\n.data/\n.logs/\n' > "$target/.gitignore"
printf '* text=auto eol=lf\n' > "$target/.gitattributes"
if grep -rl -e '__PKG' -e '__ORG__' "$target" >/dev/null 2>&1; then echo "Some placeholders were not replaced." >&2; exit 1; fi
(cd "$target" && find . -type f | sort)
echo "Package dp-$name (manifest name $name, dataset schema ds_$snake) written to $target."
