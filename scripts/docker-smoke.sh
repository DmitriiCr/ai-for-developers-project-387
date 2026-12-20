#!/usr/bin/env bash
# Smoke-проверка образа: собрать, запустить с PORT=8080, дождаться готовности
# и проверить /, /book, /api/event-types и /api/profile. Нужен Docker.
# Запуск: `mise run docker:smoke`.
set -euo pipefail

image=call-booking:smoke
container=call-booking-smoke
host_port=${SMOKE_HOST_PORT:-8080}
# Общий таймаут ожидания готовности, секунды.
ready_timeout=${SMOKE_READY_TIMEOUT:-60}
base="http://127.0.0.1:${host_port}"

cleanup() {
  docker rm --force "$container" >/dev/null 2>&1 || true
}

docker build --tag "$image" .

cleanup
trap cleanup EXIT
docker run --detach --name "$container" --env PORT=8080 \
  --publish "127.0.0.1:${host_port}:8080" "$image" >/dev/null

# Повторные запросы вместо фиксированной паузы: пока порт не слушает, curl
# получает ошибку соединения и повторяет, но не дольше ready_timeout.
if ! curl --silent --show-error --fail --output /dev/null --max-time 5 \
  --retry 1000 --retry-delay 1 --retry-all-errors --retry-max-time "$ready_timeout" \
  "$base/"; then
  echo "Контейнер не ответил на GET / за ${ready_timeout} с" >&2
  docker logs "$container" >&2
  exit 1
fi

failed=0
# expect <путь> <начало Content-Type>: ответ 200 с нужным типом содержимого.
expect() {
  local result
  result=$(curl --silent --show-error --max-time 5 --output /dev/null \
    --write-out '%{http_code} %{content_type}' "$base$1")
  case $result in
    "200 $2"*) echo "ok   GET $1 -> $result" ;;
    *)
      echo "FAIL GET $1 -> $result (ждали 200 $2)" >&2
      failed=1
      ;;
  esac
}

expect / text/html
expect /book text/html
expect /api/event-types application/json
expect /api/profile application/json

# uvicorn должен сам завершиться по SIGTERM. Код 137 значит, что Docker не
# дождался остановки и убил процесс по SIGKILL.
docker stop --time 10 "$container" >/dev/null
exit_code=$(docker inspect --format '{{.State.ExitCode}}' "$container")
if [ "$exit_code" = 0 ]; then
  echo "ok   SIGTERM -> код выхода 0"
else
  echo "FAIL SIGTERM -> код выхода $exit_code (ждали 0)" >&2
  docker logs "$container" >&2
  failed=1
fi

exit "$failed"
