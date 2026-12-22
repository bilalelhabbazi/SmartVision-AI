import type { Alert, Detection } from './types'

/** Réponse du service IA pour une image (docs/api/websocket.md). */
export interface LiveResult {
  type: 'result'
  frameId: number
  imageWidth: number
  imageHeight: number
  inferenceMs: number
  visibility: 'BONNE' | 'SOMBRE' | 'FLOUE'
  detections: Detection[]
  alert: Alert | null
}

export type LiveEvent =
  | { kind: 'ready' }
  | { kind: 'result'; result: LiveResult; latencyMs: number }
  | { kind: 'lost'; reason: 'timeout' | 'closed' | 'busy' }

/** Sans réponse pendant 2 secondes, l'analyse est considérée comme interrompue (§ 5.5). */
export const NO_RESULT_MS = 2000
const MAX_SIDE = 640
const JPEG_QUALITY = 0.7
const MIN_INTERVAL_MS = 100

export function socketUrl(): string {
  return `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/detect`
}

/**
 * Une connexion au service IA. Une seule image à la fois est en route : la suivante part
 * dès la réponse, ce qui donne toujours l'image la plus récente sans accumuler de retard.
 */
export class LiveConnection {
  private ws: WebSocket
  private canvas = document.createElement('canvas')
  private frameId = 0
  private sentAt = 0
  private watchdog: number | undefined
  private next: number | undefined
  private closed = false

  constructor(
    ticket: string,
    private video: HTMLVideoElement,
    private onEvent: (e: LiveEvent) => void,
  ) {
    this.ws = new WebSocket(socketUrl())
    this.ws.binaryType = 'arraybuffer'
    this.ws.onopen = () => this.ws.send(JSON.stringify({ type: 'auth', ticket }))
    this.ws.onmessage = (e) => this.receive(e)
    this.ws.onclose = (e) => {
      if (this.closed) return
      this.close()
      this.onEvent({ kind: 'lost', reason: e.code === 1013 ? 'busy' : 'closed' })
    }
    this.arm()
  }

  close() {
    this.closed = true
    window.clearTimeout(this.watchdog)
    window.clearTimeout(this.next)
    if (this.ws.readyState <= WebSocket.OPEN) this.ws.close(1000)
  }

  private arm() {
    window.clearTimeout(this.watchdog)
    this.watchdog = window.setTimeout(() => {
      if (this.closed) return
      this.close()
      this.onEvent({ kind: 'lost', reason: 'timeout' })
    }, NO_RESULT_MS)
  }

  private receive(e: MessageEvent) {
    if (this.closed || typeof e.data !== 'string') return
    const msg = JSON.parse(e.data)
    if (msg.type === 'ready') {
      this.onEvent({ kind: 'ready' })
      this.send()
      return
    }
    if (msg.type === 'result') {
      this.onEvent({ kind: 'result', result: msg, latencyMs: performance.now() - this.sentAt })
    }
    // Résultat ou image illisible : on envoie la suivante, sans dépasser 10 images par seconde
    const wait = Math.max(0, MIN_INTERVAL_MS - (performance.now() - this.sentAt))
    this.next = window.setTimeout(() => this.send(), wait)
  }

  private send() {
    if (this.closed) return
    this.arm()
    const { videoWidth: w, videoHeight: h } = this.video
    const ctx = this.canvas.getContext('2d')
    if (!w || !h || !ctx) {
      this.next = window.setTimeout(() => this.send(), MIN_INTERVAL_MS) // caméra pas encore prête
      return
    }
    const scale = Math.min(1, MAX_SIDE / Math.max(w, h))
    this.canvas.width = Math.round(w * scale)
    this.canvas.height = Math.round(h * scale)
    ctx.drawImage(this.video, 0, 0, this.canvas.width, this.canvas.height)
    this.canvas.toBlob(
      (blob) => {
        if (!blob || this.closed || this.ws.readyState !== WebSocket.OPEN) return
        this.sentAt = performance.now()
        this.frameId += 1
        this.ws.send(JSON.stringify({ type: 'frame', frameId: this.frameId, capturedAt: new Date().toISOString() }))
        this.ws.send(blob)
      },
      'image/jpeg',
      JPEG_QUALITY,
    )
  }
}
