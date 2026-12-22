import { type RefObject, useEffect, useState } from 'react'
import { api } from '../api'
import { nameOf } from '../results'
import type { Detection, SessionDetail } from '../types'

/** Boîtes masquées au lecteur d'écran : la liste des obstacles donne la même information. */
export function Boxes({ width, height, detections }: { width: number; height: number; detections: Detection[] }) {
  const unit = Math.max(width, height) / 100
  return (
    <svg className="boxes" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      {[...detections].reverse().map((d, i) => {
        const [x1, y1, x2, y2] = d.bbox
        const text = nameOf(d.class)
        const label = { w: (text.length * 1.75 + 1.6) * unit, h: 4 * unit }
        const lx = Math.min(x1, width - label.w)
        const ly = Math.max(0, y1 - label.h)
        return (
          <g key={i} className={`box risk-${d.riskLevel}`}>
            <rect x={x1} y={y1} width={x2 - x1} height={y2 - y1} strokeWidth={unit * 0.6} className="box-edge" />
            <rect x={x1} y={y1} width={x2 - x1} height={y2 - y1} strokeWidth={unit * 0.35} className="box-line" />
            <rect x={lx} y={ly} width={label.w} height={label.h} className="box-label" />
            <text x={lx + unit * 0.8} y={ly + unit * 3} fontSize={unit * 3}>
              {text}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

interface Props {
  detail: SessionDetail
  /** Objets à encadrer. Pour une vidéo : celui que l'utilisateur a choisi. */
  shown: Detection[]
  video: RefObject<HTMLVideoElement | null>
  onTime: (ms: number) => void
  onPlay: () => void
}

export function MediaView({ detail, shown, video, onTime, onPlay }: Props) {
  const { id, type } = detail.session
  const [url, setUrl] = useState<string | null>(null)
  const [missing, setMissing] = useState(false)

  useEffect(() => {
    let created: string | null = null
    let cancelled = false
    api
      .media(id)
      .then((blob) => {
        if (cancelled) return
        created = URL.createObjectURL(blob)
        setUrl(created)
      })
      .catch(() => !cancelled && setMissing(true))
    return () => {
      cancelled = true
      if (created) URL.revokeObjectURL(created)
    }
  }, [id])

  if (missing) return <p className="note">Le fichier n'est plus disponible. Les fichiers sont effacés après 30 jours.</p>
  if (!url) return <p className="note">Chargement du fichier…</p>
  return (
    <div className="media">
      {type === 'VIDEO' ? (
        <video
          ref={video}
          src={url}
          controls
          muted
          playsInline
          aria-label="Vidéo analysée. La lecture prononce les alertes."
          onTimeUpdate={(e) => onTime(e.currentTarget.currentTime * 1000)}
          onPlay={onPlay}
        />
      ) : (
        <img src={url} alt="Photo analysée. Les obstacles sont décrits dans la liste." />
      )}
      {detail.imageWidth && detail.imageHeight && shown.length > 0 && (
        <Boxes width={detail.imageWidth} height={detail.imageHeight} detections={shown} />
      )}
    </div>
  )
}
