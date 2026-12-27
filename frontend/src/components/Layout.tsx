import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router'
import { useApp } from '../state'

export function Layout({ children }: { children: ReactNode }) {
  const { user } = useApp()
  return (
    <>
      <a className="skip" href="#contenu">
        Aller au contenu
      </a>
      <header>
        <Link to="/" className="brand">
          SmartVision
        </Link>
        {user && (
          <nav aria-label="Menu principal">
            <NavLink to="/" end>
              Analyser
            </NavLink>
            <NavLink to="/historique">Historique</NavLink>
            <NavLink to="/reglages">Réglages</NavLink>
            {user.role === 'ADMIN' && <NavLink to="/administration">Administration</NavLink>}
          </nav>
        )}
      </header>
      <main id="contenu" tabIndex={-1}>
        {children}
      </main>
    </>
  )
}
