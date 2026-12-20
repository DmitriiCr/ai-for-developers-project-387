import type { ReactNode } from 'react'
import { api } from './api/client'
import type { components } from './api/schema'
import { useApiRequest } from './api-request'
import { OwnerProfileContext, type OwnerProfileState } from './owner-profile'

type OwnerProfile = components['schemas']['OwnerProfile']

/** Запрашивает профиль владельца один раз и отдаёт его страницам через `useOwnerProfile`. */
export function OwnerProfileProvider({ children }: { children: ReactNode }) {
  const { state } = useApiRequest<OwnerProfile, OwnerProfileState>({
    key: '',
    initial: { status: 'loading' },
    request: () => api.GET('/api/profile'),
    data: (profile) => ({ status: 'loaded', profile }),
    // Любая ошибка и ошибка сети: страницы без профиля показывают общий текст.
    failure: () => ({ status: 'failed' }),
  })

  return <OwnerProfileContext value={state}>{children}</OwnerProfileContext>
}
