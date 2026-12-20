import { createServer } from 'node:net'
import { fileURLToPath } from 'node:url'
import { defineConfig, devices } from '@playwright/test'
import { E2E_NOW } from './reference.js'

// Браузерные тесты против настоящего сервера: uvicorn из backend/tests/e2e_server.py
// отдаёт API и сборку фронтенда. Сборку делает `mise run e2e` до запуска Playwright.

// Свободный порт выбирается один раз в главном процессе и через окружение
// доходит до воркеров, которые читают этот файл заново. Фиксированный порт
// мешал бы параллельным прогонам и занятому :8000 от `mise run dev:backend`.
process.env.E2E_PORT ??= String(await freePort())
const baseURL = `http://127.0.0.1:${process.env.E2E_PORT}`

export default defineConfig({
  testDir: './tests',
  // Один сервер и одно хранилище на прогон: тесты не мешают друг другу,
  // только если идут по одному и каждый берёт свои данные.
  workers: 1,
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  reporter: 'list',
  use: {
    baseURL,
    locale: 'ru-RU',
    // Пояс браузера не пояс владельца и не пояс сервера: время на страницах
    // от него не зависит (docs/product-rules.md, «Время и часовой пояс»).
    timezoneId: 'America/New_York',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `uv run --frozen --directory ../backend uvicorn tests.e2e_server:create_e2e_app --factory --host 127.0.0.1 --port ${process.env.E2E_PORT}`,
    url: `${baseURL}/api/event-types`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      FRONTEND_DIST: fileURLToPath(new URL('../frontend/dist', import.meta.url)),
      // Пояс процесса сервера тоже не пояс владельца.
      TZ: 'Asia/Tokyo',
      // Часы сервера застыли на опорном моменте: окно записи и прошедшие старты
      // одни и те же в любой день прогона.
      E2E_NOW,
    },
  },
})

function freePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = createServer()
    server.unref()
    server.on('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const address = server.address()
      server.close(() => {
        if (address === null || typeof address === 'string') {
          reject(new Error('Не удалось получить свободный порт'))
        } else {
          resolve(address.port)
        }
      })
    })
  })
}
