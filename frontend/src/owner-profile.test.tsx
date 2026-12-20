import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useOwnerProfile } from './owner-profile'
import { OwnerProfileProvider } from './OwnerProfileProvider'

// Страница, которой нужен профиль: показывает то, что ей отдаёт `useOwnerProfile`.
function ProfileProbe() {
  const profile = useOwnerProfile()
  switch (profile.status) {
    case 'loading':
      return <p>загрузка</p>
    case 'failed':
      return <p>профиль не загрузился</p>
    case 'loaded':
      return (
        <p>
          {profile.profile.name}, {profile.profile.timeZone}
        </p>
      )
  }
}

function renderProbe(respond: () => Response) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => respond()),
  )
  render(
    <OwnerProfileProvider>
      <ProfileProbe />
    </OwnerProfileProvider>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Профиль владельца для страниц', () => {
  it('даёт имя и пояс владельца из API', async () => {
    renderProbe(() => Response.json({ name: 'Дмитрий', timeZone: 'Europe/Moscow' }))

    expect(screen.getByText('загрузка')).toBeDefined()
    expect(await screen.findByText('Дмитрий, Europe/Moscow')).toBeDefined()
  })

  it.each([
    [
      'сервер ответил ошибкой',
      () =>
        Response.json({ code: 'internal_error', message: 'Внутренняя ошибка' }, { status: 500 }),
    ],
    [
      'сеть не ответила',
      () => {
        throw new TypeError('Failed to fetch')
      },
    ],
  ])('сообщает, что профиль не загрузился, если %s', async (_reason, respond) => {
    renderProbe(respond)

    expect(await screen.findByText('профиль не загрузился')).toBeDefined()
  })
})
