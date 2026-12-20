// Время и дни в поясе владельца (docs/product-rules.md, «Время и часовой пояс»).
// Пояс владельца каждая функция получает аргументом (IANA-имя) из API:
// своей константы пояса у фронтенда нет. Пояс браузера на результат не влияет.

const LOCALE = 'ru-RU'

/** Время момента по поясу владельца: `"2026-12-08T07:00:00Z"` → `"10:00"`. */
export function formatTime(moment: string, timeZone: string): string {
  return new Intl.DateTimeFormat(LOCALE, { timeZone, hour: '2-digit', minute: '2-digit' }).format(
    new Date(moment),
  )
}

/**
 * Календарный день владельца `YYYY-MM-DD`, к которому относится момент.
 * По нему группируются слоты и встречи: `"2026-12-07T21:30:00Z"` → `"2026-12-08"`.
 */
export function ownerDayOf(moment: string, timeZone: string): string {
  const parts = new Intl.DateTimeFormat(LOCALE, {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date(moment))
  return `${partOf(parts, 'year')}-${partOf(parts, 'month')}-${partOf(parts, 'day')}`
}

/**
 * Подпись календарного дня `YYYY-MM-DD`: `"2026-12-08"` → `"вторник, 8 декабря"`.
 * День уже в поясе владельца, поэтому он разбирается как календарная дата:
 * полночь UTC и форматирование в UTC. Пояс браузера сюда не попадает, иначе
 * западнее UTC подпись показала бы предыдущий день.
 */
export function formatDay(day: string): string {
  const [year, month, date] = day.split('-').map(Number)
  return new Intl.DateTimeFormat(LOCALE, {
    timeZone: 'UTC',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(new Date(Date.UTC(year, month - 1, date)))
}

/**
 * Подпись пояса из IANA-имени: `"Europe/Moscow"` → `"Москва, стандартное время (GMT+3)"`.
 * И имя, и смещение вычисляет `Intl` на текущий момент; пояс владельца
 * не переходит на летнее время, так что смещение не меняется.
 * Имя полное (`longGeneric`): короткое Chrome отдаёт по-английски («Moscow»),
 * в его данных ICU нет русских названий городов поясов.
 */
export function timeZoneLabel(timeZone: string): string {
  const now = new Date()
  return `${zoneName(now, timeZone, 'longGeneric')} (${zoneName(now, timeZone, 'shortOffset')})`
}

function zoneName(
  moment: Date,
  timeZone: string,
  timeZoneName: Intl.DateTimeFormatOptions['timeZoneName'],
): string {
  const parts = new Intl.DateTimeFormat(LOCALE, { timeZone, timeZoneName }).formatToParts(moment)
  return partOf(parts, 'timeZoneName')
}

/** Значение части `formatToParts` по типу; без неё результат был бы неверным. */
function partOf(parts: Intl.DateTimeFormatPart[], type: Intl.DateTimeFormatPartTypes): string {
  const part = parts.find((p) => p.type === type)
  if (part === undefined) {
    throw new Error(`Intl не вернул часть «${type}»`)
  }
  return part.value
}
