// Форма записи на выбранный старт: имя, email и необязательная тема разговора гостя.
// docs/product-rules.md, «Страница типа встречи», «Бронирование», «Ошибки API».
import { useId, useState, type FormEvent } from 'react'
import { api } from './api/client'
import type { components } from './api/schema'
import { errorText, GENERIC_ERROR_TEXT } from './error-text'
import { FormField } from './FormField'
import { formatDay, formatTime, ownerDayOf, timeZoneLabel } from './time-format'

type Booking = components['schemas']['Booking']
type ApiError = components['schemas']['ApiError']
type ErrorCode = components['schemas']['ErrorCode']

type Guest = { guestName: string; guestEmail: string; topic: string }
type Field = keyof Guest

const FORM_FIELDS: readonly string[] = ['guestName', 'guestEmail', 'topic']

// Коды правил старта: старт стал недоступен, пока страница была открыта.
const START_UNAVAILABLE_CODES: readonly ErrorCode[] = [
  'outside_booking_window',
  'start_in_past',
  'start_off_grid',
  'outside_working_hours',
]

type FormErrors = { fields: Partial<Record<Field, string>>; form?: string }

const NO_ERRORS: FormErrors = { fields: {} }

/**
 * Форма записи на старт `start` (момент UTC) типа встречи `eventTypeId`.
 * После 201 вызывается `onBooked` с ответом сервера. Если сервер отклонил старт
 * кодом правила, вызывается `onStartUnavailable` с этим кодом: страница сама
 * показывает текст и запрашивает дни и слоты заново. Если слот заняли (409
 * `slot_taken`), вызывается `onSlotTaken`: страница показывает текст и заново
 * запрашивает слоты дня.
 */
export function BookingForm({
  eventTypeId,
  start,
  timeZone,
  onBooked,
  onStartUnavailable,
  onSlotTaken,
}: {
  eventTypeId: string
  start: string
  timeZone: string
  onBooked: (booking: Booking) => void
  onStartUnavailable: (code: ErrorCode) => void
  onSlotTaken: () => void
}) {
  const headingId = useId()
  const [guest, setGuest] = useState<Guest>({ guestName: '', guestEmail: '', topic: '' })
  const [errors, setErrors] = useState<FormErrors>(NO_ERRORS)
  const [submitting, setSubmitting] = useState(false)

  function change(field: Field, value: string) {
    setGuest((current) => ({ ...current, [field]: value }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setErrors(NO_ERRORS)
    try {
      // Края темы обрезаем перед отправкой; пустую тему в тело не включаем.
      const { topic, ...guestFields } = guest
      const trimmedTopic = topic.trim()
      const { data, error } = await api.POST('/api/bookings', {
        body: {
          eventTypeId,
          start,
          ...guestFields,
          ...(trimmedTopic === '' ? {} : { topic: trimmedTopic }),
        },
      })
      if (data !== undefined) {
        onBooked(data)
      } else if (error.code === 'slot_taken') {
        onSlotTaken()
      } else if (START_UNAVAILABLE_CODES.includes(error.code)) {
        onStartUnavailable(error.code)
      } else {
        setErrors(formErrors(error))
      }
    } catch {
      // Сеть не ответила: кода ошибки нет.
      setErrors({ fields: {}, form: GENERIC_ERROR_TEXT })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    // Проверяет данные сервер: тексты ошибок у полей приходят по `code` и `field` ответа.
    <form noValidate aria-labelledby={headingId} onSubmit={submit}>
      <h2 id={headingId}>Запись на звонок</h2>
      <p>
        {formatDay(ownerDayOf(start, timeZone))}, {formatTime(start, timeZone)},{' '}
        {timeZoneLabel(timeZone)}
      </p>
      <FormField label="Имя" error={errors.fields.guestName}>
        {(props) => (
          <input
            {...props}
            autoComplete="name"
            value={guest.guestName}
            onChange={(e) => change('guestName', e.target.value)}
          />
        )}
      </FormField>
      <FormField label="Email" error={errors.fields.guestEmail}>
        {(props) => (
          <input
            {...props}
            type="email"
            autoComplete="email"
            value={guest.guestEmail}
            onChange={(e) => change('guestEmail', e.target.value)}
          />
        )}
      </FormField>
      <FormField label="О чём хотите поговорить?" error={errors.fields.topic}>
        {(props) => (
          <textarea
            {...props}
            rows={4}
            value={guest.topic}
            onChange={(e) => change('topic', e.target.value)}
          />
        )}
      </FormField>
      {errors.form !== undefined && <p role="alert">{errors.form}</p>}
      <button type="submit" disabled={submitting}>
        Записаться
      </button>
    </form>
  )
}

// Ошибки ответа: у полей, если сервер их назвал, иначе общий текст у формы.
// Ответ-ошибка не в формате API приходит строкой: кода у неё нет, текст общий.
function formErrors(error: ApiError): FormErrors {
  if (error.code === 'validation_error') {
    const fields: FormErrors['fields'] = {}
    for (const { field } of error.fields ?? []) {
      if (isFormField(field)) {
        fields[field] = errorText(error.code, field)
      }
    }
    if (Object.keys(fields).length > 0) {
      return { fields }
    }
  }
  return { fields: {}, form: errorText(error.code) }
}

function isFormField(field: string): field is Field {
  return FORM_FIELDS.includes(field)
}
