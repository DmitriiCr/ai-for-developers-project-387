import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { useApiRequest } from '../api-request'
import { BookingCalendar } from '../BookingCalendar'
import { BookingConfirmation } from '../BookingConfirmation'
import { failureText } from '../error-text'

type EventType = components['schemas']['EventType']
type Booking = components['schemas']['Booking']

type EventTypeState =
  | { status: 'loading' }
  | { status: 'notFound' }
  | { status: 'failed'; text: string }
  | { status: 'loaded'; eventType: EventType }

// Страница типа встречи `/book/:eventTypeId`: docs/product-rules.md, «Страница типа встречи».
export function EventTypePage() {
  const { eventTypeId = '' } = useParams()

  return (
    <main>
      {/* Новый id — новое состояние: прежний тип встречи не остаётся на экране. */}
      <EventTypeContent key={eventTypeId} eventTypeId={eventTypeId} />
      <Link to="/book">В каталог типов встреч</Link>
    </main>
  )
}

function useEventType(eventTypeId: string): EventTypeState {
  return useApiRequest<EventType, EventTypeState>({
    key: eventTypeId,
    initial: { status: 'loading' },
    request: () => api.GET('/api/event-types/{eventTypeId}', { params: { path: { eventTypeId } } }),
    data: (eventType) => ({ status: 'loaded', eventType }),
    failure: (error) =>
      // У операции один параметр, поэтому `validation_error` — id не по формату:
      // такого типа встречи быть не может.
      error?.code === 'not_found' || error?.code === 'validation_error'
        ? { status: 'notFound' }
        : { status: 'failed', text: failureText(error) },
  }).state
}

function EventTypeContent({ eventTypeId }: { eventTypeId: string }) {
  const state = useEventType(eventTypeId)
  // Подтверждение — состояние этой же страницы: после перезагрузки оно не восстанавливается.
  const [booking, setBooking] = useState<Booking>()
  switch (state.status) {
    case 'loading':
      return <p>Загружаем тип встречи…</p>
    case 'notFound':
      return <h1>Такого типа встречи нет</h1>
    case 'failed':
      return <p role="alert">{state.text}</p>
    case 'loaded':
      return (
        <>
          <h1>{state.eventType.title}</h1>
          {/* Длительность кратна 15, поэтому форма слова всегда «минут». */}
          <p>{state.eventType.durationMinutes} минут</p>
          {state.eventType.description !== '' && <p>{state.eventType.description}</p>}
          {booking === undefined ? (
            <BookingCalendar eventTypeId={state.eventType.id} onBooked={setBooking} />
          ) : (
            <BookingConfirmation booking={booking} eventTypeTitle={state.eventType.title} />
          )}
        </>
      )
  }
}
