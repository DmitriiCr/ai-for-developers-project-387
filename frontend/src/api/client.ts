import createClient from 'openapi-fetch'
import type { paths } from './schema'

export const api = createClient<paths>({
  // Абсолютный адрес того же хоста: относительный URL не примет `Request` вне браузера.
  baseUrl: window.location.origin,
  // `fetch` берётся при каждом запросе, а не один раз при создании клиента:
  // так тесты подменяют сеть на границе `fetch`, не трогая клиент.
  fetch: (request) => globalThis.fetch(request),
})
