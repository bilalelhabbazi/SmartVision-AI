import { type FormEvent, useCallback, useEffect, useState } from 'react'
import { api, errorMessage } from '../api'
import { ConfirmButton } from '../components/ConfirmButton'
import { PageTitle } from '../components/PageTitle'
import { nameOf, RISK_LABEL } from '../results'
import { useApp } from '../state'
import type { Account, DayStats, ServicesState, Stats } from '../types'

const PERIODS = [7, 30, 90]
const PAGE_SIZE = 20
const number = (n: number) => n.toLocaleString('fr-FR')
const day = (iso: string, month: 'short' | 'long' = 'short') =>
  new Date(`${iso}T12:00:00`).toLocaleDateString('fr-FR', { day: 'numeric', month })
const total = (d: DayStats) => d.image + d.video + d.live
const count = (n: number, one: string, many = `${one}s`) => `${number(n)} ${n > 1 ? many : one}`

function Failure({ text, retry }: { text: string; retry: () => void }) {
  return (
    <div role="alert" className="error">
      <p>{text}</p>
      <button type="button" onClick={retry}>
        Réessayer
      </button>
    </div>
  )
}

function Services() {
  const [state, setState] = useState<ServicesState | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(async () => {
    setError('')
    try {
      setState(await api.adminServices())
    } catch (e) {
      setState(null)
      setError(errorMessage(e))
    }
  }, [])
  useEffect(() => {
    load()
  }, [load])

  return (
    <section>
      <h2>État des services</h2>
      {error && <Failure text={error} retry={load} />}
      {state && (
        <>
          <p>Application et base de données : en marche.</p>
          <p className={state.aiAvailable ? undefined : 'error'}>
            {state.aiAvailable
              ? `Détection : en marche, modèle ${state.modelVersion}.`
              : 'Détection : arrêtée. Les analyses échouent pour tous les utilisateurs.'}
          </p>
          <button type="button" onClick={load}>
            Vérifier à nouveau
          </button>
        </>
      )}
    </section>
  )
}

/** Barres décoratives pour le lecteur d'écran : le tableau qui suit donne les mêmes chiffres. */
function DaysChart({ days }: { days: DayStats[] }) {
  const [shown, setShown] = useState<DayStats | null>(null)
  const max = Math.max(1, ...days.map(total))
  const first = days[0]
  const last = days.at(-1)
  return (
    <div className="chart" aria-hidden="true">
      <p className="chart-reading">
        {shown
          ? `${day(shown.date, 'long')} : ${count(total(shown), 'analyse')}${shown.failed ? `, dont ${count(shown.failed, 'échec')}` : ''}`
          : `Maximum : ${count(max, 'analyse')} en un jour`}
      </p>
      <div className="bars" onPointerLeave={() => setShown(null)}>
        {days.map((d) => (
          <span key={d.date} onPointerEnter={() => setShown(d)} onPointerDown={() => setShown(d)}>
            <i style={{ height: `${(total(d) / max) * 100}%` }} />
          </span>
        ))}
      </div>
      <p className="chart-ends">
        <span>{first && day(first.date)}</span>
        <span>{last && day(last.date)}</span>
      </p>
    </div>
  )
}

function StatsView({ stats }: { stats: Stats }) {
  const sum = stats.perDay.reduce((n, d) => n + total(d), 0)
  const failed = stats.perDay.reduce((n, d) => n + d.failed, 0)
  const top = Math.max(1, ...stats.classes.map((c) => c.count))
  const used = stats.perDay.filter((d) => total(d) > 0).reverse()
  return (
    <>
      <dl className="figures">
        <div>
          <dt>Analyses</dt>
          <dd>{number(sum)}</dd>
        </div>
        <div>
          <dt>Échecs</dt>
          <dd>{number(failed)}</dd>
        </div>
        <div>
          <dt>Utilisateurs actifs</dt>
          <dd>{number(stats.users.active)}</dd>
        </div>
        <div>
          <dt>Comptes, au total</dt>
          <dd>{number(stats.users.total)}</dd>
        </div>
      </dl>
      {sum === 0 ? (
        <p>Aucune analyse sur cette période.</p>
      ) : (
        <>
          <h3>Analyses par jour</h3>
          <DaysChart days={stats.perDay} />
          <details>
            <summary>Tableau des analyses par jour</summary>
            <table>
              <caption className="sr-only">Analyses par jour. Les jours sans analyse ne sont pas listés.</caption>
              <thead>
                <tr>
                  <th scope="col">Jour</th>
                  <th scope="col">Photos</th>
                  <th scope="col">Vidéos</th>
                  <th scope="col">Directs</th>
                  <th scope="col">Échecs</th>
                </tr>
              </thead>
              <tbody>
                {used.map((d) => (
                  <tr key={d.date}>
                    <th scope="row">{day(d.date)}</th>
                    <td>{number(d.image)}</td>
                    <td>{number(d.video)}</td>
                    <td>{number(d.live)}</td>
                    <td>{number(d.failed)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}
      {stats.classes.length > 0 && (
        <table>
          <caption>Obstacles les plus reconnus</caption>
          <thead>
            <tr>
              <th scope="col">Obstacle</th>
              <th scope="col">Objets</th>
            </tr>
          </thead>
          <tbody>
            {stats.classes.map((c) => (
              <tr key={c.name}>
                <th scope="row">
                  {nameOf(c.name)}
                  <i className="bar" style={{ width: `${(c.count / top) * 100}%` }} />
                </th>
                <td>{number(c.count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {stats.alerts.length > 0 && (
        <>
          <h3>Alertes</h3>
          <ul>
            {stats.alerts.map((a) => (
              <li key={a.name}>
                {RISK_LABEL[a.name].replace('danger', 'Danger')} : {number(a.count)}
              </li>
            ))}
          </ul>
        </>
      )}
      {stats.models.length > 0 && (
        <>
          <h3>Modèles utilisés</h3>
          <ul>
            {stats.models.map((m) => (
              <li key={m.version}>
                {m.version} : {count(m.sessions, 'analyse')}
                {m.avgLatencyMs != null && `, ${number(Math.round(m.avgLatencyMs))} ms par image en moyenne`}
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}

function Statistics() {
  const [days, setDays] = useState(30)
  const [attempt, setAttempt] = useState(0)
  const [stats, setStats] = useState<Stats | null>(null)
  const [error, setError] = useState('')
  // `attempt` sert seulement à relancer la demande
  useEffect(() => {
    let current = true // la réponse d'une ancienne période ne remplace pas la nouvelle
    setError('')
    api.adminStats(days).then(
      (s) => current && setStats(s),
      (e) => current && setError(errorMessage(e)),
    )
    return () => {
      current = false
    }
  }, [days, attempt])

  return (
    <section>
      <h2>Statistiques</h2>
      <p className="note">Totaux de tous les comptes réunis. Les photos et les vidéos ne sont jamais visibles ici.</p>
      <label className="field">
        Période
        <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
          {PERIODS.map((p) => (
            <option key={p} value={p}>
              {p} derniers jours
            </option>
          ))}
        </select>
      </label>
      {error && <Failure text={error} retry={() => setAttempt((n) => n + 1)} />}
      {!stats && !error && <p className="note">Chargement…</p>}
      {stats && !error && <StatsView stats={stats} />}
    </section>
  )
}

function Accounts() {
  const { announce } = useApp()
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [attempt, setAttempt] = useState(0)
  const [data, setData] = useState<{ items: Account[]; total: number } | null>(null)
  const [error, setError] = useState('')
  // `attempt` sert seulement à relancer la demande
  useEffect(() => {
    let current = true
    setError('')
    api.adminUsers(search, page, PAGE_SIZE).then(
      (d) => current && setData(d),
      (e) => current && setError(errorMessage(e)),
    )
    return () => {
      current = false
    }
  }, [search, page, attempt])

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setPage(0)
    setSearch(String(new FormData(e.currentTarget).get('search')).trim())
  }

  async function setEnabled(account: Account, enabled: boolean) {
    const updated = await api.adminSetEnabled(account.id, enabled)
    setData((d) => d && { ...d, items: d.items.map((a) => (a.id === updated.id ? updated : a)) })
    announce(`Compte de ${account.username} ${enabled ? 'réactivé' : 'désactivé'}.`)
  }

  return (
    <section>
      <h2>Comptes</h2>
      <form role="search" onSubmit={submit}>
        <label>
          Nom ou e-mail
          <input name="search" type="search" maxLength={254} autoComplete="off" />
        </label>
        <button type="submit">Rechercher</button>
      </form>
      {error && <Failure text={error} retry={() => setAttempt((n) => n + 1)} />}
      {data && (
        <>
          <p role="status" className="note">
            {data.total === 0 ? 'Aucun compte trouvé.' : count(data.total, 'compte')}
            {data.total > PAGE_SIZE && `, page ${page + 1} sur ${Math.ceil(data.total / PAGE_SIZE)}`}
          </p>
          <ul className="list">
            {data.items.map((a) => (
              <li key={a.id} className="row">
                <span className="account">
                  <strong>{a.username}</strong>
                  {a.role === 'ADMIN' && ', administrateur'}
                  {!a.enabled && ', désactivé'}
                  <span className="date">{a.email}</span>
                  <span className="date">
                    Créé le {new Date(a.createdAt).toLocaleDateString('fr-FR', { dateStyle: 'long' })}
                  </span>
                </span>
                {a.role !== 'ADMIN' &&
                  (a.enabled ? (
                    <ConfirmButton
                      label={`Désactiver le compte de ${a.username}, ${a.email}`}
                      question={`Désactiver le compte de ${a.username} ?`}
                      detail="Cette personne sera déconnectée et ne pourra plus utiliser l'application. Ses données sont conservées et le compte peut être réactivé."
                      confirm="Désactiver le compte"
                      onConfirm={() => setEnabled(a, false)}
                    >
                      Désactiver
                    </ConfirmButton>
                  ) : (
                    <button
                      type="button"
                      aria-label={`Réactiver le compte de ${a.username}, ${a.email}`}
                      onClick={() => setEnabled(a, true).catch((e) => setError(errorMessage(e)))}
                    >
                      Réactiver
                    </button>
                  ))}
              </li>
            ))}
          </ul>
          {data.total > PAGE_SIZE && (
            <div className="actions">
              <button type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>
                Page précédente
              </button>
              <button
                type="button"
                disabled={(page + 1) * PAGE_SIZE >= data.total}
                onClick={() => setPage(page + 1)}
              >
                Page suivante
              </button>
            </div>
          )}
        </>
      )}
    </section>
  )
}

export function AdminPage() {
  return (
    <>
      <PageTitle title="Administration" />
      <Services />
      <Statistics />
      <Accounts />
    </>
  )
}
