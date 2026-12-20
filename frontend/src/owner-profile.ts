// Профиль владельца: docs/product-rules.md, «Владелец и роли».
// `OwnerProfileProvider` стоит над всеми маршрутами и запрашивает профиль один раз
// при открытии приложения; страницы берут имя и пояс владельца из `useOwnerProfile`.
import { createContext, useContext } from 'react'
import type { components } from './api/schema'

type OwnerProfile = components['schemas']['OwnerProfile']

/**
 * Состояние профиля. `failed` — профиль не загрузился: Главная работает без имени,
 * а страница со временем вместо времени показывает общий текст об ошибке.
 */
export type OwnerProfileState =
  | { status: 'loading' }
  | { status: 'failed' }
  | { status: 'loaded'; profile: OwnerProfile }

export const OwnerProfileContext = createContext<OwnerProfileState | null>(null)

/** Профиль владельца, который загрузил `OwnerProfileProvider`. */
export function useOwnerProfile(): OwnerProfileState {
  const state = useContext(OwnerProfileContext)
  if (state === null) {
    throw new Error('useOwnerProfile вызван вне OwnerProfileProvider')
  }
  return state
}
