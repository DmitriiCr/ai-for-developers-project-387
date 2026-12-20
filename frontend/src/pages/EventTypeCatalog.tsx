import { Link } from 'react-router'
import { useEventTypes, type EventTypesState } from '../event-types'

// Каталог типов встреч: docs/product-rules.md, «Каталог типов встреч».
export function EventTypeCatalog() {
  const { state } = useEventTypes()

  return (
    <main>
      <h1>Каталог типов встреч</h1>
      <CatalogContent state={state} />
      <Link to="/">На главную</Link>
    </main>
  )
}

function CatalogContent({ state }: { state: EventTypesState }) {
  switch (state.status) {
    case 'loading':
      return <p>Загружаем типы встреч…</p>
    case 'failed':
      return <p role="alert">{state.text}</p>
    case 'loaded':
      if (state.eventTypes.length === 0) {
        return <p>Владелец пока не добавил типы встреч</p>
      }
      return (
        <ul>
          {state.eventTypes.map((eventType) => (
            <li key={eventType.id}>
              <h2>
                <Link to={`/book/${eventType.id}`}>{eventType.title}</Link>
              </h2>
              {/* Длительность кратна 15, поэтому форма слова всегда «минут». */}
              <p>{eventType.durationMinutes} минут</p>
              {eventType.description !== '' && <p>{eventType.description}</p>}
            </li>
          ))}
        </ul>
      )
  }
}
