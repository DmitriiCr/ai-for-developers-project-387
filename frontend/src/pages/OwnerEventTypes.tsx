import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { errorText, GENERIC_ERROR_TEXT } from '../error-text'
import { useEventTypes, type EventTypesState } from '../event-types'
import { FormField } from '../FormField'

type EventType = components['schemas']['EventType']
type ApiError = components['schemas']['ApiError']
type Field = keyof EventType

const FORM_FIELDS: readonly string[] = ['id', 'title', 'description', 'durationMinutes']

// Длительность из правила «Рабочие часы, шаг сетки и длительность»: 15, 30, …, 240.
const DURATIONS = Array.from({ length: 16 }, (_, index) => (index + 1) * 15)

const EMPTY_FORM: EventType = { id: '', title: '', description: '', durationMinutes: 30 }

type FormErrors = { fields: Partial<Record<Field, string>>; form?: string }

const NO_ERRORS: FormErrors = { fields: {} }

// Типы встреч владельца: docs/product-rules.md, «Типы встреч владельца».
export function OwnerEventTypes() {
  const { state, reload } = useEventTypes()

  return (
    <main>
      <h1>Типы встреч владельца</h1>
      <EventTypeList state={state} />
      <CreateEventTypeForm onCreated={reload} />
    </main>
  )
}

function EventTypeList({ state }: { state: EventTypesState }) {
  switch (state.status) {
    case 'loading':
      return <p>Загружаем типы встреч…</p>
    case 'failed':
      return <p role="alert">{state.text}</p>
    case 'loaded':
      if (state.eventTypes.length === 0) {
        return <p>Типов встреч пока нет</p>
      }
      return (
        <ul aria-label="Типы встреч">
          {state.eventTypes.map((eventType) => (
            <li key={eventType.id}>
              <h2>{eventType.title}</h2>
              <p>
                <code>{eventType.id}</code>
              </p>
              {/* Длительность кратна 15, поэтому форма слова всегда «минут». */}
              <p>{eventType.durationMinutes} минут</p>
              {eventType.description !== '' && <p>{eventType.description}</p>}
            </li>
          ))}
        </ul>
      )
  }
}

function CreateEventTypeForm({ onCreated }: { onCreated: () => void }) {
  const [form, setForm] = useState<EventType>(EMPTY_FORM)
  const [errors, setErrors] = useState<FormErrors>(NO_ERRORS)
  const [submitting, setSubmitting] = useState(false)

  function change<K extends Field>(field: K, value: EventType[K]) {
    setForm((current) => ({ ...current, [field]: value }))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setErrors(NO_ERRORS)
    try {
      const { data, error } = await api.POST('/api/owner/event-types', { body: form })
      if (data === undefined) {
        setErrors(formErrors(error))
      } else {
        setForm(EMPTY_FORM)
        onCreated()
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
    <form noValidate onSubmit={submit}>
      <h2>Новый тип встречи</h2>
      <FormField label="Идентификатор" error={errors.fields.id}>
        {(props) => (
          <input {...props} value={form.id} onChange={(e) => change('id', e.target.value)} />
        )}
      </FormField>
      <FormField label="Название" error={errors.fields.title}>
        {(props) => (
          <input {...props} value={form.title} onChange={(e) => change('title', e.target.value)} />
        )}
      </FormField>
      <FormField label="Описание" error={errors.fields.description}>
        {(props) => (
          <textarea
            {...props}
            value={form.description}
            onChange={(e) => change('description', e.target.value)}
          />
        )}
      </FormField>
      <FormField label="Длительность" error={errors.fields.durationMinutes}>
        {(props) => (
          <select
            {...props}
            value={form.durationMinutes}
            onChange={(e) => change('durationMinutes', Number(e.target.value))}
          >
            {DURATIONS.map((minutes) => (
              <option key={minutes} value={minutes}>
                {minutes} минут
              </option>
            ))}
          </select>
        )}
      </FormField>
      {errors.form !== undefined && <p role="alert">{errors.form}</p>}
      <button type="submit" disabled={submitting}>
        Создать
      </button>
    </form>
  )
}

// Ошибки ответа на создание: у полей, если сервер их назвал, иначе общий текст у формы.
// Ответ-ошибка не в формате API приходит строкой: кода у неё нет, текст общий.
function formErrors(error: ApiError): FormErrors {
  if (error.code === 'event_type_id_taken') {
    return { fields: { id: errorText(error.code, 'id') } }
  }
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
