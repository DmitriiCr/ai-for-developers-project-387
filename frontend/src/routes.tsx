import { Outlet, redirect, type RouteObject } from 'react-router'
import { GuestLayout } from './layouts/GuestLayout'
import { OwnerLayout } from './layouts/OwnerLayout'
import { OwnerProfileProvider } from './OwnerProfileProvider'
import { EventTypeCatalog } from './pages/EventTypeCatalog'
import { EventTypePage } from './pages/EventTypePage'
import { HomePage } from './pages/HomePage'
import { OwnerEventTypes } from './pages/OwnerEventTypes'
import { UpcomingBookings } from './pages/UpcomingBookings'

// Один массив маршрутов: точка входа строит из него браузерный маршрутизатор,
// тесты — маршрутизатор в памяти. Пути: docs/product-rules.md, «Владелец и роли».
export const routes: RouteObject[] = [
  {
    // Провайдер над всеми страницами: переходы его не пересоздают,
    // поэтому профиль владельца запрашивается один раз.
    element: (
      <OwnerProfileProvider>
        <Outlet />
      </OwnerProfileProvider>
    ),
    children: [
      {
        element: <GuestLayout />,
        children: [
          { path: '/', element: <HomePage /> },
          { path: '/book', element: <EventTypeCatalog /> },
          { path: '/book/:eventTypeId', element: <EventTypePage /> },
        ],
      },
      {
        path: '/owner',
        element: <OwnerLayout />,
        children: [
          { index: true, loader: () => redirect('/owner/bookings') },
          { path: 'bookings', element: <UpcomingBookings /> },
          { path: 'event-types', element: <OwnerEventTypes /> },
        ],
      },
    ],
  },
]
