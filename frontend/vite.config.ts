import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // В разработке API отдаёт uvicorn на :8000, в Docker — тот же хост.
    proxy: { '/api': 'http://localhost:8000' },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test-setup.ts'],
    // Пояс процесса западнее UTC и не пояс владельца: тесты времени доказывают,
    // что результат не зависит от пояса браузера (docs/product-rules.md,
    // «Время и часовой пояс»). Задан здесь, а не в shell, чтобы работать и под Windows.
    env: { TZ: 'America/New_York' },
  },
})
