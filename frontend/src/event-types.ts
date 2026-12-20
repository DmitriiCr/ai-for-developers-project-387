// Список типов встреч из `GET /api/event-types` в порядке создания: его читают и гость
// (Каталог типов встреч), и владелец (Типы встреч владельца).
// docs/product-rules.md, «Каталог типов встреч», «Типы встреч владельца».
import { api } from './api/client'
import type { components } from './api/schema'
import { useApiRequest } from './api-request'
import { failureText } from './error-text'

type EventType = components['schemas']['EventType']

export type EventTypesState =
  | { status: 'loading' }
  | { status: 'failed'; text: string }
  | { status: 'loaded'; eventTypes: EventType[] }

/**
 * Загружает список при открытии страницы. `reload` запрашивает его заново,
 * а до ответа на экране остаётся прежний список.
 */
export function useEventTypes(): { state: EventTypesState; reload: () => void } {
  return useApiRequest<EventType[], EventTypesState>({
    key: '',
    initial: { status: 'loading' },
    request: () => api.GET('/api/event-types'),
    data: (eventTypes) => ({ status: 'loaded', eventTypes }),
    failure: (error) => ({ status: 'failed', text: failureText(error) }),
  })
}
