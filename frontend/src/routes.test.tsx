import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { components } from './api/schema'
import { routes } from './routes'

type EventType = components['schemas']['EventType']
type OwnerProfile = components['schemas']['OwnerProfile']
type BookingWindowDay = components['schemas']['BookingWindowDay']
type Slot = components['schemas']['Slot']
type Booking = components['schemas']['Booking']
type BookingRequest = components['schemas']['BookingRequest']

const PROFILE: OwnerProfile = { name: 'Дмитрий', timeZone: 'Europe/Moscow' }

// Окно записи на опорный момент: с четверга 2026-12-10 по среду 2026-12-23,
// в субботу и воскресенье свободных стартов нет.
const WINDOW_DAYS: BookingWindowDay[] = Array.from({ length: 14 }, (_, index) => {
  const date = `2026-12-${10 + index}`
  return {
    date,
    hasFreeSlots: !['2026-12-12', '2026-12-13', '2026-12-19', '2026-12-20'].includes(date),
  }
})

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(<RouterProvider router={router} />)
  return router
}

// Сеть подменяется только на границе `fetch`: клиент API и страницы настоящие.
// Ответ — функция пути и самого запроса; неизвестный путь роняет тест.
function stubApi(respond: (path: string, request: Request) => Response | Promise<Response>) {
  const fetchMock = vi.fn(async (request: Request) =>
    respond(new URL(request.url).pathname, request),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

// Ответы API по умолчанию: профиль владельца, список типов встреч, тип встречи по id
// из того же списка, дни окна записи `days` и слоты дня `slots(date)` любого типа
// из списка (типа нет в списке — 404 `not_found`, как у сервера), предстоящие встречи
// `bookings`. Для слотов нужен сам запрос: день приходит параметром `date`.
function apiResponses({
  eventTypes = [],
  profile = () => Response.json(PROFILE),
  days = WINDOW_DAYS,
  slots = () => [],
  bookings = [],
}: {
  eventTypes?: EventType[]
  profile?: () => Response
  days?: BookingWindowDay[]
  slots?: (date: string) => Slot[]
  bookings?: Booking[]
} = {}) {
  return (path: string, request?: Request) => {
    switch (path) {
      case '/api/profile':
        return profile()
      case '/api/event-types':
        return Response.json(eventTypes)
      case '/api/owner/bookings':
        return Response.json(bookings)
    }
    const match = EVENT_TYPE_PATH.exec(path)
    if (match !== null) {
      const [, eventTypeId, resource] = match
      const eventType = eventTypes.find(({ id }) => id === decodeURIComponent(eventTypeId))
      if (eventType === undefined) {
        return Response.json({ code: 'not_found', message: 'Типа встречи нет' }, { status: 404 })
      }
      switch (resource) {
        case undefined:
          return Response.json(eventType)
        case 'days':
          return Response.json(days)
        case 'slots':
          return Response.json(slots(dateParam(request)))
      }
    }
    throw new Error(`Неожиданный запрос ${path}`)
  }
}

const EVENT_TYPE_PATH = /^\/api\/event-types\/([^/]+)(?:\/(days|slots))?$/

function dateParam(request: Request | undefined): string {
  const date = request === undefined ? null : new URL(request.url).searchParams.get('date')
  if (date === null) {
    throw new Error('Запрос слотов без параметра date')
  }
  return date
}

// Даёт обработать ответы, которые уже пришли: для проверок, что на экране чего-то нет.
async function settleRequests() {
  await act(() => new Promise((resolve) => setTimeout(resolve, 0)))
}

function requestsTo(fetchMock: ReturnType<typeof stubApi>, path: string) {
  return fetchMock.mock.calls.filter(([request]) => new URL(request.url).pathname === path)
}

beforeEach(() => {
  stubApi(apiResponses())
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Главная', () => {
  it('объясняет сервис и ведёт в каталог типов встреч', () => {
    renderAt('/')

    expect(screen.getByRole('heading', { level: 1, name: 'Календарь звонков' })).toBeDefined()
    expect(screen.getByText(/без регистрации/)).toBeDefined()
    expect(screen.getByRole('link', { name: 'Записаться' }).getAttribute('href')).toBe('/book')
  })

  it('по ссылке «Записаться» открывает каталог, а «На главную» возвращает обратно', async () => {
    const user = userEvent.setup()
    renderAt('/')

    await user.click(screen.getByRole('link', { name: 'Записаться' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Каталог типов встреч' })).toBeDefined()
    expect(await screen.findByText('Владелец пока не добавил типы встреч')).toBeDefined()

    await user.click(screen.getByRole('link', { name: 'На главную' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Календарь звонков' })).toBeDefined()
  })
})

describe('Шапка гостя', () => {
  it('показывает имя владельца на Главной и в каталоге, а профиль запрашивается один раз', async () => {
    const fetchMock = stubApi(apiResponses())
    const user = userEvent.setup()
    renderAt('/')

    expect(await screen.findByText('Дмитрий · запись на звонок')).toBeDefined()

    await user.click(screen.getByRole('link', { name: 'Записаться' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Каталог типов встреч' })).toBeDefined()
    expect(screen.getByText('Дмитрий · запись на звонок')).toBeDefined()
    expect(requestsTo(fetchMock, '/api/profile')).toHaveLength(1)
  })
})

describe('Главная без профиля', () => {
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
  ])('работает без имени и без сообщения об ошибке, если %s', async (_reason, profile) => {
    const fetchMock = stubApi(apiResponses({ profile }))
    renderAt('/')

    // Текст и переход в каталог видны сразу, не дожидаясь профиля.
    expect(screen.getByRole('heading', { level: 1, name: 'Календарь звонков' })).toBeDefined()
    expect(screen.getByRole('link', { name: 'Записаться' }).getAttribute('href')).toBe('/book')

    await waitFor(() => expect(requestsTo(fetchMock, '/api/profile')).toHaveLength(1))
    await settleRequests()

    expect(screen.getByRole('heading', { level: 1, name: 'Календарь звонков' })).toBeDefined()
    expect(screen.getByRole('link', { name: 'Записаться' })).toBeDefined()
    expect(screen.queryByText(/Дмитрий/)).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.queryByText('Что-то пошло не так. Попробуйте ещё раз')).toBeNull()
  })
})

describe('Каталог типов встреч', () => {
  it('открывается по прямой ссылке /book', () => {
    renderAt('/book')

    expect(screen.getByRole('heading', { level: 1, name: 'Каталог типов встреч' })).toBeDefined()
    expect(screen.getByRole('link', { name: 'На главную' }).getAttribute('href')).toBe('/')
  })

  it('показывает название, описание и длительность каждого типа встречи', async () => {
    const fetchMock = stubApi(
      apiResponses({
        eventTypes: [
          {
            id: 'consultation',
            title: 'Консультация',
            description: 'Разберём ваш вопрос',
            durationMinutes: 30,
          },
          { id: 'review', title: 'Разбор проекта', description: '', durationMinutes: 60 },
        ],
      }),
    )
    renderAt('/book')

    const consultation = await screen.findByRole('link', { name: 'Консультация' })
    expect(consultation.getAttribute('href')).toBe('/book/consultation')
    expect(screen.getByText('Разберём ваш вопрос')).toBeDefined()
    expect(screen.getByText('30 минут')).toBeDefined()
    expect(screen.getByRole('link', { name: 'Разбор проекта' }).getAttribute('href')).toBe(
      '/book/review',
    )
    expect(screen.getByText('60 минут')).toBeDefined()
    expect(screen.queryByText('Владелец пока не добавил типы встреч')).toBeNull()
    expect(requestsTo(fetchMock, '/api/event-types')).toHaveLength(1)
  })

  it('без типов встреч говорит, что владелец их ещё не добавил', async () => {
    renderAt('/book')

    expect(await screen.findByText('Владелец пока не добавил типы встреч')).toBeDefined()
  })

  it('при ошибке загрузки показывает общий текст об ошибке', async () => {
    stubApi(() =>
      Response.json({ code: 'internal_error', message: 'Внутренняя ошибка' }, { status: 500 }),
    )
    renderAt('/book')

    expect(await screen.findByText('Что-то пошло не так. Попробуйте ещё раз')).toBeDefined()
    expect(screen.queryByText('Владелец пока не добавил типы встреч')).toBeNull()
  })

  it('при ошибке с кодом, которого нет в контракте, показывает общий текст', async () => {
    stubApi(() => Response.json({ code: 'brand_new_code', message: 'Новый код' }, { status: 503 }))
    renderAt('/book')

    expect(await screen.findByText('Что-то пошло не так. Попробуйте ещё раз')).toBeDefined()
  })

  it('при ответе-ошибке не в формате API показывает общий текст', async () => {
    stubApi(() => new Response('<html>Bad Gateway</html>', { status: 502 }))
    renderAt('/book')

    expect(await screen.findByText('Что-то пошло не так. Попробуйте ещё раз')).toBeDefined()
  })

  it('при сетевом сбое показывает общий текст об ошибке', async () => {
    stubApi(() => {
      throw new TypeError('Failed to fetch')
    })
    renderAt('/book')

    expect(await screen.findByText('Что-то пошло не так. Попробуйте ещё раз')).toBeDefined()
  })
})

describe('Страница типа встречи', () => {
  const CONSULTATION: EventType = {
    id: 'consultation',
    title: 'Консультация',
    description: 'Разберём ваш вопрос',
    durationMinutes: 30,
  }
  const REVIEW: EventType = {
    id: 'review',
    title: 'Разбор проекта',
    description: 'Посмотрим код',
    durationMinutes: 60,
  }

  it('открывается из каталога по выбранному типу встречи', async () => {
    const fetchMock = stubApi(apiResponses({ eventTypes: [CONSULTATION, REVIEW] }))
    const user = userEvent.setup()
    renderAt('/book')

    await user.click(await screen.findByRole('link', { name: 'Разбор проекта' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Разбор проекта' })).toBeDefined()
    expect(screen.getByText('Посмотрим код')).toBeDefined()
    expect(screen.getByText('60 минут')).toBeDefined()
    expect(screen.queryByText('Консультация')).toBeNull()
    expect(requestsTo(fetchMock, '/api/event-types/review')).toHaveLength(1)
  })

  it('открывается по прямой ссылке с шапкой гостя', async () => {
    stubApi(apiResponses({ eventTypes: [CONSULTATION, REVIEW] }))
    renderAt('/book/consultation')

    expect(await screen.findByRole('heading', { level: 1, name: 'Консультация' })).toBeDefined()
    expect(screen.getByText('Разберём ваш вопрос')).toBeDefined()
    expect(screen.getByText('30 минут')).toBeDefined()
    expect(await screen.findByText('Дмитрий · запись на звонок')).toBeDefined()
    expect(screen.getByRole('link', { name: 'Для владельца' })).toBeDefined()
  })

  it('для неизвестного типа встречи говорит, что его нет, и ведёт в каталог', async () => {
    stubApi(apiResponses({ eventTypes: [CONSULTATION] }))
    const user = userEvent.setup()
    renderAt('/book/short-call')

    expect(await screen.findByText('Такого типа встречи нет')).toBeDefined()
    expect(screen.queryByText('Что-то пошло не так. Попробуйте ещё раз')).toBeNull()

    await user.click(screen.getByRole('link', { name: 'В каталог типов встреч' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Каталог типов встреч' })).toBeDefined()
    expect(await screen.findByRole('link', { name: 'Консультация' })).toBeDefined()
  })

  it('для идентификатора не по формату говорит, что такого типа встречи нет', async () => {
    const responses = apiResponses()
    stubApi((path) =>
      path === '/api/event-types/Consultation'
        ? Response.json(
            {
              code: 'validation_error',
              message: 'Запрос не соответствует схеме',
              fields: [{ field: 'eventTypeId', message: 'Не проходит схему: pattern' }],
            },
            { status: 422 },
          )
        : responses(path),
    )
    renderAt('/book/Consultation')

    expect(await screen.findByText('Такого типа встречи нет')).toBeDefined()
    expect(screen.getByRole('link', { name: 'В каталог типов встреч' }).getAttribute('href')).toBe(
      '/book',
    )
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
  ])('показывает общий текст об ошибке, если %s', async (_reason, eventType) => {
    const responses = apiResponses()
    stubApi((path) => (path === '/api/event-types/consultation' ? eventType() : responses(path)))
    renderAt('/book/consultation')

    expect(await screen.findByText('Что-то пошло не так. Попробуйте ещё раз')).toBeDefined()
    expect(screen.queryByText('Такого типа встречи нет')).toBeNull()
  })
})

describe('Календарь на Странице типа встречи', () => {
  const CONSULTATION: EventType = {
    id: 'consultation',
    title: 'Консультация',
    description: '',
    durationMinutes: 60,
  }

  function calendar() {
    return screen.findByRole('list', { name: 'Дни окна записи' })
  }

  function day(name: string) {
    return screen.getByRole('button', { name })
  }

  function pressedDays() {
    return screen.queryAllByRole('button', { pressed: true }).map((button) => button.textContent)
  }

  it('показывает 14 дней окна из API, дни без свободных слотов неактивны', async () => {
    // В пятницу свободных слотов нет: рабочий день выглядит так же, как выходной.
    const days = WINDOW_DAYS.map((windowDay) =>
      windowDay.date === '2026-12-11' ? { ...windowDay, hasFreeSlots: false } : windowDay,
    )
    const fetchMock = stubApi(apiResponses({ eventTypes: [CONSULTATION], days }))
    renderAt('/book/consultation')

    const buttons = within(await calendar()).getAllByRole('button')
    expect(buttons).toHaveLength(14)
    expect(buttons[0].textContent).toBe('четверг, 10 декабря')
    expect(buttons[13].textContent).toBe('среда, 23 декабря')
    expect(
      buttons.filter((button) => button.hasAttribute('disabled')).map((b) => b.textContent),
    ).toEqual([
      'пятница, 11 декабря',
      'суббота, 12 декабря',
      'воскресенье, 13 декабря',
      'суббота, 19 декабря',
      'воскресенье, 20 декабря',
    ])
    expect(pressedDays()).toEqual([])
    expect(requestsTo(fetchMock, '/api/event-types/consultation/days')).toHaveLength(1)
  })

  it('выбор дня пишет его в адрес и отмечает день выбранным', async () => {
    stubApi(apiResponses({ eventTypes: [CONSULTATION] }))
    const user = userEvent.setup()
    const router = renderAt('/book/consultation')
    await calendar()

    await user.click(day('понедельник, 14 декабря'))

    expect(router.state.location.pathname).toBe('/book/consultation')
    expect(router.state.location.search).toBe('?date=2026-12-14')
    expect(pressedDays()).toEqual(['понедельник, 14 декабря'])
  })

  it('неактивный день не выбирается', async () => {
    stubApi(apiResponses({ eventTypes: [CONSULTATION] }))
    const user = userEvent.setup()
    const router = renderAt('/book/consultation?date=2026-12-14')
    await calendar()

    await user.click(day('суббота, 12 декабря'))

    expect(router.state.location.search).toBe('?date=2026-12-14')
    expect(pressedDays()).toEqual(['понедельник, 14 декабря'])
  })

  it.each([
    ['со свободными слотами', '2026-12-15', 'вторник, 15 декабря'],
    // Например, слоты разобрали после того, как гость скопировал ссылку.
    ['без свободных слотов', '2026-12-12', 'суббота, 12 декабря'],
  ])('день окна из адреса %s открывается выбранным', async (_reason, date, label) => {
    stubApi(apiResponses({ eventTypes: [CONSULTATION] }))
    renderAt(`/book/consultation?date=${date}`)
    await calendar()

    expect(pressedDays()).toEqual([label])
  })

  it.each([
    ['прошедший', '2026-12-09'],
    ['за краем окна', '2026-12-24'],
    ['не дата', 'tomorrow'],
  ])('день из адреса вне окна (%s) не выбран и не даёт ошибки', async (_reason, date) => {
    stubApi(apiResponses({ eventTypes: [CONSULTATION] }))
    renderAt(`/book/consultation?date=${date}`)

    expect(within(await calendar()).getAllByRole('button')).toHaveLength(14)
    expect(pressedDays()).toEqual([])
    expect(screen.queryByRole('alert')).toBeNull()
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
  ])('показывает общий текст об ошибке, если дни не загрузились: %s', async (_reason, days) => {
    const responses = apiResponses({ eventTypes: [CONSULTATION] })
    stubApi((path) => (path === '/api/event-types/consultation/days' ? days() : responses(path)))
    renderAt('/book/consultation')

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Что-то пошло не так. Попробуйте ещё раз',
    )
    expect(screen.getByRole('heading', { level: 1, name: 'Консультация' })).toBeDefined()
    expect(screen.queryByRole('list', { name: 'Дни окна записи' })).toBeNull()
  })
})

describe('Слоты выбранного дня', () => {
  const CONSULTATION: EventType = {
    id: 'consultation',
    title: 'Консультация',
    description: '',
    durationMinutes: 60,
  }

  // Старты понедельника 2026-12-14 в UTC: 09:00, 09:15 и 17:00 по Москве.
  const MONDAY_SLOTS: Slot[] = [
    { start: '2026-12-14T06:00:00Z' },
    { start: '2026-12-14T06:15:00Z' },
    { start: '2026-12-14T14:00:00Z' },
  ]

  function slotsOf(date: string): Slot[] {
    return date === '2026-12-14' ? MONDAY_SLOTS : []
  }

  function slotTimes() {
    return within(screen.getByRole('list', { name: 'Свободное время' }))
      .getAllByRole('listitem')
      .map((item) => item.textContent)
  }

  function slotRequests(fetchMock: ReturnType<typeof stubApi>) {
    return requestsTo(fetchMock, '/api/event-types/consultation/slots').map(([request]) =>
      new URL(request.url).searchParams.get('date'),
    )
  }

  it('после выбора дня показывает его старты по поясу владельца с подписью пояса', async () => {
    const fetchMock = stubApi(apiResponses({ eventTypes: [CONSULTATION], slots: slotsOf }))
    const user = userEvent.setup()
    renderAt('/book/consultation')

    await user.click(await screen.findByRole('button', { name: 'понедельник, 14 декабря' }))

    expect(await screen.findByRole('list', { name: 'Свободное время' })).toBeDefined()
    expect(slotTimes()).toEqual(['09:00', '09:15', '17:00'])
    expect(
      screen.getByText('Время по поясу владельца: Москва, стандартное время (GMT+3)'),
    ).toBeDefined()
    expect(slotRequests(fetchMock)).toEqual(['2026-12-14'])
  })

  it('без выбранного дня слоты не запрашивает', async () => {
    const fetchMock = stubApi(apiResponses({ eventTypes: [CONSULTATION], slots: slotsOf }))
    renderAt('/book/consultation')
    await screen.findByRole('list', { name: 'Дни окна записи' })
    await settleRequests()

    expect(slotRequests(fetchMock)).toEqual([])
    expect(screen.queryByRole('list', { name: 'Свободное время' })).toBeNull()
  })

  it('при выборе другого дня показывает его слоты', async () => {
    const slots = (date: string): Slot[] =>
      date === '2026-12-15' ? [{ start: '2026-12-15T12:30:00Z' }] : slotsOf(date)
    stubApi(apiResponses({ eventTypes: [CONSULTATION], slots }))
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')
    await screen.findByRole('list', { name: 'Свободное время' })

    await user.click(screen.getByRole('button', { name: 'вторник, 15 декабря' }))

    await waitFor(() => expect(slotTimes()).toEqual(['15:30']))
  })

  it('для дня без свободных стартов предлагает выбрать другой день', async () => {
    stubApi(apiResponses({ eventTypes: [CONSULTATION], slots: slotsOf }))
    renderAt('/book/consultation?date=2026-12-12')

    expect(await screen.findByText('На этот день свободного времени нет')).toBeDefined()
    expect(screen.getByText('Выберите другой день в календаре')).toBeDefined()
    expect(screen.queryByRole('list', { name: 'Свободное время' })).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('если день вышел из окна, заново запрашивает дни и снимает выбор дня', async () => {
    // Пока страница была открыта, наступила полночь по поясу владельца:
    // окно сдвинулось на день вперёд, и 2026-12-10 из него вышел.
    const shiftedDays: BookingWindowDay[] = Array.from({ length: 14 }, (_, index) => ({
      date: `2026-12-${11 + index}`,
      hasFreeSlots: true,
    }))
    let daysAnswered = 0
    const responses = apiResponses({ eventTypes: [CONSULTATION] })
    const fetchMock = stubApi((path, request) => {
      switch (path) {
        case '/api/event-types/consultation/days':
          daysAnswered += 1
          return Response.json(daysAnswered === 1 ? WINDOW_DAYS : shiftedDays)
        case '/api/event-types/consultation/slots':
          return Response.json(
            { code: 'outside_booking_window', message: 'День вне окна записи' },
            { status: 422 },
          )
      }
      return responses(path, request)
    })
    const router = renderAt('/book/consultation?date=2026-12-10')

    await waitFor(() =>
      expect(screen.getAllByRole('button', { name: /декабря/ })[0].textContent).toBe(
        'пятница, 11 декабря',
      ),
    )
    expect(requestsTo(fetchMock, '/api/event-types/consultation/days')).toHaveLength(2)
    expect(router.state.location.search).toBe('')
    expect(screen.queryAllByRole('button', { pressed: true })).toEqual([])
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.queryByText('На этот день свободного времени нет')).toBeNull()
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
  ])('показывает общий текст об ошибке, если слоты не загрузились: %s', async (_reason, slots) => {
    const responses = apiResponses({ eventTypes: [CONSULTATION] })
    stubApi((path, request) =>
      path === '/api/event-types/consultation/slots' ? slots() : responses(path, request),
    )
    const router = renderAt('/book/consultation?date=2026-12-14')

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Что-то пошло не так. Попробуйте ещё раз',
    )
    expect(router.state.location.search).toBe('?date=2026-12-14')
  })

  it('без профиля владельца время не показывает, а показывает общий текст об ошибке', async () => {
    stubApi(
      apiResponses({
        eventTypes: [CONSULTATION],
        slots: slotsOf,
        profile: () =>
          Response.json({ code: 'internal_error', message: 'Внутренняя ошибка' }, { status: 500 }),
      }),
    )
    renderAt('/book/consultation?date=2026-12-14')

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Что-то пошло не так. Попробуйте ещё раз',
    )
    await settleRequests()
    expect(screen.queryByRole('list', { name: 'Свободное время' })).toBeNull()
    expect(screen.queryByText('09:00')).toBeNull()
    expect(screen.queryByText(/Москва/)).toBeNull()
  })
})

describe('Запись на слот', () => {
  const CONSULTATION: EventType = {
    id: 'consultation',
    title: 'Консультация',
    description: '',
    durationMinutes: 60,
  }

  // Понедельник 2026-12-14: 09:00 и 10:00 по Москве.
  const MONDAY_SLOTS: Slot[] = [
    { start: '2026-12-14T06:00:00Z' },
    { start: '2026-12-14T07:00:00Z' },
  ]

  const BOOKED: Booking = {
    id: '6f1c2b7e-0d3a-4a51-9a8e-3c1f2d4b5a60',
    eventTypeId: 'consultation',
    start: '2026-12-14T07:00:00Z',
    end: '2026-12-14T08:00:00Z',
    guestName: 'Анна',
    guestEmail: 'anna@example.com',
  }

  // Ответы API для страницы консультации; POST /api/bookings отвечает `book`,
  // слоты понедельника — `mondaySlots` на момент запроса.
  function bookingApi(
    book: (body: BookingRequest) => Response,
    mondaySlots: () => Slot[] = () => MONDAY_SLOTS,
  ) {
    const responses = apiResponses({
      eventTypes: [CONSULTATION],
      slots: (date) => (date === '2026-12-14' ? mondaySlots() : []),
    })
    const bodies: BookingRequest[] = []
    const fetchMock = stubApi(async (path, request) => {
      if (path === '/api/bookings' && request.method === 'POST') {
        const body = (await request.json()) as BookingRequest
        bodies.push(body)
        return book(body)
      }
      return responses(path, request)
    })
    return { fetchMock, bodies }
  }

  async function chooseSlotAndFill(
    user: ReturnType<typeof userEvent.setup>,
    { name, email, topic }: { name: string; email: string; topic?: string },
  ) {
    await user.click(await screen.findByRole('button', { name: '10:00' }))
    await user.type(screen.getByRole('textbox', { name: 'Имя' }), name)
    await user.type(screen.getByRole('textbox', { name: 'Email' }), email)
    if (topic !== undefined) {
      await user.type(screen.getByRole('textbox', { name: 'О чём хотите поговорить?' }), topic)
    }
  }

  it('выбор старта открывает форму имени, email и необязательной темы с выбранным временем', async () => {
    bookingApi(() => Response.json(BOOKED, { status: 201 }))
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await user.click(await screen.findByRole('button', { name: '10:00' }))

    expect(screen.getByRole('button', { name: '10:00', pressed: true })).toBeDefined()
    const form = screen.getByRole('form', { name: 'Запись на звонок' })
    expect(
      within(form).getByText('понедельник, 14 декабря, 10:00, Москва, стандартное время (GMT+3)'),
    ).toBeDefined()
    expect(within(form).getByRole('textbox', { name: 'Имя' })).toBeDefined()
    expect(within(form).getByRole('textbox', { name: 'Email' })).toBeDefined()
    const topic = within(form).getByRole('textbox', { name: 'О чём хотите поговорить?' })
    expect(topic.tagName).toBe('TEXTAREA')
    expect(topic.hasAttribute('required')).toBe(false)
    expect(topic.hasAttribute('maxlength')).toBe(false)
  })

  it('отправляет тему с обрезанными краями, сохраняя переносы строк и внутренние пробелы', async () => {
    const { bodies } = bookingApi((body) => Response.json({ ...BOOKED, ...body }, { status: 201 }))
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, {
      name: 'Анна',
      email: 'anna@example.com',
      topic: '  Первый вопрос{Enter}  второй  вопрос  ',
    })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    await screen.findByRole('region', { name: 'Вы записаны' })
    expect(bodies).toEqual([
      {
        eventTypeId: 'consultation',
        start: '2026-12-14T07:00:00Z',
        guestName: 'Анна',
        guestEmail: 'anna@example.com',
        topic: 'Первый вопрос\n  второй  вопрос',
      },
    ])
  })

  it.each([
    ['пустое поле', undefined],
    ['строка из пробелов и переносов', '  {Enter}  '],
  ])('не отправляет ключ topic в теле, если %s', async (_case, topic) => {
    const { bodies } = bookingApi(() => Response.json(BOOKED, { status: 201 }))
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, { name: 'Анна', email: 'anna@example.com', topic })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    await screen.findByRole('region', { name: 'Вы записаны' })
    expect(bodies).toEqual([
      {
        eventTypeId: 'consultation',
        start: '2026-12-14T07:00:00Z',
        guestName: 'Анна',
        guestEmail: 'anna@example.com',
      },
    ])
    expect(bodies[0]).not.toHaveProperty('topic')
  })

  it('после записи показывает подтверждение с данными из ответа и ссылкой в каталог', async () => {
    // Подтверждение берёт данные из ответа сервера, а не из формы.
    const { bodies } = bookingApi(() =>
      Response.json({ ...BOOKED, guestName: 'Анна К.' }, { status: 201 }),
    )
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, { name: 'Анна', email: 'anna@example.com' })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    const confirmation = await screen.findByRole('region', { name: 'Вы записаны' })
    expect(bodies).toEqual([
      {
        eventTypeId: 'consultation',
        start: '2026-12-14T07:00:00Z',
        guestName: 'Анна',
        guestEmail: 'anna@example.com',
      },
    ])
    expect(within(confirmation).getByText('Консультация')).toBeDefined()
    expect(within(confirmation).getByText('понедельник, 14 декабря')).toBeDefined()
    expect(
      within(confirmation).getByText('10:00–11:00, Москва, стандартное время (GMT+3)'),
    ).toBeDefined()
    expect(within(confirmation).getByText('Анна К.')).toBeDefined()
    expect(within(confirmation).getByText('anna@example.com')).toBeDefined()
    expect(screen.getByRole('link', { name: 'В каталог типов встреч' }).getAttribute('href')).toBe(
      '/book',
    )
    expect(screen.queryByRole('list', { name: 'Дни окна записи' })).toBeNull()
    expect(screen.queryByRole('form', { name: 'Запись на звонок' })).toBeNull()
  })

  it('показывает «Тема» из ответа сервера, даже если в форме был другой текст', async () => {
    const serverTopic = 'Первый вопрос\n  второй  вопрос'
    bookingApi(() => Response.json({ ...BOOKED, topic: serverTopic }, { status: 201 }))
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, {
      name: 'Анна',
      email: 'anna@example.com',
      topic: '  Другой текст из формы  ',
    })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    const confirmation = await screen.findByRole('region', { name: 'Вы записаны' })
    const term = within(confirmation).getByText('Тема')
    expect(term.tagName).toBe('DT')
    const value = term.nextElementSibling as HTMLElement
    expect(value.tagName).toBe('DD')
    expect(value.textContent).toBe(serverTopic)
    expect(value.style.whiteSpace).toBe('pre-wrap')
  })

  it.each([
    ['отсутствует', undefined],
    ['пустой', ''],
  ])('если topic в ответе %s, строки «Тема» и пустого значения нет', async (_case, topic) => {
    const booking = topic === undefined ? BOOKED : { ...BOOKED, topic }
    bookingApi(() => Response.json(booking, { status: 201 }))
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, { name: 'Анна', email: 'anna@example.com' })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    const confirmation = await screen.findByRole('region', { name: 'Вы записаны' })
    expect(within(confirmation).queryByText('Тема')).toBeNull()
    expect(within(confirmation).queryByText('—')).toBeNull()
    expect(
      within(confirmation)
        .getAllByRole('term')
        .map((term) => term.textContent),
    ).toEqual(['Тип встречи', 'День', 'Время', 'Имя', 'Email'])
    expect(
      within(confirmation)
        .getAllByRole('definition')
        .every((value) => value.textContent !== ''),
    ).toBe(true)
  })

  it.each(['outside_booking_window', 'start_in_past', 'start_off_grid', 'outside_working_hours'])(
    'при отказе по правилу %s просит выбрать другое время и заново запрашивает дни и слоты',
    async (code) => {
      const { fetchMock } = bookingApi(() =>
        Response.json({ code, message: 'Старт недоступен' }, { status: 422 }),
      )
      const user = userEvent.setup()
      const router = renderAt('/book/consultation?date=2026-12-14')

      await chooseSlotAndFill(user, { name: 'Анна', email: 'anna@example.com' })
      await user.click(screen.getByRole('button', { name: 'Записаться' }))

      expect((await screen.findByRole('alert')).textContent).toBe(
        'Это время уже недоступно, выберите другое',
      )
      await waitFor(() =>
        expect(requestsTo(fetchMock, '/api/event-types/consultation/slots')).toHaveLength(2),
      )
      expect(requestsTo(fetchMock, '/api/event-types/consultation/days')).toHaveLength(2)
      expect(await screen.findByRole('list', { name: 'Свободное время' })).toBeDefined()
      expect(screen.queryByRole('form', { name: 'Запись на звонок' })).toBeNull()
      expect(router.state.location.search).toBe('?date=2026-12-14')
    },
  )

  // Слот заняли, пока гость заполнял форму: после 409 сервер его больше не отдаёт.
  function slotTakenApi(left: Slot[]) {
    let taken = false
    return bookingApi(
      () => {
        taken = true
        return Response.json({ code: 'slot_taken', message: 'Слот занят' }, { status: 409 })
      },
      () => (taken ? left : MONDAY_SLOTS),
    )
  }

  it('при 409 говорит «Это время уже занято» и заново запрашивает слоты того же дня', async () => {
    const { fetchMock } = slotTakenApi([MONDAY_SLOTS[0]])
    const user = userEvent.setup()
    const router = renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, { name: 'Анна', email: 'anna@example.com' })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    expect((await screen.findByRole('alert')).textContent).toBe('Это время уже занято')
    await waitFor(() => expect(screen.queryByRole('button', { name: '10:00' })).toBeNull())
    const slots = await screen.findByRole('list', { name: 'Свободное время' })
    expect(
      within(slots)
        .getAllByRole('button')
        .map((slot) => slot.textContent),
    ).toEqual(['09:00'])
    expect(requestsTo(fetchMock, '/api/event-types/consultation/slots')).toHaveLength(2)
    expect(screen.queryByRole('form', { name: 'Запись на звонок' })).toBeNull()
    expect(
      screen.getByRole('button', { name: 'понедельник, 14 декабря', pressed: true }),
    ).toBeDefined()
    expect(router.state.location.search).toBe('?date=2026-12-14')
  })

  it('при 409 без оставшихся слотов показывает текст пустого дня', async () => {
    slotTakenApi([])
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, { name: 'Анна', email: 'anna@example.com' })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    expect(await screen.findByText('На этот день свободного времени нет')).toBeDefined()
    expect(screen.getByRole('alert').textContent).toBe('Это время уже занято')
    expect(screen.queryByRole('list', { name: 'Свободное время' })).toBeNull()
  })

  it('при validation_error показывает тексты у полей имени и email и сохраняет ввод', async () => {
    bookingApi(() =>
      Response.json(
        {
          code: 'validation_error',
          message: 'Не проходит схему',
          fields: [
            { field: 'guestName', message: 'Не проходит схему: пробелы' },
            { field: 'guestEmail', message: 'Не проходит схему: шаблон' },
          ],
        },
        { status: 422 },
      ),
    )
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, { name: '   ', email: 'anna@example' })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    const name = await screen.findByRole('textbox', { name: 'Имя', description: 'Введите имя' })
    const email = screen.getByRole('textbox', {
      name: 'Email',
      description: 'Введите email в формате name@example.com',
    })
    expect((name as HTMLInputElement).value).toBe('   ')
    expect((email as HTMLInputElement).value).toBe('anna@example')
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('при validation_error у поля topic показывает текст у поля, сохраняет ввод и не показывает alert', async () => {
    bookingApi(() =>
      Response.json(
        {
          code: 'validation_error',
          message: 'Не проходит схему',
          fields: [{ field: 'topic', message: 'Не проходит схему: max_length' }],
        },
        { status: 422 },
      ),
    )
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, {
      name: 'Анна',
      email: 'anna@example.com',
      topic: 'Первая строка{Enter}Вторая строка',
    })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    const topic = await screen.findByRole('textbox', {
      name: 'О чём хотите поговорить?',
      description: 'Тема разговора — не длиннее 500 символов',
    })
    expect((topic as HTMLTextAreaElement).value).toBe('Первая строка\nВторая строка')
    expect((screen.getByRole('textbox', { name: 'Имя' }) as HTMLInputElement).value).toBe('Анна')
    expect((screen.getByRole('textbox', { name: 'Email' }) as HTMLInputElement).value).toBe(
      'anna@example.com',
    )
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it.each([
    [
      'неизвестный код',
      () => Response.json({ code: 'teapot', message: 'Неизвестно' }, { status: 418 }),
    ],
    [
      'сеть не ответила',
      () => {
        throw new TypeError('Failed to fetch')
      },
    ],
  ])('показывает общий текст у формы: %s', async (_reason, book) => {
    bookingApi(book)
    const user = userEvent.setup()
    renderAt('/book/consultation?date=2026-12-14')

    await chooseSlotAndFill(user, {
      name: 'Анна',
      email: 'anna@example.com',
      topic: 'Вопрос{Enter}вторая строка',
    })
    await user.click(screen.getByRole('button', { name: 'Записаться' }))

    const form = screen.getByRole('form', { name: 'Запись на звонок' })
    expect((await within(form).findByRole('alert')).textContent).toBe(
      'Что-то пошло не так. Попробуйте ещё раз',
    )
    expect((screen.getByRole('textbox', { name: 'Имя' }) as HTMLInputElement).value).toBe('Анна')
    expect((screen.getByRole('textbox', { name: 'Email' }) as HTMLInputElement).value).toBe(
      'anna@example.com',
    )
    expect(
      (screen.getByRole('textbox', { name: 'О чём хотите поговорить?' }) as HTMLTextAreaElement)
        .value,
    ).toBe('Вопрос\nвторая строка')
  })
})

describe('Навигация между гостем и Разделом владельца', () => {
  it('в шапке гостя есть ссылка «Для владельца» на /owner', () => {
    renderAt('/')

    expect(screen.getByRole('link', { name: 'Для владельца' }).getAttribute('href')).toBe('/owner')
  })

  it('/owner открывает Предстоящие встречи', async () => {
    const router = createMemoryRouter(routes, { initialEntries: ['/owner'] })
    render(<RouterProvider router={router} />)

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Предстоящие встречи' }),
    ).toBeDefined()
    expect(router.state.location.pathname).toBe('/owner/bookings')
  })

  it('в шапке Раздела владельца вкладки и ссылка «К записи», а шапки гостя нет', async () => {
    const user = userEvent.setup()
    renderAt('/')

    await user.click(screen.getByRole('link', { name: 'Для владельца' }))

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Предстоящие встречи' }),
    ).toBeDefined()
    expect(screen.getByRole('link', { name: 'Предстоящие встречи' }).getAttribute('href')).toBe(
      '/owner/bookings',
    )
    expect(screen.getByRole('link', { name: 'К записи' }).getAttribute('href')).toBe('/')
    expect(screen.queryByRole('link', { name: 'Для владельца' })).toBeNull()

    await user.click(screen.getByRole('link', { name: 'Типы встреч' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Типы встреч владельца' })).toBeDefined()

    await user.click(screen.getByRole('link', { name: 'К записи' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Календарь звонков' })).toBeDefined()
  })
})

describe('Предстоящие встречи', () => {
  const CONSULTATION: EventType = {
    id: 'consultation',
    title: 'Консультация',
    description: '',
    durationMinutes: 60,
  }
  const SHORT_CALL: EventType = {
    id: 'short-call',
    title: 'Короткий звонок',
    description: '',
    durationMinutes: 30,
  }
  // Пятница 10:00–11:00 и понедельник 17:30–18:00 по Москве, в порядке из API.
  const BOOKINGS: Booking[] = [
    {
      id: '3f1c2a4e-0b7d-4c6e-9a51-2d8e7f6a5b41',
      eventTypeId: 'consultation',
      start: '2026-12-11T07:00:00Z',
      end: '2026-12-11T08:00:00Z',
      guestName: 'Анна',
      guestEmail: 'anna@example.com',
    },
    {
      id: '9b8a7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d',
      eventTypeId: 'short-call',
      start: '2026-12-14T14:30:00Z',
      end: '2026-12-14T15:00:00Z',
      guestName: 'Борис',
      guestEmail: 'boris@example.com',
    },
  ]

  function meetings() {
    return within(screen.getByRole('list', { name: 'Встречи' })).getAllByRole('listitem')
  }

  it('показывает встречи по порядку: день, время в поясе владельца, тип, имя и email', async () => {
    const fetchMock = stubApi(
      apiResponses({ eventTypes: [CONSULTATION, SHORT_CALL], bookings: BOOKINGS }),
    )
    renderAt('/owner/bookings')

    await screen.findByRole('list', { name: 'Встречи' })
    const [first, second] = meetings()
    expect(meetings()).toHaveLength(2)
    expect(within(first).getByText('Консультация')).toBeDefined()
    expect(within(first).getByText('пятница, 11 декабря')).toBeDefined()
    expect(within(first).getByText('10:00–11:00, Москва, стандартное время (GMT+3)')).toBeDefined()
    expect(within(first).getByText('Анна')).toBeDefined()
    expect(within(first).getByText('anna@example.com')).toBeDefined()
    expect(within(second).getByText('Короткий звонок')).toBeDefined()
    expect(within(second).getByText('понедельник, 14 декабря')).toBeDefined()
    expect(within(second).getByText('17:30–18:00, Москва, стандартное время (GMT+3)')).toBeDefined()
    expect(within(second).getByText('Борис')).toBeDefined()
    expect(within(second).getByText('boris@example.com')).toBeDefined()
    expect(requestsTo(fetchMock, '/api/owner/bookings')).toHaveLength(1)
    expect(requestsTo(fetchMock, '/api/event-types')).toHaveLength(1)
  })

  it('показывает «Тема» со значением из ответа и сохраняет переносы строк и пробелы', async () => {
    const topic = 'Первый вопрос\n  второй  вопрос'
    const bookings: Booking[] = [
      { ...BOOKINGS[0], topic },
      { ...BOOKINGS[1], topic: 'Короткая тема' },
    ]
    stubApi(apiResponses({ eventTypes: [CONSULTATION, SHORT_CALL], bookings }))
    renderAt('/owner/bookings')

    await screen.findByRole('list', { name: 'Встречи' })
    const [first, second] = meetings()
    const firstTerm = within(first).getByText('Тема')
    expect(firstTerm.tagName).toBe('DT')
    const firstValue = firstTerm.nextElementSibling as HTMLElement
    expect(firstValue.tagName).toBe('DD')
    expect(firstValue.textContent).toBe(topic)
    expect(firstValue.style.whiteSpace).toBe('pre-wrap')
    const secondTerm = within(second).getByText('Тема')
    const secondValue = secondTerm.nextElementSibling as HTMLElement
    expect(secondValue.textContent).toBe('Короткая тема')
    expect(secondValue.style.whiteSpace).toBe('pre-wrap')
  })

  it.each([
    ['отсутствует', undefined],
    ['пустой', ''],
  ])('если topic в ответе %s, строки «Тема» и пустого значения нет', async (_case, topic) => {
    const bookings = topic === undefined ? BOOKINGS : [{ ...BOOKINGS[0], topic }, BOOKINGS[1]]
    stubApi(apiResponses({ eventTypes: [CONSULTATION, SHORT_CALL], bookings }))
    renderAt('/owner/bookings')

    await screen.findByRole('list', { name: 'Встречи' })
    for (const meeting of meetings()) {
      expect(within(meeting).queryByText('Тема')).toBeNull()
      expect(within(meeting).queryByText('—')).toBeNull()
      expect(
        within(meeting)
          .getAllByRole('term')
          .map((term) => term.textContent),
      ).toEqual(['День', 'Время', 'Имя', 'Email'])
      expect(
        within(meeting)
          .getAllByRole('definition')
          .every((value) => value.textContent !== ''),
      ).toBe(true)
    }
  })

  it('без встреч говорит, что предстоящих встреч нет', async () => {
    renderAt('/owner/bookings')

    expect(await screen.findByText('Предстоящих встреч нет')).toBeDefined()
    expect(screen.queryByRole('list', { name: 'Встречи' })).toBeNull()
  })

  it('без профиля владельца время не показывает, а показывает общий текст об ошибке', async () => {
    const fetchMock = stubApi(
      apiResponses({
        eventTypes: [CONSULTATION, SHORT_CALL],
        bookings: BOOKINGS,
        profile: () =>
          Response.json({ code: 'internal_error', message: 'Внутренняя ошибка' }, { status: 500 }),
      }),
    )
    renderAt('/owner/bookings')

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Что-то пошло не так. Попробуйте ещё раз',
    )
    await waitFor(() => expect(requestsTo(fetchMock, '/api/owner/bookings')).toHaveLength(1))
    await settleRequests()
    expect(screen.queryByRole('list', { name: 'Встречи' })).toBeNull()
    expect(screen.queryByText(/Москва/)).toBeNull()
  })

  it.each(['/api/owner/bookings', '/api/event-types'])(
    'если %s ответил ошибкой, показывает общий текст об ошибке',
    async (failing) => {
      const responses = apiResponses({ eventTypes: [CONSULTATION], bookings: BOOKINGS })
      stubApi((path, request) =>
        path === failing
          ? Response.json({ code: 'internal_error', message: 'Внутренняя ошибка' }, { status: 500 })
          : responses(path, request),
      )
      renderAt('/owner/bookings')

      expect((await screen.findByRole('alert')).textContent).toBe(
        'Что-то пошло не так. Попробуйте ещё раз',
      )
      await settleRequests()
      expect(screen.queryByRole('list', { name: 'Встречи' })).toBeNull()
    },
  )
})

describe('Типы встреч владельца', () => {
  const CONSULTATION: EventType = {
    id: 'consultation',
    title: 'Консультация',
    description: 'Разберём ваш вопрос',
    durationMinutes: 30,
  }

  // POST создания отвечает `create`; список отдаёт то, что успели создать.
  function ownerApi(create: (body: EventType) => Response) {
    const eventTypes: EventType[] = []
    return stubApi(async (path, request) => {
      if (path === '/api/owner/event-types' && request.method === 'POST') {
        const body = (await request.json()) as EventType
        const response = create(body)
        if (response.status === 201) {
          eventTypes.push(body)
        }
        return response
      }
      return apiResponses({ eventTypes: [...eventTypes] })(path)
    })
  }

  async function fillForm(user: ReturnType<typeof userEvent.setup>, eventType: EventType) {
    await user.type(screen.getByRole('textbox', { name: 'Идентификатор' }), eventType.id)
    await user.type(screen.getByRole('textbox', { name: 'Название' }), eventType.title)
    if (eventType.description !== '') {
      await user.type(screen.getByRole('textbox', { name: 'Описание' }), eventType.description)
    }
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Длительность' }),
      `${eventType.durationMinutes} минут`,
    )
  }

  it('показывает типы встреч в порядке из API', async () => {
    stubApi(
      apiResponses({
        eventTypes: [
          { id: 'review', title: 'Разбор проекта', description: '', durationMinutes: 60 },
          CONSULTATION,
        ],
      }),
    )
    renderAt('/owner/event-types')

    const list = await screen.findByRole('list', { name: 'Типы встреч' })
    expect(
      within(list)
        .getAllByRole('heading', { level: 2 })
        .map((heading) => heading.textContent),
    ).toEqual(['Разбор проекта', 'Консультация'])
    expect(within(list).getByText('consultation')).toBeDefined()
    expect(within(list).getByText('60 минут')).toBeDefined()
    expect(within(list).getByText('Разберём ваш вопрос')).toBeDefined()
  })

  it('без типов встреч говорит, что их пока нет', async () => {
    renderAt('/owner/event-types')

    expect(await screen.findByText('Типов встреч пока нет')).toBeDefined()
  })

  it('предлагает длительность из списка от 15 до 240 минут с шагом 15', () => {
    renderAt('/owner/event-types')

    const options = within(screen.getByRole('combobox', { name: 'Длительность' })).getAllByRole(
      'option',
    )
    expect(options.map((option) => option.getAttribute('value'))).toEqual([
      '15',
      '30',
      '45',
      '60',
      '75',
      '90',
      '105',
      '120',
      '135',
      '150',
      '165',
      '180',
      '195',
      '210',
      '225',
      '240',
    ])
    expect(options[0].textContent).toBe('15 минут')
  })

  it('создаёт тип встречи: список обновляется, форма очищается', async () => {
    const create = vi.fn((body: EventType) => Response.json(body, { status: 201 }))
    const fetchMock = ownerApi(create)
    const user = userEvent.setup()
    renderAt('/owner/event-types')
    expect(await screen.findByText('Типов встреч пока нет')).toBeDefined()

    await fillForm(user, { ...CONSULTATION, durationMinutes: 240 })
    await user.click(screen.getByRole('button', { name: 'Создать' }))

    const list = await screen.findByRole('list', { name: 'Типы встреч' })
    expect(within(list).getByRole('heading', { level: 2, name: 'Консультация' })).toBeDefined()
    expect(within(list).getByText('240 минут')).toBeDefined()
    expect(create).toHaveBeenCalledWith({ ...CONSULTATION, durationMinutes: 240 })
    expect(requestsTo(fetchMock, '/api/event-types')).toHaveLength(2)
    expect(screen.getByRole('textbox', { name: 'Идентификатор' })).toHaveProperty('value', '')
    expect(screen.getByRole('textbox', { name: 'Название' })).toHaveProperty('value', '')
    expect(screen.getByRole('textbox', { name: 'Описание' })).toHaveProperty('value', '')
    expect(screen.getByRole('combobox', { name: 'Длительность' })).toHaveProperty('value', '30')
  })

  it('при занятом идентификаторе пишет об этом у поля и не очищает форму', async () => {
    const fetchMock = ownerApi(() =>
      Response.json(
        { code: 'event_type_id_taken', message: 'Тип встречи с таким id уже есть' },
        { status: 409 },
      ),
    )
    const user = userEvent.setup()
    renderAt('/owner/event-types')

    await fillForm(user, CONSULTATION)
    await user.click(screen.getByRole('button', { name: 'Создать' }))

    const idField = await screen.findByRole('textbox', {
      name: 'Идентификатор',
      description: 'Такой идентификатор уже занят',
    })
    expect(idField).toHaveProperty('value', 'consultation')
    expect(screen.getByRole('textbox', { name: 'Название' })).toHaveProperty(
      'value',
      'Консультация',
    )
    expect(screen.queryByText('Тип встречи с таким id уже есть')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
    expect(requestsTo(fetchMock, '/api/event-types')).toHaveLength(1)
  })

  it('при validation_error показывает текст у каждого поля из fields', async () => {
    ownerApi(() =>
      Response.json(
        {
          code: 'validation_error',
          message: 'Запрос не соответствует схеме',
          fields: [
            { field: 'id', message: 'Не проходит схему: pattern' },
            { field: 'title', message: 'Не проходит схему: pattern' },
            { field: 'description', message: 'Не проходит схему: max_length' },
          ],
        },
        { status: 422 },
      ),
    )
    const user = userEvent.setup()
    renderAt('/owner/event-types')

    await fillForm(user, { ...CONSULTATION, id: 'Bad-Id', title: ' ' })
    await user.click(screen.getByRole('button', { name: 'Создать' }))

    expect(
      await screen.findByRole('textbox', {
        name: 'Идентификатор',
        description: 'Только строчные латинские буквы, цифры и дефис',
      }),
    ).toBeDefined()
    expect(
      screen.getByRole('textbox', { name: 'Название', description: 'Введите название' }),
    ).toBeDefined()
    expect(
      screen.getByRole('textbox', { name: 'Описание', description: 'Не длиннее 1000 символов' }),
    ).toBeDefined()
    expect(screen.queryByText(/Не проходит схему/)).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('при ошибке без поля показывает общий текст, а успешная повторная отправка его убирает', async () => {
    let fail = true
    ownerApi((body) =>
      fail
        ? Response.json({ code: 'internal_error', message: 'Внутренняя ошибка' }, { status: 500 })
        : Response.json(body, { status: 201 }),
    )
    const user = userEvent.setup()
    renderAt('/owner/event-types')

    await fillForm(user, CONSULTATION)
    await user.click(screen.getByRole('button', { name: 'Создать' }))

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Что-то пошло не так. Попробуйте ещё раз',
    )

    fail = false
    await user.click(screen.getByRole('button', { name: 'Создать' }))

    const list = await screen.findByRole('list', { name: 'Типы встреч' })
    expect(within(list).getByRole('heading', { level: 2, name: 'Консультация' })).toBeDefined()
    expect(screen.queryByRole('alert')).toBeNull()
  })
})
