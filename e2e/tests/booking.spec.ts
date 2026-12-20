import { expect, test, type Page } from '@playwright/test'
import { FIRST_WINDOW_DAY } from '../reference.js'

// Полный сценарий из README.md на настоящем сервере: без подмены API и без page.route.
// Сервер один на прогон, поэтому у каждого теста свой тип встречи и свой день,
// а проверки не рассчитывают на пустые списки.
// Пояс браузера — America/New_York, пояс сервера — Asia/Tokyo (playwright.config.ts):
// время на страницах всё равно московское (docs/product-rules.md, «Время и часовой пояс»).

const MOSCOW = 'Москва, стандартное время (GMT+3)'

test('владелец создаёт тип встречи, гость записывается, владелец видит встречу', async ({
  page,
}) => {
  // Владелец создаёт тип встречи на 60 минут.
  await page.goto('/owner/event-types')
  await page.getByRole('textbox', { name: 'Идентификатор' }).fill('e2e-consultation')
  await page.getByRole('textbox', { name: 'Название' }).fill('Консультация e2e')
  await page.getByRole('textbox', { name: 'Описание' }).fill('Разбор задачи')
  await page.getByRole('combobox', { name: 'Длительность' }).selectOption('60')
  await page.getByRole('button', { name: 'Создать' }).click()
  await expect(
    page
      .getByRole('list', { name: 'Типы встреч' })
      .getByRole('heading', { name: 'Консультация e2e' }),
  ).toBeVisible()

  // Гость: Главная → Каталог типов встреч → Страница типа встречи.
  await page.goto('/')
  await expect(page.getByText('Дмитрий · запись на звонок')).toBeVisible()
  await page.getByRole('link', { name: 'Записаться' }).click()
  await expect(page).toHaveURL('/book')
  await expect(page.getByRole('heading', { level: 1, name: 'Каталог типов встреч' })).toBeVisible()
  await page.getByRole('link', { name: 'Консультация e2e' }).click()
  await expect(page).toHaveURL('/book/e2e-consultation')

  // Окно записи начинается с дня застывшего «сейчас» сервера, а не с сегодняшнего дня.
  const days = page.getByRole('list', { name: 'Дни окна записи' })
  await expect(days.getByRole('button').first()).toHaveText(FIRST_WINDOW_DAY)

  // День и слот: 10:00 по Москве — 02:00 в поясе браузера и 16:00 в поясе сервера.
  await days.getByRole('button', { name: 'понедельник, 14 декабря' }).click()
  await expect(page).toHaveURL('/book/e2e-consultation?date=2026-12-14')
  await expect(page.getByText(`Время по поясу владельца: ${MOSCOW}`)).toBeVisible()
  const slot = slotButton(page, '10:00')
  await expect(slot.locator('time')).toHaveAttribute('datetime', '2026-12-14T07:00:00Z')
  await slot.click()

  // Имя и email → подтверждение.
  const form = page.getByRole('form', { name: 'Запись на звонок' })
  await form.getByRole('textbox', { name: 'Имя' }).fill('Анна Гостева')
  await form.getByRole('textbox', { name: 'Email' }).fill('anna@example.com')
  await form.getByRole('button', { name: 'Записаться' }).click()
  const confirmation = page.getByRole('region', { name: 'Вы записаны' })
  await expect(confirmation.locator('dd')).toHaveText([
    'Консультация e2e',
    'понедельник, 14 декабря',
    `10:00–11:00, ${MOSCOW}`,
    'Анна Гостева',
    'anna@example.com',
  ])

  // Владелец видит встречу в Предстоящих встречах.
  await page.getByRole('link', { name: 'Для владельца' }).click()
  await expect(page).toHaveURL('/owner/bookings')
  const meeting = page
    .getByRole('list', { name: 'Встречи' })
    .getByRole('listitem')
    .filter({ has: page.getByRole('heading', { name: 'Консультация e2e' }) })
  await expect(meeting.locator('dd')).toHaveText([
    'понедельник, 14 декабря',
    `10:00–11:00, ${MOSCOW}`,
    'Анна Гостева',
    'anna@example.com',
  ])
})

test('слот заняли, пока гость заполнял форму: «Это время уже занято» на том же дне', async ({
  page,
  request,
}) => {
  const created = await request.post('/api/owner/event-types', {
    data: { id: 'e2e-conflict', title: 'Разбор конфликта', description: '', durationMinutes: 30 },
  })
  expect(created.status()).toBe(201)

  // Гость открыл вторник, выбрал 10:00 и заполнил форму.
  await page.goto('/book/e2e-conflict?date=2026-12-15')
  await slotButton(page, '10:00').click()
  const form = page.getByRole('form', { name: 'Запись на звонок' })
  await form.getByRole('textbox', { name: 'Имя' }).fill('Борис Гостев')
  await form.getByRole('textbox', { name: 'Email' }).fill('boris@example.com')

  // Тем временем тот же слот занимает другой клиент API.
  const taken = await request.post('/api/bookings', {
    data: {
      eventTypeId: 'e2e-conflict',
      start: '2026-12-15T07:00:00Z',
      guestName: 'Другой гость',
      guestEmail: 'other@example.com',
    },
  })
  expect(taken.status()).toBe(201)

  const conflict = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/bookings') && response.request().method() === 'POST',
  )
  await form.getByRole('button', { name: 'Записаться' }).click()
  expect((await conflict).status()).toBe(409)

  await expect(page.getByRole('alert')).toHaveText('Это время уже занято')
  await expect(page).toHaveURL('/book/e2e-conflict?date=2026-12-15')
  await expect(
    page
      .getByRole('list', { name: 'Дни окна записи' })
      .getByRole('button', { name: 'вторник, 15 декабря' }),
  ).toHaveAttribute('aria-pressed', 'true')
  // Слоты дня запрошены заново: занятого 10:00–10:30 нет, соседние встык остались.
  await expect(slotButton(page, '10:30')).toBeVisible()
  await expect(slotButton(page, '09:30')).toBeVisible()
  await expect(slotButton(page, '10:00')).toHaveCount(0)
  await expect(page.getByRole('form', { name: 'Запись на звонок' })).toHaveCount(0)
})

function slotButton(page: Page, time: string) {
  return page
    .getByRole('list', { name: 'Свободное время' })
    .getByRole('button', { name: time, exact: true })
}
