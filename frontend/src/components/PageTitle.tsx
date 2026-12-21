import { type ReactNode, useEffect, useRef } from 'react'

/** Titre de page. Il reçoit le focus à l'ouverture, pour que le lecteur d'écran annonce la page. */
export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    document.title = `${title} – SmartVision`
  }, [title])
  useEffect(() => {
    window.scrollTo(0, 0)
    ref.current?.focus({ preventScroll: true })
  }, [])
  return (
    <h1 ref={ref} tabIndex={-1}>
      {children ?? title}
    </h1>
  )
}
