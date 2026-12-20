// Состояние, которое страница получает из одного запроса к API.
import { useCallback, useEffect, useEffectEvent, useState } from 'react'
import type { components } from './api/schema'

type ApiError = components['schemas']['ApiError']

/** Ответ `openapi-fetch`: тело успешного ответа или тело ошибки API. */
type ApiResult<T> = { data: T; error?: undefined } | { data?: undefined; error: ApiError }

/**
 * Запрос к API и состояние из его ответа.
 * `key` — что запрашивается (например, id из пути): запрос повторяется при его смене.
 * `failure` получает тело ошибки API, а при ошибке сети вызывается без аргумента.
 */
type ApiRequest<T, S> = {
  key: string
  initial: S
  request: () => Promise<ApiResult<T>>
  data: (data: T) => S
  failure: (error?: ApiError) => S
}

/**
 * Запрашивает `request` при монтировании, при смене `key` и по `reload` и отдаёт
 * состояние: `initial` до первого ответа, затем `data(тело)` или `failure(ошибка)`.
 * Новый запрос состояние не сбрасывает: до ответа на экране остаётся прежнее.
 * Ответ, пришедший после размонтирования или после нового запроса, не применяется.
 */
export function useApiRequest<T, S>({
  key,
  initial,
  request,
  data,
  failure,
}: ApiRequest<T, S>): { state: S; reload: () => void } {
  const [state, setState] = useState<S>(initial)
  const [version, setVersion] = useState(0)
  // Новые функции на каждый рендер: запрос повторяют только `key` и `reload`.
  const send = useEffectEvent(request)
  const onData = useEffectEvent(data)
  const onFailure = useEffectEvent(failure)

  useEffect(() => {
    let active = true
    send().then(
      (result) => {
        if (active) {
          setState(result.data === undefined ? onFailure(result.error) : onData(result.data))
        }
      },
      () => {
        if (active) {
          setState(onFailure())
        }
      },
    )
    return () => {
      active = false
    }
  }, [key, version])

  const reload = useCallback(() => setVersion((current) => current + 1), [])
  return { state, reload }
}
