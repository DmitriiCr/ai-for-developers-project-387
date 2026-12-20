import { describe, expect, it } from 'vitest'
import type { components } from './api/schema'
import { errorText, GENERIC_ERROR_TEXT } from './error-text'

type ErrorCode = components['schemas']['ErrorCode']

// Тексты: docs/product-rules.md, «Ошибки API», «Тексты ошибок в интерфейсе».
describe('errorText', () => {
  it('общий текст — «Что-то пошло не так. Попробуйте ещё раз»', () => {
    expect(GENERIC_ERROR_TEXT).toBe('Что-то пошло не так. Попробуйте ещё раз')
  })

  it('для занятого слота говорит, что время уже занято', () => {
    expect(errorText('slot_taken')).toBe('Это время уже занято')
  })

  it.each<ErrorCode>([
    'outside_booking_window',
    'start_in_past',
    'start_off_grid',
    'outside_working_hours',
  ])('для правила записи %s предлагает выбрать другое время', (code) => {
    expect(errorText(code)).toBe('Это время уже недоступно, выберите другое')
  })

  it('для занятого идентификатора типа встречи говорит об этом у поля id', () => {
    expect(errorText('event_type_id_taken', 'id')).toBe('Такой идентификатор уже занят')
  })

  it.each([
    ['guestName', 'Введите имя'],
    ['guestEmail', 'Введите email в формате name@example.com'],
    ['topic', 'Тема разговора — не длиннее 500 символов'],
    ['id', 'Только строчные латинские буквы, цифры и дефис'],
    ['title', 'Введите название'],
    ['description', 'Не длиннее 1000 символов'],
  ])('для ошибки схемы у поля %s даёт текст поля', (field, text) => {
    expect(errorText('validation_error', field)).toBe(text)
  })

  it('для ошибки схемы без поля или у незнакомого поля даёт общий текст', () => {
    expect(errorText('validation_error')).toBe(GENERIC_ERROR_TEXT)
    expect(errorText('validation_error', 'items.0.title')).toBe(GENERIC_ERROR_TEXT)
  })

  it.each<ErrorCode>(['event_type_not_found', 'not_found', 'method_not_allowed', 'internal_error'])(
    'для кода %s без своего текста даёт общий текст',
    (code) => {
      expect(errorText(code)).toBe(GENERIC_ERROR_TEXT)
    },
  )

  it('для кода, которого нет в контракте этой сборки, даёт общий текст', () => {
    // Сервер мог выкатиться раньше фронтенда и прислать новый код.
    const unknownCode = 'brand_new_code' as ErrorCode

    expect(errorText(unknownCode)).toBe(GENERIC_ERROR_TEXT)
  })
})
