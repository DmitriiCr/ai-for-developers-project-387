// Свободные слоты выбранного дня на Странице типа встречи.
// docs/product-rules.md, «Страница типа встречи», «Показ слотов».
// Время — в поясе владельца из Профиля владельца, пояс браузера не участвует.
import { useState } from 'react'
import { api } from './api/client'
import type { components } from './api/schema'
import { useApiRequest } from './api-request'
import { BookingForm } from './BookingForm'
import { failureText, GENERIC_ERROR_TEXT } from './error-text'
import { useOwnerProfile } from './owner-profile'
import { formatTime, timeZoneLabel } from './time-format'

type Slot = components['schemas']['Slot']
type Booking = components['schemas']['Booking']
type ErrorCode = components['schemas']['ErrorCode']

type DaySlotsState =
  | { status: 'loading' }
  | { status: 'failed'; text: string }
  | { status: 'outsideWindow' }
  | { status: 'loaded'; slots: Slot[] }

/**
 * Свободные старты дня `date` и форма записи на выбранный старт. Компонент
 * пересоздаётся с новым днём и когда слоты нужно запросить заново.
 * `onOutsideWindow` вызывается, если день вышел из окна записи, пока страница
 * была открыта: календарь тогда сам обновляет дни и снимает выбор дня.
 * `onBooked`, `onStartUnavailable` и `onSlotTaken` — исходы отправки формы (см. `BookingForm`).
 */
export function DaySlots({
  eventTypeId,
  date,
  onOutsideWindow,
  onBooked,
  onStartUnavailable,
  onSlotTaken,
}: {
  eventTypeId: string
  date: string
  onOutsideWindow: () => void
  onBooked: (booking: Booking) => void
  onStartUnavailable: (code: ErrorCode) => void
  onSlotTaken: () => void
}) {
  const state = useDaySlots(eventTypeId, date, onOutsideWindow)
  const profile = useOwnerProfile()
  const [chosen, setChosen] = useState<string>()

  // Без пояса владельца время показать нельзя.
  if (profile.status === 'failed') {
    return <p role="alert">{GENERIC_ERROR_TEXT}</p>
  }
  switch (state.status) {
    case 'outsideWindow':
      return null
    case 'failed':
      return <p role="alert">{state.text}</p>
    case 'loading':
      return <p>Загружаем свободное время…</p>
    case 'loaded':
      if (profile.status === 'loading') {
        return <p>Загружаем свободное время…</p>
      }
      if (state.slots.length === 0) {
        return (
          <>
            <p>На этот день свободного времени нет</p>
            <p>Выберите другой день в календаре</p>
          </>
        )
      }
      return (
        <>
          <h2>Выберите время</h2>
          <p>Время по поясу владельца: {timeZoneLabel(profile.profile.timeZone)}</p>
          <ul aria-label="Свободное время">
            {state.slots.map(({ start }) => (
              <li key={start}>
                <button
                  type="button"
                  aria-pressed={start === chosen}
                  onClick={() => setChosen(start)}
                >
                  <time dateTime={start}>{formatTime(start, profile.profile.timeZone)}</time>
                </button>
              </li>
            ))}
          </ul>
          {chosen !== undefined && (
            // Новый старт — пустая форма: ошибки прежнего старта к нему не относятся.
            <BookingForm
              key={chosen}
              eventTypeId={eventTypeId}
              start={chosen}
              timeZone={profile.profile.timeZone}
              onBooked={onBooked}
              onStartUnavailable={onStartUnavailable}
              onSlotTaken={onSlotTaken}
            />
          )}
        </>
      )
  }
}

function useDaySlots(
  eventTypeId: string,
  date: string,
  onOutsideWindow: () => void,
): DaySlotsState {
  return useApiRequest<Slot[], DaySlotsState>({
    key: `${eventTypeId}?date=${date}`,
    initial: { status: 'loading' },
    request: () =>
      api.GET('/api/event-types/{eventTypeId}/slots', {
        params: { path: { eventTypeId }, query: { date } },
      }),
    data: (slots) => ({ status: 'loaded', slots }),
    failure: (error) => {
      if (error?.code === 'outside_booking_window') {
        onOutsideWindow()
        return { status: 'outsideWindow' }
      }
      return { status: 'failed', text: failureText(error) }
    },
  }).state
}
