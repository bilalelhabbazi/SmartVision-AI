import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, errorMessage } from '../api'
import { PageTitle } from '../components/PageTitle'
import { RiskTag } from '../components/RiskTag'
import { formatDate } from '../results'
import type { Session } from '../types'

const TYPE = { IMAGE: 'Photo', VIDEO: 'Vidéo', LIVE: 'Direct' }

function outcome(s: Session): string {
  if (s.status === 'EN_COURS') return `en cours, ${s.progress ?? 0} %`
  if (s.status === 'ECHEC') return 'échec'
  if (s.status === 'CREEE') return 'aucun fichier envoyé'
  if (s.totalDetections === 0) return 'aucun obstacle reconnu'
  return `${s.totalDetections} objet${s.totalDetections > 1 ? 's' : ''}`
}

export function HistoryPage() {
  const [items, setItems] = useState<Session[] | null>(null)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [error, setError] = useState('')

  const load = useCallback(async (p: number) => {
    setError('')
    try {
      const res = await api.sessions(p)
      setTotal(res.total)
      setPage(p)
      // Une analyse créée entre deux pages décale la liste : pas de doublon
      setItems((old) => {
        const kept = p === 0 ? [] : (old ?? [])
        return [...kept, ...res.items.filter((s) => !kept.some((k) => k.id === s.id))]
      })
    } catch (e) {
      setError(errorMessage(e))
    }
  }, [])
  useEffect(() => {
    load(0)
  }, [load])

  return (
    <>
      <PageTitle title="Historique" />
      {error && (
        <div role="alert" className="error">
          <p>{error}</p>
          <button type="button" onClick={() => load(items ? page + 1 : 0)}>
            Réessayer
          </button>
        </div>
      )}
      {!items && !error && <p className="note">Chargement…</p>}
      {items?.length === 0 && (
        <p>
          Aucune analyse pour le moment. <Link to="/">Analyser une photo ou une vidéo</Link>
        </p>
      )}
      {items && items.length > 0 && (
        <ul className="list">
          {items.map((s) => (
            <li key={s.id}>
              <Link to={`/analyses/${s.id}`} className="row">
                <span>
                  <strong>
                    {TYPE[s.type]}, {outcome(s)}
                  </strong>
                  <span className="date">{formatDate(s.startedAt)}</span>
                </span>
                {s.highestRisk && <RiskTag level={s.highestRisk} />}
              </Link>
            </li>
          ))}
        </ul>
      )}
      {items && (page + 1) * 20 < total && (
        <button type="button" onClick={() => load(page + 1)}>
          Afficher les suivantes
        </button>
      )}
    </>
  )
}
