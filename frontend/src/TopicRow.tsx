/** Строка «Тема» в `<dl>` бронирования; если темы нет, строки нет. */
export function TopicRow({ topic }: { topic: string | undefined }) {
  if (topic === undefined || topic === '') {
    return null
  }
  return (
    <>
      <dt>Тема</dt>
      <dd className="topic-row">{topic}</dd>
    </>
  )
}
