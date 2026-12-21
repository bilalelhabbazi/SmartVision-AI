import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, setExpiredHandler } from './api'
import { speaker } from './speech'
import type { Preferences, User } from './types'

interface AppState {
  user: User | null
  prefs: Preferences
  loading: boolean
  /** Un seul canal à la fois : la voix de l'application, sinon le lecteur d'écran (§ 10.2). */
  announce: (text: string) => void
  enter: () => Promise<void>
  leave: () => void
  setUser: (u: User) => void
  setPrefs: (p: Preferences) => void
}

const DEFAULT_PREFS: Preferences = {
  language: 'fr-FR',
  speechRate: 1,
  volume: 1,
  alertsEnabled: true,
  vibrationEnabled: true,
  minAlertLevel: 'MOYEN',
}

const Context = createContext<AppState | null>(null)

export function useApp(): AppState {
  const state = useContext(Context)
  if (!state) throw new Error('AppProvider manquant')
  return state
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [prefs, setPrefsState] = useState(DEFAULT_PREFS)
  const [loading, setLoading] = useState(true)
  const [live, setLive] = useState({ text: '', id: 0 })

  const setPrefs = useCallback((p: Preferences) => {
    speaker.prefs = p
    setPrefsState(p)
  }, [])

  const enter = useCallback(async () => {
    const [me, saved] = await Promise.all([api.me(), api.preferences()])
    setPrefs(saved)
    setUser(me)
  }, [setPrefs])

  const leave = useCallback(() => {
    speaker.stop()
    setUser(null)
    setPrefs(DEFAULT_PREFS)
  }, [setPrefs])

  const announce = useCallback((text: string) => {
    const toReader = () => setLive((l) => ({ text, id: l.id + 1 }))
    if (speaker.prefs.alertsEnabled && speaker.supported) speaker.say(text, toReader)
    else toReader()
  }, [])

  useEffect(() => {
    setExpiredHandler(leave)
    api
      .resume()
      .then((ok) => (ok ? enter() : undefined))
      .catch(() => undefined) // serveur injoignable : la page de connexion le dira
      .finally(() => setLoading(false))
  }, [enter, leave])

  useEffect(() => {
    const unlock = () => speaker.unlock()
    window.addEventListener('pointerup', unlock, { once: true })
    window.addEventListener('keyup', unlock, { once: true })
    return () => {
      window.removeEventListener('pointerup', unlock)
      window.removeEventListener('keyup', unlock)
    }
  }, [])

  const value = useMemo(
    () => ({ user, prefs, loading, announce, enter, leave, setUser, setPrefs }),
    [user, prefs, loading, announce, enter, leave, setPrefs],
  )
  return (
    <Context value={value}>
      {children}
      <div role="status" className="sr-only">
        <span key={live.id}>{live.text}</span>
      </div>
    </Context>
  )
}
