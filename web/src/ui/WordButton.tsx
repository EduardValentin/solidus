import type { ComponentProps } from 'react'

/** A name that does something when pressed, set as the words around it and underlined so that it shows. */
export function WordButton(props: Omit<ComponentProps<'button'>, 'className' | 'type'>) {
  return (
    <button
      type="button"
      className="hit inline-flex items-center rounded-control text-left font-medium underline decoration-quiet decoration-dotted underline-offset-4 hover:text-accent"
      {...props}
    />
  )
}
