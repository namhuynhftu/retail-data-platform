#!/usr/bin/env bash
# Release notes from Conventional Commits: every commit since the previous tag, grouped by
# type. Usage: .github/release_notes.sh <tag>  (prints markdown to stdout)
set -euo pipefail
tag=$1
prev=$(git describe --tags --abbrev=0 "${tag}^" 2>/dev/null || true)
range=${prev:+$prev..}$tag
echo "## $tag${prev:+ (since $prev)}"
for t in feat fix perf refactor docs test ci build chore; do
  lines=$(git log --no-merges --format='- %s (%h)' "$range" | grep -E "^- $t(\(|:|!)" || true)
  if [ -n "$lines" ]; then printf '\n### %s\n%s\n' "$t" "$lines"; fi
done
other=$(git log --no-merges --format='- %s (%h)' "$range" \
  | grep -vE '^- (feat|fix|perf|refactor|docs|test|ci|build|chore)(\(|:|!)' || true)
if [ -n "$other" ]; then printf '\n### other\n%s\n' "$other"; fi
