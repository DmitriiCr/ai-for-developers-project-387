import { Link, Outlet } from 'react-router'
import { useOwnerProfile } from '../owner-profile'

// Страницы гостя с общей шапкой: docs/product-rules.md, «Владелец и роли», «Навигация».
export function GuestLayout() {
  return (
    <>
      <GuestHeader />
      <Outlet />
    </>
  )
}

function GuestHeader() {
  const profile = useOwnerProfile()

  return (
    <header>
      {/* Пока профиль не загружен или не загрузился, шапка без имени и без ошибки. */}
      {profile.status === 'loaded' && <p>{profile.profile.name} · запись на звонок</p>}
      <Link to="/owner">Для владельца</Link>
    </header>
  )
}
