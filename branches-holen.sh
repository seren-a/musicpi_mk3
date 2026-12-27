#!/bin/bash
# Legt jeden Branch als eigenen Ordner neben diesen hier, alle aus einem einzigen Klon (git worktree).
#   bash branches-holen.sh      einmal am Anfang, und wieder, wenn auf GitHub ein Branch dazugekommen ist
set -euo pipefail
cd "$(dirname "$0")"
git config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*'
git fetch --prune origin
for b in $(git for-each-ref --format='%(refname:lstrip=3)' refs/remotes/origin); do
  case "$b" in main|HEAD) continue;; esac
  if [ -e "../$b" ]; then echo "schon da:  $b"; continue; fi
  git worktree add "../$b" "$b" >/dev/null && echo "angelegt:  $b"
done
