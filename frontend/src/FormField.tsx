import { useId, type ReactNode } from 'react'

type ControlProps = { id: string; 'aria-invalid': boolean; 'aria-describedby'?: string }

/** Подпись, поле и текст ошибки под ним; ошибка связана с полем через aria-describedby. */
export function FormField({
  label,
  error,
  children,
}: {
  label: string
  error: string | undefined
  children: (props: ControlProps) => ReactNode
}) {
  const id = useId()
  const errorId = `${id}-error`

  return (
    <p>
      <label htmlFor={id}>{label}</label>
      {children({
        id,
        'aria-invalid': error !== undefined,
        'aria-describedby': error === undefined ? undefined : errorId,
      })}
      {error !== undefined && <span id={errorId}>{error}</span>}
    </p>
  )
}
