#!/usr/bin/env bash
# Начало диапазона коммитов одного push для commitlint, betterleaks и oasdiff.
# Использование: bash scripts/commit-range.sh <before> <sha>; печатает коммит,
# от которого (не включая) проверять коммиты до <sha>.
set -euo pipefail

from=$1
to=$2
zero=0000000000000000000000000000000000000000

# Обычный push: прежняя вершина ветки — предок новой.
if [ "$from" != "$zero" ] && git merge-base --is-ancestor "$from" "$to" 2>/dev/null; then
  echo "$from"
  exit 0
fi

# Новая ветка (before пустой) или force-push (прежней вершины нет в истории):
# коммиты ветки от main, а для самого main — только новый коммит.
base=$(git merge-base origin/main "$to" 2>/dev/null || true)
if [ -n "$base" ] && [ "$base" != "$to" ]; then
  echo "$base"
elif parent=$(git rev-parse --verify --quiet "$to^"); then
  echo "$parent"
else
  # Единственный коммит репозитория: проверять не от чего.
  echo "$to"
fi
