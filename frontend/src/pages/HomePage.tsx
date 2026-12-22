import { type ChangeEvent, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ApiError, api, errorMessage } from '../api'
import { PageTitle } from '../components/PageTitle'
import { useApp } from '../state'

const MB = 1024 * 1024
const LIMITS = {
  IMAGE: { size: 10, types: ['image/jpeg', 'image/png'], hint: 'une image JPEG ou PNG' },
  VIDEO: { size: 100, types: ['video/mp4', 'video/webm'], hint: 'une vidéo MP4 ou WebM' },
}
type Kind = keyof typeof LIMITS
interface Pick {
  kind: Kind
  file: File
  url: string
}

function check({ kind, file }: Pick): string | null {
  const { size, types, hint } = LIMITS[kind]
  if (file.type && !types.includes(file.type)) return `Format non pris en charge. Choisissez ${hint}.`
  if (file.size > size * MB) return `Fichier trop volumineux : ${size} Mo au maximum.`
  return null
}

function Tile({ kind, capture, title, detail, onPick }: {
  kind: Kind
  capture?: boolean
  title: string
  detail: string
  onPick: (kind: Kind, file: File) => void
}) {
  function pick(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    e.target.value = '' // permet de choisir deux fois le même fichier
    if (file) onPick(kind, file)
  }
  return (
    <label className={`tile ${capture ? 'tile-capture' : ''}`}>
      <input
        type="file"
        className="sr-only"
        accept={LIMITS[kind].types.join(',')}
        capture={capture ? 'environment' : undefined}
        onChange={pick}
      />
      <span className="tile-title">{title}</span>
      <span>{detail}</span>
    </label>
  )
}

export function HomePage() {
  const { announce } = useApp()
  const navigate = useNavigate()
  const [picked, setPicked] = useState<Pick | null>(null)
  const [error, setError] = useState<{ text: string; retry: boolean } | null>(null)
  const session = useRef<{ kind: Kind; id: string } | null>(null)
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])
  useEffect(() => {
    const url = picked?.url
    return () => {
      if (url) URL.revokeObjectURL(url)
    }
  }, [picked?.url])

  function fail(text: string, retry: boolean) {
    if (!mounted.current) return
    setError({ text, retry })
    announce(text)
  }

  async function analyze(p: Pick) {
    setError(null)
    const problem = check(p)
    if (problem) {
      setPicked(null)
      fail(problem, false)
      return
    }
    setPicked(p)
    announce('Analyse en cours.')
    try {
      // Après une panne, la même session sert au nouvel essai
      if (session.current?.kind !== p.kind) {
        session.current = { kind: p.kind, id: (await api.createSession(p.kind)).id }
      }
      const { id } = session.current
      await api.upload(id, p.file)
      session.current = null
      if (mounted.current) navigate(`/analyses/${id}`, { state: { fresh: true } })
    } catch (e) {
      const outage = !(e instanceof ApiError) || e.status === 0 || e.status >= 500
      // Coupure pendant l'envoi : le serveur a peut-être déjà le fichier, donc nouvelle session
      if (!(e instanceof ApiError && e.status === 503)) session.current = null
      if (!outage) setPicked(null)
      fail(errorMessage(e), outage)
    }
  }

  const pick = (kind: Kind, file: File) => analyze({ kind, file, url: URL.createObjectURL(file) })
  const busy = picked !== null && !error

  return (
    <>
      <PageTitle title="Nouvelle analyse" />
      {error && (
        <div className="error">
          <p>{error.text}</p>
          {error.retry && picked && (
            <button type="button" className="primary" onClick={() => analyze(picked)}>
              Réessayer
            </button>
          )}
        </div>
      )}
      {busy ? (
        <div className="working">
          {picked.kind === 'IMAGE' ? (
            <img src={picked.url} alt="Photo en cours d'analyse" />
          ) : (
            <video src={picked.url} muted playsInline aria-label="Vidéo en cours d'envoi" />
          )}
          <p className="big">{picked.kind === 'IMAGE' ? 'Analyse en cours…' : 'Envoi de la vidéo…'}</p>
        </div>
      ) : (
        <div className="tiles">
          <Link to="/direct" className="tile tile-live">
            <span className="tile-title">Caméra en direct</span>
            <span>Annonce les obstacles pendant que vous marchez</span>
          </Link>
          <Tile kind="IMAGE" capture title="Prendre une photo" detail="Avec l'appareil photo" onPick={pick} />
          <Tile kind="IMAGE" title="Choisir une photo" detail="JPEG ou PNG, 10 Mo au maximum" onPick={pick} />
          <Tile kind="VIDEO" title="Choisir une vidéo" detail="MP4 ou WebM, 2 minutes et 100 Mo au maximum" onPick={pick} />
        </div>
      )}
      <p className="note">Le silence ne veut jamais dire que la voie est libre.</p>
    </>
  )
}
