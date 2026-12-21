import { type FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api, errorMessage } from '../api'
import { PageTitle } from '../components/PageTitle'
import { useApp } from '../state'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { enter } = useApp()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [visible, setVisible] = useState(false)
  const register = mode === 'register'

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const field = (name: string) => String(form.get(name) ?? '')
    setBusy(true)
    setError('')
    try {
      if (register) await api.register(field('username'), field('email'), field('password'))
      await api.login(field('email'), field('password'))
      await enter()
      if (register) navigate('/', { replace: true })
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <>
      <PageTitle title={register ? 'Créer un compte' : 'Se connecter'} />
      <form onSubmit={submit}>
        {register && (
          <label>
            Nom
            <input name="username" autoComplete="nickname" required minLength={3} maxLength={50} />
          </label>
        )}
        <label>
          E-mail
          <input name="email" type="email" autoComplete="email" required maxLength={254} />
        </label>
        <div className="field">
          <label htmlFor="password">Mot de passe</label>
          {register && <p id="password-help">Au moins 8 caractères.</p>}
          <div className="joined">
            <input
              id="password"
              name="password"
              type={visible ? 'text' : 'password'}
              autoComplete={register ? 'new-password' : 'current-password'}
              aria-describedby={register ? 'password-help' : undefined}
              required
              minLength={register ? 8 : undefined}
              maxLength={72}
            />
            <button type="button" aria-pressed={visible} onClick={() => setVisible(!visible)}>
              {visible ? 'Masquer' : 'Afficher'}
              <span className="sr-only"> le mot de passe</span>
            </button>
          </div>
        </div>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button type="submit" className="primary" disabled={busy}>
          {register ? 'Créer mon compte' : 'Se connecter'}
        </button>
      </form>
      <p>
        {register ? 'Déjà inscrit ? ' : 'Pas encore de compte ? '}
        <Link to={register ? '/' : '/inscription'}>{register ? 'Se connecter' : 'Créer un compte'}</Link>
      </p>
    </>
  )
}
