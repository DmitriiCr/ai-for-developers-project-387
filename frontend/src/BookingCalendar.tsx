// Календарь Страницы типа встречи: дни окна записи из API, выбранный день в `?date=`
// и под календарём слоты выбранного дня.
// docs/product-rules.md, «Страница типа встречи», «Окно записи», «Показ слотов».
// «Сегодня» календарь не вычисляет: дни окна отдаёт сервер.
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { api } from './api/client'
import type { components } from './api/schema'
import { useApiRequest } from './api-request'
import { DaySlots } from './DaySlots'
import { errorText, failureText } from './error-text'
import { formatDay } from './time-format'

type BookingWindowDay = components['schemas']['BookingWindowDay']
type Booking = components['schemas']['Booking']
type ErrorCode = components['schemas']['ErrorCode']

type WindowDaysState =
  | { status: 'loading' }
  | { status: 'failed'; text: string }
  | { status: 'loaded'; days: BookingWindowDay[] }

const DATE_PARAM = 'date'

/**
 * Дни окна записи типа встречи, слоты выбранного дня и форма записи.
 * Компонент пересоздаётся с новым `eventTypeId`. `onBooked` получает созданное бронирование.
 */
export function BookingCalendar({
  eventTypeId,
  onBooked,
}: {
  eventTypeId: string
  onBooked: (booking: Booking) => void
}) {
  const { state, reload } = useWindowDays(eventTypeId)
  const [searchParams, setSearchParams] = useSearchParams()
  // Текст после отказа в записи и счётчик, который пересоздаёт слоты дня с новым запросом.
  const [notice, setNotice] = useState<string>()
  const [slotsVersion, setSlotsVersion] = useState(0)

  // Старт стал недоступен, пока страница была открыта: гость видит текст,
  // а дни и слоты запрашиваются заново. Выбранный день остаётся.
  function startUnavailable(code: ErrorCode) {
    setNotice(errorText(code))
    reload()
    setSlotsVersion((current) => current + 1)
  }

  // Слот заняли, пока гость заполнял форму (409): гость видит текст и остаётся
  // на том же дне, а слоты дня запрашиваются заново. Если их не осталось, DaySlots
  // показывает текст пустого дня.
  function slotTaken() {
    setNotice(errorText('slot_taken'))
    setSlotsVersion((current) => current + 1)
  }

  function selectDay(date: string) {
    setNotice(undefined)
    setSearchParams({ [DATE_PARAM]: date })
  }

  // День вышел из окна, пока страница была открыта: дни запрашиваются заново,
  // а выбор дня снимается без сообщения об ошибке.
  function deselectDayOutsideWindow() {
    reload()
    setSearchParams(
      (current) => {
        const next = new URLSearchParams(current)
        next.delete(DATE_PARAM)
        return next
      },
      { replace: true },
    )
  }

  switch (state.status) {
    case 'loading':
      return <p>Загружаем дни…</p>
    case 'failed':
      return <p role="alert">{state.text}</p>
    case 'loaded': {
      // День из адреса, которого нет среди дней окна, считается невыбранным.
      const requested = searchParams.get(DATE_PARAM)
      const selected = state.days.find(({ date }) => date === requested)?.date
      return (
        <>
          <h2>Выберите день</h2>
          <ul aria-label="Дни окна записи">
            {state.days.map(({ date, hasFreeSlots }) => (
              <li key={date}>
                {/* Причину неактивности (выходной или всё занято) гость не видит. */}
                <button
                  type="button"
                  disabled={!hasFreeSlots}
                  aria-pressed={date === selected}
                  onClick={() => selectDay(date)}
                >
                  {formatDay(date)}
                </button>
              </li>
            ))}
          </ul>
          {notice !== undefined && <p role="alert">{notice}</p>}
          {selected !== undefined && (
            <DaySlots
              key={`${selected}/${slotsVersion}`}
              eventTypeId={eventTypeId}
              date={selected}
              onOutsideWindow={deselectDayOutsideWindow}
              onBooked={onBooked}
              onStartUnavailable={startUnavailable}
              onSlotTaken={slotTaken}
            />
          )}
        </>
      )
    }
  }
}

/**
 * Дни окна записи типа встречи. `reload` запрашивает их заново,
 * а до ответа на экране остаются прежние дни.
 */
function useWindowDays(eventTypeId: string): { state: WindowDaysState; reload: () => void } {
  return useApiRequest<BookingWindowDay[], WindowDaysState>({
    key: eventTypeId,
    initial: { status: 'loading' },
    request: () =>
      api.GET('/api/event-types/{eventTypeId}/days', { params: { path: { eventTypeId } } }),
    data: (days) => ({ status: 'loaded', days }),
    failure: (error) => ({ status: 'failed', text: failureText(error) }),
  })
}
