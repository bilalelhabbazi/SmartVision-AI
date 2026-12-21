import { type FormEvent, useState } from 'react'
import { api, errorMessage } from '../api'
import { ConfirmButton } from '../components/ConfirmButton'
import { PageTitle } from '../components/PageTitle'
import { speaker } from '../speech'
import { useApp } from '../state'
import type { Preferences, RiskLevel } from '../types'

const LEVELS: [RiskLevel, string][] = [
  ['ELEVE', 'Dangers élevés seulement'],
  ['MOYEN', 'Dangers moyens et élevés'],
  ['FAIBLE', 'Tous les obstacles'],
]
const VOICES: [string, string][] = [
  ['fr-FR', 'Français (France)'],
  ['fr-BE', 'Français (Belgique)'],
  ['fr-CA', 'Français (Canada)'],
  ['fr-CH', 'Français (Suisse)'],
]

export function SettingsPage() {
  const { user, prefs, setPrefs, setUser, leave, announce } = useApp()
  const [draft, setDraft] = useState<Preferences>(prefs)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const [nameState, setNameState] = useState({ error: '', saved: false })

  const change = (part: Partial<Preferences>) => {
    setSaved(false)
    setDraft({ ...draft, ...part })
  }

  function test() {
    const active = speaker.prefs
    speaker.prefs = draft
    speaker.say('Voiture, devant, danger élevé.')
    speaker.prefs = active
  }

  async function save(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      setPrefs(await api.savePreferences(draft))
      setSaved(true)
      announce('Réglages enregistrés.')
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  async function rename(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    try {
      setUser(await api.rename(String(new FormData(e.currentTarget).get('username'))))
      setNameState({ error: '', saved: true })
      announce('Nom enregistré.')
    } catch (err) {
      setNameState({ error: errorMessage(err), saved: false })
    }
  }

  return (
    <>
      <PageTitle title="Réglages" />
      <form onSubmit={save}>
        <h2>Voix et alertes</h2>
        <label className="check">
          <input
            type="checkbox"
            checked={draft.alertsEnabled}
            onChange={(e) => change({ alertsEnabled: e.target.checked })}
          />
          Annoncer les résultats à voix haute
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={draft.vibrationEnabled}
            onChange={(e) => change({ vibrationEnabled: e.target.checked })}
          />
          Vibrer pour les dangers élevés, si l'appareil le permet
        </label>
        <fieldset>
          <legend>Obstacles à annoncer</legend>
          {LEVELS.map(([level, label]) => (
            <label key={level} className="check">
              <input
                type="radio"
                name="level"
                checked={draft.minAlertLevel === level}
                onChange={() => change({ minAlertLevel: level })}
              />
              {label}
            </label>
          ))}
        </fieldset>
        <label>
          Débit de la voix
          <input
            type="range"
            min={0.5}
            max={2}
            step={0.1}
            value={draft.speechRate}
            aria-valuetext={`${draft.speechRate.toLocaleString('fr-FR')} fois la vitesse normale`}
            onChange={(e) => change({ speechRate: Number(e.target.value) })}
          />
        </label>
        <label>
          Volume de la voix
          <input
            type="range"
            min={0}
            max={1}
            step={0.1}
            value={draft.volume}
            aria-valuetext={`${Math.round(draft.volume * 100)} %`}
            onChange={(e) => change({ volume: Number(e.target.value) })}
          />
        </label>
        <label>
          Accent
          <select value={draft.language} onChange={(e) => change({ language: e.target.value })}>
            {VOICES.map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div className="actions">
          <button type="button" onClick={test}>
            Tester la voix
          </button>
          <button type="submit" className="primary">
            Enregistrer
          </button>
        </div>
        {saved && <p className="success">Réglages enregistrés.</p>}
      </form>

      <section>
        <h2>Compte</h2>
        <p>{user?.email}</p>
        <form onSubmit={rename}>
          <label>
            Nom
            <input
              name="username"
              defaultValue={user?.username}
              autoComplete="nickname"
              required
              minLength={3}
              maxLength={50}
            />
          </label>
          {nameState.error && (
            <p role="alert" className="error">
              {nameState.error}
            </p>
          )}
          {nameState.saved && <p className="success">Nom enregistré.</p>}
          <button type="submit">Modifier le nom</button>
        </form>
        <div className="actions">
          <button
            type="button"
            onClick={async () => {
              await api.logout().catch(() => undefined)
              leave()
            }}
          >
            Se déconnecter
          </button>
          <ConfirmButton
            question="Supprimer votre compte ?"
            detail="Vos analyses, vos fichiers et vos réglages seront effacés. Cette action est définitive."
            confirm="Supprimer définitivement"
            onConfirm={async () => {
              await api.deleteAccount()
              leave()
            }}
          >
            Supprimer mon compte
          </ConfirmButton>
        </div>
      </section>
    </>
  )
}
