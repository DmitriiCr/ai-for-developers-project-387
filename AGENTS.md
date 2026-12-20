# AGENTS.md

Календарь звонков: TypeSpec-контракт, бэкенд на FastAPI, фронтенд на Vite + React. Требования к продукту описаны в `README.md`.

## Структура

- `spec/` — контракт API на TypeSpec (`main.tsp`). Источник правды для API.
- `openapi/openapi.yaml` — OpenAPI, сгенерированный из `spec/`.
- `backend/` — FastAPI, Python 3.14, зависимости через uv (`pyproject.toml`, `uv.lock`).
- `frontend/` — Vite + React + TypeScript, зависимости через pnpm.
- `e2e/` — браузерные тесты на Playwright (только Chromium), пакет workspace pnpm. Сервер для них поднимает `backend/tests/e2e_server.py`: он лежит вне `backend/app/` и в образ не попадает (ADR 0006).
- `Dockerfile` и `.dockerignore` — один образ, FastAPI отдаёт API и собранный фронтенд (папка из `FRONTEND_DIST`, см. ADR 0001).
- `mise.toml` — версии всех инструментов и задачи. `hk.pkl` — git-хуки и набор проверок.
- `release-please-config.json`, `.release-please-manifest.json`, `version.txt`, `CHANGELOG.md` — релизы через release-please (см. «Коммиты»).
- `.mcp.json` (Claude Code) и `opencode.json` (OpenCode) — MCP-сервер Render, вход через OAuth, ключей в файлах нет (см. README, «Деплой»). В `opencode.json` ещё правило `external_directory`: файловые инструменты OpenCode не выходят за репозиторий, кроме `~/.agents/skills`. Ключи и токены в репозиторий не коммитятся, локальные файлы агентов перечислены в `.gitignore`.
- `.github/workflows/opencode.yml` — агент OpenCode в Actions по командам `/oc` и `/opencode` владельца репозитория (см. README, «Агент в GitHub»). В Actions вопросы задать некому: открытые вопросы агент пишет в ответ.
- `.github/workflows/opencode-triage.yml` — автотриаж новых issue владельца по скиллу `triage`: комментарий и метки категории и состояния, без правок кода. Готовые тикеты (`ready-for-agent`, `ready-for-human`) пропускает, см. `docs/agents/triage-labels.md`.
- `.github/workflows/opencode-review.yml` — независимое авторевью PR по критериям `REVIEW.md` из базовой ветки, только чтение. `.github/workflows/browser-check.yml` — браузерные сценарии на точном head SHA PR, trace и SHA в артефакте.
- `.github/workflows/opencode-audit.yml` — ежедневный аудит Lighthouse по переменной `APP_URL` и ручной запуск; агент создаёт issue с меткой `audit` по новой находке и пишет вывод в «Журнал аудита Lighthouse». Отчёты только в артефактах и в игнорируемом `.audit/`, в коммиты не попадают.
- `REVIEW.md` — критерии ревью календаря и выбор глубины проверки по риску. `.github/pull_request_template.md` — разделы PR: связи, проверки, риск, откат.
- `docs/product-rules.md` — правила продукта, единственный их источник; спецификация, `README.md` и doc-комментарии `spec/main.tsp` ссылаются на него.
- `docs/adr/` — архитектурные решения, `GLOSSARY.md` — термины предметной области (см. [Agent skills](#agent-skills)).

## Команды

- `mise install`, затем `mise run setup` — инструменты, зависимости, Chromium для браузерных тестов и git-хуки.
- `mise run check` — все проверки, включая браузерные тесты (`mise run e2e`), кроме сборки и запуска Docker-образа (`mise run docker:smoke`, в CI). Нужен установленный Chromium Playwright: его ставит `mise run setup` или `pnpm --filter @call-booking/e2e exec playwright install chromium`. Изменение не готово, пока эта команда не проходит. Хук `pre-push` браузерные тесты не запускает, их запускает CI.
- `mise run fix` — безопасные автоисправления (форматирование, часть правил линтеров).
- `mise run generate` — пересобрать всё, что генерируется из контракта.
- `mise run test` — тесты бэкенда (pytest) и фронтенда (Vitest).
- `mise run e2e` — только браузерные тесты: собирает фронтенд и запускает Playwright против uvicorn из `backend/tests/e2e_server.py` на свободном порту. При падении trace лежит в `e2e/test-results/`, открыть: `pnpm --filter @call-booking/e2e exec playwright show-trace <путь к trace.zip>`.
- `mise run docker:smoke` — собрать образ, запустить с `PORT=8080` и проверить `/`, `/book`, `/api/event-types`, `/api/profile`; нужен Docker, в CI запускается отдельной задачей.

Запуск для разработки, в двух терминалах:

- `mise run dev:backend` — API (uvicorn с перезапуском при правках) на `http://localhost:8000`.
- `mise run dev:frontend` — Vite на `http://localhost:5173`; запросы `/api` он проксирует на `:8000`, поэтому бэкенд должен быть запущен.

## Сгенерированные файлы

Эти файлы никогда не правятся вручную. Меняйте `spec/main.tsp` и запускайте `mise run generate`:

- `openapi/openapi.yaml`
- `frontend/src/api/schema.d.ts`
- `backend/app/generated/`

CI пересобирает их (`mise run generate:check`) и падает, если результат отличается от закоммиченного или генерация создала новый файл, которого нет в коммите.

## Коммиты

Формат [Conventional Commits](https://www.conventionalcommits.org/): `<type>(<scope>): <описание>`. Хук `commit-msg` и CI проверяют заголовок через commitlint. По этим заголовкам release-please (`.github/workflows/release-please.yml`) считает версию и changelog: на каждый push в `main` он открывает или обновляет Release PR, а мерж Release PR создаёт тег `vX.Y.Z` и GitHub Release.

- `feat:` — новая функциональность (minor).
- `fix:`, `perf:` — исправление ошибки или ускорение (patch).
- `feat!:` или строка `BREAKING CHANGE:` в теле — ломающее изменение (major).
- `docs:`, `test:`, `refactor:`, `build:`, `ci:`, `chore:`, `style:` — без релиза.

Версия проекта — в `.release-please-manifest.json` и `version.txt`. Их, как и `CHANGELOG.md`, меняет только release-please; поля `version` в `package.json` и `pyproject.toml` релизом не считаются.

Один коммит — одна тема.

PR вливается squash-мержем. commitlint на `main` проверяет и тело итогового коммита, поэтому при мерже задайте короткое тело явно (`gh pr merge --squash --body "Closes #N"`): тело по умолчанию склеивает сообщения всех коммитов PR, и строки длиннее 100 символов в футере роняют CI на `main` (так было с #21).

Описание PR заполняет все разделы `.github/pull_request_template.md`: ссылки на обращение, спецификацию, тикеты и согласование человеком (`Closes #N` для закрываемых тикетов), проверки с командами, ссылками на прогоны и проверенным SHA, риск и откат. Риск оценивается по последствиям ошибки, как в `REVIEW.md`.

Коммит с работой по тикету ссылается на тикет: номер в заголовке (`feat(backend): модуль времени владельца (#18)`) или строка `Refs #18` / `Closes #18` в теле. Заголовок PR, который вливается через squash, тоже содержит номер тикета. Без ссылки остаются только коммиты Dependabot и release-please. Нет тикета на работу — сначала создайте его.

## Правила проверок

- Не отключайте правило линтера и не ослабляйте проверку, чтобы изменение прошло. Исключение должно быть узким (один путь и одно правило), содержать причину в комментарии и требует решения человека.
- Не используйте `git commit --no-verify`: CI всё равно запустит те же проверки.
- Не редактируйте `.github/workflows/hexlet-check.yml` — его генерирует Хекслет.
- Actions в workflow закрепляются по полному SHA коммита с комментарием версии.

## Agent skills

### Issue tracker

Задачи и спецификации живут в GitHub Issues этого репозитория, [DmitriiCr/ai-for-developers-project-387](https://github.com/DmitriiCr/ai-for-developers-project-387/issues), работа через `gh`. См. `docs/agents/issue-tracker.md`.

Приложение перенесено из первого проекта [DmitriiCr/ai-for-developers-project-386](https://github.com/DmitriiCr/ai-for-developers-project-386), версия [v1.1.0](https://github.com/DmitriiCr/ai-for-developers-project-386/releases/tag/v1.1.0). Его спецификация ([#36](https://github.com/DmitriiCr/ai-for-developers-project-386/issues/36)), карта решений ([#2](https://github.com/DmitriiCr/ai-for-developers-project-386/issues/2)) и тикеты остаются там как история, новые задачи туда не заводятся. Ссылки на issue в `docs/adr/` ведут туда же, а номера `#N` в `CHANGELOG.md` до версии 1.1.0 относятся к первому проекту: `gh issue view <N> -R DmitriiCr/ai-for-developers-project-386`.

### Triage labels

Стандартные метки: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. См. `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` и `docs/adr/` в корне. См. `docs/agents/domain.md`.
