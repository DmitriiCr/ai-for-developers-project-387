#!/usr/bin/env bash
# Сгенерированные файлы совпадают с контрактом. Запускается после `mise run generate`
# (задача generate:check). `git diff` не видит файлов, которых нет в индексе,
# поэтому новые файлы, созданные генерацией, проверяются отдельно.
set -euo pipefail

paths=(openapi frontend/src/api backend/app/generated)
status=0

git diff --exit-code -- "${paths[@]}" || status=1

untracked=$(git ls-files --others --exclude-standard -- "${paths[@]}")
if [ -n "$untracked" ]; then
  echo "Генерация создала файлы, которых нет в коммите:" >&2
  echo "$untracked" >&2
  status=1
fi

if [ "$status" -ne 0 ]; then
  echo "Запустите mise run generate и закоммитьте результат." >&2
fi
exit "$status"
