import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { ApiError, api, errorMessage } from '../api'
import { ConfirmButton } from '../components/ConfirmButton'
import { MediaView } from '../components/MediaView'
import { PageTitle } from '../components/PageTitle'
import { RiskTag } from '../components/RiskTag'
import { atLeast, formatDate, formatTime, groupDetections, NOT_CLEAR, spokenSummary } from '../results'
import { speaker } from '../speech'
import { useApp } from '../state'
import type { Detection, SessionDetail } from '../types'

const POLL_MS = 1000
const count = (n: number, word: string) => `${n} ${word}${n > 1 ? 's' : ''}`

export function SessionPage() {
  const { id = '' } = useParams()
  const { prefs, announce } = useApp()
  const fresh = useRef(Boolean(useLocation().state?.fresh))
  const [detail, setDetail] = useState<SessionDetail | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let timer: number | undefined
    let cancelled = false
    let halfway = false
    async function load() {
      try {
        const d = await api.session(id)
        if (cancelled) return
        setDetail(d)
        setError('')
        const { status, progress = 0, errorMessage: reason } = d.session
        if (status === 'EN_COURS') {
          if (progress >= 50 && !halfway) {
            halfway = true
            announce('Analyse à moitié terminée.')
          }
          timer = window.setTimeout(load, POLL_MS)
        } else if (fresh.current) {
          fresh.current = false
          announce(status === 'ECHEC' ? (reason ?? "L'analyse a échoué.") : spokenSummary(d, prefs.minAlertLevel))
          if (prefs.vibrationEnabled && d.session.highestRisk === 'ELEVE') navigator.vibrate?.([200, 100, 200])
        }
      } catch (e) {
        if (cancelled) return
        setError(errorMessage(e))
        // Coupure passagère : nouvel essai. Une session introuvable le reste.
        if (!(e instanceof ApiError) || e.status === 0 || e.status >= 500) timer = window.setTimeout(load, 3 * POLL_MS)
      }
    }
    load()
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [id, announce, prefs])
  useEffect(() => () => speaker.stop(), [])

  if (!detail) {
    return error ? (
      <>
        <PageTitle title="Analyse introuvable" />
        <p role="alert" className="error">
          {error}
        </p>
        <Link to="/historique">Voir l'historique</Link>
      </>
    ) : (
      <p className="note">Chargement…</p>
    )
  }

  const { session } = detail
  return (
    <>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {session.status === 'EN_COURS' && (
        <>
          <PageTitle title="Analyse en cours" />
          <label>
            {session.progress ?? 0} %
            <progress max={100} value={session.progress ?? 0} />
          </label>
          <p>Vous pouvez quitter cette page : le résultat sera dans l'historique.</p>
        </>
      )}
      {session.status === 'ECHEC' && (
        <>
          <PageTitle title="L'analyse a échoué" />
          <p className="error">{session.errorMessage}</p>
        </>
      )}
      {session.status === 'CREEE' && <PageTitle title="Aucun fichier envoyé" />}
      {session.status === 'TERMINEE' && <Result detail={detail} />}
      <Footer detail={detail} />
    </>
  )
}

function Result({ detail }: { detail: SessionDetail }) {
  const { prefs, announce } = useApp()
  const { session, detections, alerts } = detail
  const groups = groupDetections(detections)
  const isVideo = session.type === 'VIDEO'
  const video = useRef<HTMLVideoElement>(null)
  const lastTime = useRef(0)
  const [selected, setSelected] = useState<Detection | null>(null)
  const top = groups[0]

  /** Prononce les alertes au fil de la lecture. Un saut dans la vidéo n'en déclenche aucune. */
  function onTime(ms: number) {
    const from = lastTime.current
    lastTime.current = ms
    if (video.current?.paused || ms <= from || ms - from > 1500) return
    for (const a of alerts) {
      const at = a.timeMs ?? 0
      if (at > from && at <= ms && atLeast(a.level, prefs.minAlertLevel)) speaker.alert(a.message, a.level)
    }
  }

  function show(d: Detection) {
    if (!video.current) return
    video.current.pause()
    video.current.currentTime = (d.timeMs ?? 0) / 1000
    setSelected(d)
    video.current.scrollIntoView({ block: 'nearest' })
  }

  return (
    <>
      <PageTitle title={top ? top.text : 'Aucun obstacle reconnu'}>
        {top ? (
          <>
            {top.text}
            <span className="sr-only">, </span>
            <RiskTag level={top.level} />
          </>
        ) : undefined}
      </PageTitle>
      {!top && <p className="big">{NOT_CLEAR}</p>}
      <div className="actions">
        <button type="button" onClick={() => announce(spokenSummary(detail, prefs.minAlertLevel))}>
          Réécouter
        </button>
        <Link to="/" className="button primary">
          Nouvelle analyse
        </Link>
      </div>
      {session.type !== 'LIVE' && (
      <MediaView
        detail={detail}
        shown={isVideo ? (selected ? [selected] : []) : detections}
        video={video}
        onTime={onTime}
        onPlay={() => setSelected(null)}
      />
      )}
      {groups.length > 0 && (
        <section>
          <h2>Obstacles repérés</h2>
          <ul className="list">
            {groups.map((g) => (
              <li key={g.key}>
                <div className="row">
                  <strong>
                    {g.text}
                    {g.items.length > 1 && ` (${g.items.length})`}
                  </strong>
                  <RiskTag level={g.level} />
                </div>
                {isVideo && (
                  <div className="moments">
                    {g.items.map((d) => (
                      <button key={d.trackId} type="button" onClick={() => show(d)}>
                        Voir à {formatTime(d.timeMs ?? 0)}
                        <span className="sr-only"> : {g.text}</span>
                      </button>
                    ))}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      {isVideo && alerts.length > 0 && (
        <section>
          <h2>Alertes de la vidéo</h2>
          <ol className="timeline">
            {alerts.map((a, i) => (
              <li key={`${a.timeMs}-${i}`}>
                <time>{formatTime(a.timeMs ?? 0)}</time> {a.message} <RiskTag level={a.level} />
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  )
}

function Footer({ detail }: { detail: SessionDetail }) {
  const navigate = useNavigate()
  const { session, alerts } = detail
  return (
    <footer>
      <p className="note">
        {formatDate(session.startedAt)}.
        {session.status === 'TERMINEE' &&
          ` ${count(session.totalDetections, 'objet')}, ${count(alerts.length, 'alerte')}.`}
      </p>
      <ConfirmButton
        question="Supprimer cette analyse ?"
        detail="Le résultat et le fichier seront effacés définitivement."
        confirm="Supprimer"
        onConfirm={async () => {
          await api.deleteSession(session.id)
          navigate('/historique', { replace: true })
        }}
      >
        Supprimer cette analyse
      </ConfirmButton>
    </footer>
  )
}
