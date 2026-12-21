#!/usr/bin/env bash
# Repo boundary rule: this repo consumes sibling repos ONLY through their
# published, versioned artifacts — never by path or import. Fails on any reference to a
# sibling repo's directory or Python package. Docs (*.md) are exempt: describing another
# repo is fine, depending on it is not. A line may opt out with `boundary-ok: <reason>`.
# Checks the git index, so stage new files before running it locally.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
pattern=$(cat .github/boundary_pattern)
hits=$(git grep -nE "$pattern" -- . ':!*.md' ':!.github/boundary_pattern' | grep -v 'boundary-ok:' || true)
if [ -n "$hits" ]; then
  echo "❌ reaches into another omega repo:"; echo "$hits" | sed 's/^/   /'; exit 1
fi
echo "✅ repo boundaries hold"
