// Подтверждение записи на Странице типа встречи: данные из ответа сервера.
// docs/product-rules.md, «Страница типа встречи», «Бронирование».
import { useId } from 'react'
import type { components } from './api/schema'
import { GENERIC_ERROR_TEXT } from './error-text'
import { useOwnerProfile } from './owner-profile'
import { formatDay, formatTime, ownerDayOf, timeZoneLabel } from './time-format'

type Booking = components['schemas']['Booking']

/** Бронирование `booking` типа встречи с названием `eventTypeTitle`. */
export function BookingConfirmation({
  booking,
  eventTypeTitle,
}: {
  booking: Booking
  eventTypeTitle: string
}) {
  const headingId = useId()
  const profile = useOwnerProfile()

  // Без пояса владельца время показать нельзя.
  if (profile.status !== 'loaded') {
    return <p role="alert">{GENERIC_ERROR_TEXT}</p>
  }
  const { timeZone } = profile.profile
  return (
    <section aria-labelledby={headingId}>
      <h2 id={headingId}>Вы записаны</h2>
      <dl>
        <dt>Тип встречи</dt>
        <dd>{eventTypeTitle}</dd>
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
    </section>
  )
}
