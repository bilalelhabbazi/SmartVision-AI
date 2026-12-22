import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api'
import { Boxes } from '../components/MediaView'
import { PageTitle } from '../components/PageTitle'
import { LiveConnection, type LiveEvent, type LiveResult } from '../live'
import { atLeast } from '../results'
import { speaker } from '../speech'
import { useApp } from '../state'

const MAX_RETRIES = 3
const RETRY_DELAY_MS = 1000
const VISIBILITY_REPEAT_MS = 5000

type Phase = 'arret' | 'demarrage' | 'actif' | 'reprise'
type Facing = 'environment' | 'user'

function cameraProblem(e: unknown): string {
  const name = e instanceof DOMException ? e.name : ''
  if (name === 'NotAllowedError') return "L'accès à la caméra est refusé. Autorisez-le dans les réglages du navigateur."
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'Cette caméra est introuvable.'
  if (name === 'NotReadableError') return 'La caméra est déjà utilisée par une autre application.'
  return "La caméra n'a pas pu démarrer."
}

export function LivePage() {
  const { prefs, announce } = useApp()
  const video = useRef<HTMLVideoElement>(null)
  const stream = useRef<MediaStream | null>(null)
  const connection = useRef<LiveConnection | null>(null)
  const sessionId = useRef<string | null>(null)
  const retries = useRef(0)
  const lastVisibilityWarning = useRef(0)
  const wakeLock = useRef<WakeLockSentinel | null>(null)
  const [phase, setPhase] = useState<Phase>('arret')
  const [facing, setFacing] = useState<Facing>('environment')
  const [result, setResult] = useState<LiveResult | null>(null)
  const [lastAlert, setLastAlert] = useState('')
  const [problem, setProblem] = useState<{ text: string; otherCamera: boolean } | null>(null)
  const [summary, setSummary] = useState<string | null>(null)
  const [latency, setLatency] = useState(0)
  const prefsRef = useRef(prefs)
  prefsRef.current = prefs

  const release = useCallback(() => {
    connection.current?.close()
    connection.current = null
    for (const track of stream.current?.getTracks() ?? []) track.stop()
    stream.current = null
    wakeLock.current?.release().catch(() => undefined)
    wakeLock.current = null
    setResult(null)
  }, [])

  const stop = useCallback(
    (message: string | null) => {
      release()
      setPhase('arret')
      if (sessionId.current) setSummary(sessionId.current)
      sessionId.current = null
      if (message) announce(message)
    },
    [release, announce],
  )

  const onEvent = useCallback(
    (e: LiveEvent) => {
      if (e.kind === 'ready') {
        if (retries.current > 0) announce('Analyse reprise.')
        else announce('Analyse démarrée.')
        retries.current = 0
        setPhase('actif')
        return
      }
      if (e.kind === 'result') {
        const r = e.result
        setResult(r)
        setLatency(Math.round(e.latencyMs))
        const p = prefsRef.current
        if (r.alert && atLeast(r.alert.level, p.minAlertLevel)) {
          setLastAlert(r.alert.message)
          if (p.alertsEnabled) speaker.alert(r.alert.message, r.alert.level)
          else announce(r.alert.message)
          if (p.vibrationEnabled && r.alert.level === 'ELEVE') navigator.vibrate?.([200, 100, 200])
        }
        const now = Date.now()
        if (r.visibility !== 'BONNE' && now - lastVisibilityWarning.current > VISIBILITY_REPEAT_MS) {
          lastVisibilityWarning.current = now
          if (p.alertsEnabled) speaker.alert('Image peu visible', 'MOYEN')
          else announce('Image peu visible')
        }
        return
      }
      // Connexion perdue
      connection.current = null
      setResult(null)
      if (e.reason === 'busy') {
        stop("Trop d'analyses en direct en même temps. Réessayez dans un moment.")
        return
      }
      if (retries.current === 0) announce('Analyse interrompue.')
      reconnect()
    },
    // reconnect est défini plus bas et ne change pas
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [announce, stop],
  )

  const connect = useCallback(
    (ticket: string) => {
      if (!video.current) return
      connection.current = new LiveConnection(ticket, video.current, onEvent)
    },
    [onEvent],
  )

  function reconnect() {
    if (retries.current >= MAX_RETRIES) {
      retries.current = 0
      stop('Service indisponible, utilisez votre aide habituelle.')
      return
    }
    retries.current += 1
    setPhase('reprise')
    window.setTimeout(async () => {
      const id = sessionId.current
      if (!id) return // arrêté entre-temps
      try {
        connect((await api.renewTicket(id)).streamTicket)
      } catch {
        if (sessionId.current) reconnect()
      }
    }, RETRY_DELAY_MS)
  }

  async function openCamera(side: Facing): Promise<MediaStream> {
    const media = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: side }, width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    })
    for (const track of stream.current?.getTracks() ?? []) track.stop()
    stream.current = media
    if (video.current) {
      video.current.srcObject = media
      await video.current.play().catch(() => undefined)
    }
    return media
  }

  async function start(side: Facing = facing) {
    speaker.unlock()
    setProblem(null)
    setSummary(null)
    setLastAlert('')
    if (!navigator.mediaDevices?.getUserMedia) {
      const text = 'La caméra demande une connexion sécurisée (adresse en https).'
      setProblem({ text, otherCamera: false })
      announce(text)
      return
    }
    setPhase('demarrage')
    try {
      await openCamera(side)
    } catch (e) {
      setPhase('arret')
      const text = cameraProblem(e)
      setProblem({ text, otherCamera: true })
      announce(`${text} Vous pouvez essayer l'autre caméra.`)
      return
    }
    try {
      const created = await api.createLiveSession()
      sessionId.current = created.session.id
      retries.current = 0
      wakeLock.current = (await navigator.wakeLock?.request('screen').catch(() => null)) ?? null
      connect(created.streamTicket)
    } catch {
      release()
      setPhase('arret')
      const text = 'Service indisponible, utilisez votre aide habituelle.'
      setProblem({ text, otherCamera: false })
      announce(text)
    }
  }

  async function switchCamera() {
    const side: Facing = facing === 'environment' ? 'user' : 'environment'
    setFacing(side)
    if (phase === 'arret') return
    try {
      await openCamera(side) // la session continue
      announce(side === 'user' ? 'Caméra avant.' : 'Caméra arrière.')
    } catch (e) {
      announce(cameraProblem(e))
    }
  }

  // Onglet masqué ou écran verrouillé : arrêt, puis annonce au retour (§ 5.5)
  useEffect(() => {
    let stoppedWhileHidden = false
    const onChange = () => {
      if (document.hidden && sessionId.current) {
        stoppedWhileHidden = true
        stop(null)
      } else if (!document.hidden && stoppedWhileHidden) {
        stoppedWhileHidden = false
        announce("L'analyse s'est arrêtée pendant votre absence. Appuyez sur Démarrer pour reprendre.")
      }
    }
    document.addEventListener('visibilitychange', onChange)
    return () => document.removeEventListener('visibilitychange', onChange)
  }, [stop, announce])

  useEffect(
    () => () => {
      release()
      speaker.stop()
    },
    [release],
  )

  const running = phase !== 'arret'
  return (
    <>
      <PageTitle title="Caméra en direct" />
      <button
        type="button"
        className={`live-toggle ${running ? 'live-on' : ''}`}
        onClick={() => (running ? stop('Analyse arrêtée.') : start())}
        disabled={phase === 'demarrage'}
      >
        {running ? "Arrêter l'analyse" : "Démarrer l'analyse"}
      </button>
      <p className="live-state" aria-hidden="true">
        {phase === 'demarrage' && 'Démarrage…'}
        {phase === 'reprise' && 'Analyse interrompue, nouvelle tentative…'}
        {phase === 'actif' && (lastAlert || 'Aucune alerte pour le moment.')}
      </p>
      {problem && (
        <div className="error">
          <p>{problem.text}</p>
          {problem.otherCamera && (
            <button
              type="button"
              onClick={() => {
                const side: Facing = facing === 'environment' ? 'user' : 'environment'
                setFacing(side)
                start(side)
              }}
            >
              Essayer l'autre caméra
            </button>
          )}
        </div>
      )}
      <div className="media live-view" hidden={!running}>
        <video ref={video} muted playsInline aria-hidden="true" />
        {result && result.detections.length > 0 && (
          <Boxes width={result.imageWidth} height={result.imageHeight} detections={result.detections} />
        )}
      </div>
      {running && (
        <div className="actions">
          <button type="button" onClick={switchCamera}>
            {facing === 'environment' ? 'Passer à la caméra avant' : 'Passer à la caméra arrière'}
          </button>
          {phase === 'actif' && <span className="note">Délai de réponse : {latency} ms</span>}
        </div>
      )}
      {summary && (
        <p>
          <Link to={`/analyses/${summary}`}>Voir le résumé de l'analyse</Link>
        </p>
      )}
      <p className="note">Le silence ne veut jamais dire que la voie est libre.</p>
    </>
  )
}
