import { describe, expect, it } from 'vitest'
import { formatDay, formatTime, ownerDayOf, timeZoneLabel } from './time-format'

// Пояс владельца приходит из API; в тестах берём пояс из правил продукта.
const OWNER_ZONE = 'Europe/Moscow'

describe('окружение тестов времени', () => {
  it('пояс процесса западнее UTC и не совпадает с поясом владельца', () => {
    expect(Intl.DateTimeFormat().resolvedOptions().timeZone).toBe('America/New_York')
  })
})

describe('formatTime', () => {
  it('показывает момент UTC по времени владельца', () => {
    expect(formatTime('2026-12-08T07:00:00Z', OWNER_ZONE)).toBe('10:00')
  })
})

describe('ownerDayOf', () => {
  it('относит момент после полуночи по поясу владельца к его следующему дню', () => {
    expect(ownerDayOf('2026-12-07T21:30:00Z', OWNER_ZONE)).toBe('2026-12-08')
  })

  it('держит последнюю секунду суток владельца в том же дне', () => {
    expect(ownerDayOf('2026-12-08T20:59:59Z', OWNER_ZONE)).toBe('2026-12-08')
  })

  it('начинает следующий день владельца ровно в его полночь', () => {
    expect(ownerDayOf('2026-12-08T21:00:00Z', OWNER_ZONE)).toBe('2026-12-09')
  })
})

describe('formatDay', () => {
  it('подписывает календарный день без сдвига на день раньше западнее UTC', () => {
    expect(formatDay('2026-12-08')).toBe('вторник, 8 декабря')
  })
})

describe('timeZoneLabel', () => {
  // Подпись строит ICU; закреплена для Node из mise.toml.
  it('подписывает пояс общим именем и смещением, вычисленными из IANA-имени', () => {
    expect(timeZoneLabel(OWNER_ZONE)).toBe('Москва, стандартное время (GMT+3)')
  })
})
