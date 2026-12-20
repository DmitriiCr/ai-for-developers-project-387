import { Link } from 'react-router'

export function HomePage() {
  return (
    <main>
      <h1>Календарь звонков</h1>
      <p>
        Здесь можно записаться на звонок с владельцем календаря без регистрации: выберите тип
        встречи и удобное время.
      </p>
      <Link to="/book">Записаться</Link>
    </main>
  )
}
