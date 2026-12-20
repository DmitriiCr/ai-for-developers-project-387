// Предстоящие встречи: docs/product-rules.md, «Предстоящие встречи».
// Время — в поясе владельца из Профиля владельца, пояс браузера не участвует.
import { api } from '../api/client'
import type { components } from '../api/schema'
import { useApiRequest } from '../api-request'
import { failureText, GENERIC_ERROR_TEXT } from '../error-text'
import { useEventTypes } from '../event-types'
import { useOwnerProfile } from '../owner-profile'
import { formatDay, formatTime, ownerDayOf, timeZoneLabel } from '../time-format'

type Booking = components['schemas']['Booking']

type BookingsState =
  | { status: 'loading' }
  | { status: 'failed'; text: string }
  | { status: 'loaded'; bookings: Booking[] }

export function UpcomingBookings() {
  return (
    <main>
      <h1>Предстоящие встречи</h1>
      <UpcomingBookingsContent />
    </main>
  )
}

/** Встречи с названиями типов из списка типов встреч; оба списка грузятся вместе. */
function UpcomingBookingsContent() {
  const bookings = useUpcomingBookings()
  const { state: eventTypes } = useEventTypes()
  const profile = useOwnerProfile()

  // Без пояса владельца время показать нельзя.
  if (profile.status === 'failed') {
    return <p role="alert">{GENERIC_ERROR_TEXT}</p>
  }
  if (bookings.status === 'failed') {
    return <p role="alert">{bookings.text}</p>
  }
  if (eventTypes.status === 'failed') {
    return <p role="alert">{eventTypes.text}</p>
  }
  if (
    bookings.status === 'loading' ||
    eventTypes.status === 'loading' ||
    profile.status === 'loading'
  ) {
    return <p>Загружаем встречи…</p>
  }
  if (bookings.bookings.length === 0) {
    return <p>Предстоящих встреч нет</p>
  }
  const { timeZone } = profile.profile
  // Типы встреч не удаляются, поэтому тип каждой встречи есть в списке.
  const titles = new Map(eventTypes.eventTypes.map(({ id, title }) => [id, title]))
  return (
    <ul aria-label="Встречи">
      {bookings.bookings.map((booking) => (
        <li key={booking.id}>
          <h2>{titles.get(booking.eventTypeId) ?? booking.eventTypeId}</h2>
          <dl>
            <dt>День</dt>
            <dd>{formatDay(ownerDayOf(booking.start, timeZone))}</dd>
            <dt>Время</dt>
            <dd>
              {formatTime(booking.start, timeZone)}–{formatTime(booking.end, timeZone)},{' '}
              {timeZoneLabel(timeZone)}
            </dd>
            <dt>Имя</dt>
            <dd>{booking.guestName}</dd>
            <dt>Email</dt>
            <dd>{booking.guestEmail}</dd>
            {booking.topic !== undefined && booking.topic !== '' && (
              <>
                <dt>Тема</dt>
                <dd style={{ whiteSpace: 'pre-wrap' }}>{booking.topic}</dd>
              </>
            )}
          </dl>
        </li>
      ))}
    </ul>
  )
}

/** Предстоящие встречи из `GET /api/owner/bookings`, порядок — как отдал сервер. */
function useUpcomingBookings(): BookingsState {
  return useApiRequest<Booking[], BookingsState>({
    key: '',
    initial: { status: 'loading' },
    request: () => api.GET('/api/owner/bookings'),
    data: (bookings) => ({ status: 'loaded', bookings }),
    failure: (error) => ({ status: 'failed', text: failureText(error) }),
  }).state
}
