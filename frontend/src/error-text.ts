// Тексты ошибок, которые видит гость или владелец: docs/product-rules.md, «Ошибки API»,
// «Тексты ошибок в интерфейсе». Поле `message` из ответа интерфейс не показывает.
import type { components } from './api/schema'

type ErrorCode = components['schemas']['ErrorCode']

/** Общий текст об ошибке: неожиданный сбой, ошибка сети или код без своего текста. */
export const GENERIC_ERROR_TEXT = 'Что-то пошло не так. Попробуйте ещё раз'

/** Текст ошибки загрузки: по `code` ответа API, а без ответа (ошибка сети) — общий. */
export function failureText(error?: { code: ErrorCode }): string {
  return error === undefined ? GENERIC_ERROR_TEXT : errorText(error.code)
}

/**
 * Текст ошибки API по её `code`, а для поля формы — по `code` и `field`.
 * `switch` идёт по union кодов из контракта: новый код без ветки не пройдёт `tsc`.
 */
export function errorText(code: ErrorCode, field?: string): string {
  switch (code) {
    case 'slot_taken':
      return 'Это время уже занято'
    case 'outside_booking_window':
    case 'start_in_past':
    case 'start_off_grid':
    case 'outside_working_hours':
      return 'Это время уже недоступно, выберите другое'
    case 'event_type_id_taken':
      return 'Такой идентификатор уже занят'
    case 'validation_error':
      return validationErrorText(field)
    case 'event_type_not_found':
    case 'not_found':
    case 'method_not_allowed':
    case 'internal_error':
      return GENERIC_ERROR_TEXT
    default:
      return unknownCodeText(code)
  }
}

function validationErrorText(field: string | undefined): string {
  switch (field) {
    case 'guestName':
      return 'Введите имя'
    case 'guestEmail':
      return 'Введите email в формате name@example.com'
    case 'topic':
      return 'Тема разговора — не длиннее 500 символов'
    case 'id':
      return 'Только строчные латинские буквы, цифры и дефис'
    case 'title':
      return 'Введите название'
    case 'description':
      return 'Не длиннее 1000 символов'
    default:
      return GENERIC_ERROR_TEXT
  }
}

// Тип `never` требует, чтобы ветки выше покрыли все коды контракта. Сюда попадает только
// код, которого нет в контракте этой сборки: сервер мог выкатиться раньше фронтенда.
function unknownCodeText(_code: never): string {
  return GENERIC_ERROR_TEXT
}
