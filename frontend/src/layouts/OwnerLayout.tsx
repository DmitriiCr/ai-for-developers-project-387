import { Link, NavLink, Outlet } from 'react-router'

// Раздел владельца со своей шапкой: docs/product-rules.md, «Владелец и роли», «Навигация».
export function OwnerLayout() {
  return (
    <>
      <header>
        <nav aria-label="Раздел владельца">
          {/* NavLink отмечает вкладку открытой страницы атрибутом aria-current="page". */}
          <NavLink to="/owner/bookings">Предстоящие встречи</NavLink>{' '}
          <NavLink to="/owner/event-types">Типы встреч</NavLink>
        </nav>
        <Link to="/">К записи</Link>
      </header>
      <Outlet />
    </>
  )
}
