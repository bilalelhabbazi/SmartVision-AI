import { vi } from 'vitest'
import type { Detection, Preferences, Session, SessionDetail } from '../types'

export const PREFS: Preferences = {
  language: 'fr-FR',
  speechRate: 1,
  volume: 1,
  alertsEnabled: true,
  vibrationEnabled: true,
  minAlertLevel: 'MOYEN',
}

type Reply = { status?: number; body?: unknown } | (() => { status?: number; body?: unknown })

/** Backend simulé : une réponse par « MÉTHODE chemin ». Toute autre requête échoue. */
export function fakeServer(routes: Record<string, Reply>) {
  const calls: { key: string; body: unknown; token: string | null }[] = []
  const table: Record<string, Reply> = {
    'POST /auth/refresh': { body: { accessToken: 'jeton', expiresIn: 900 } },
    'GET /users/me': { body: { id: 'u', username: 'Nadia', email: 'nadia@example.com', role: 'USER' } },
    'GET /users/me/preferences': { body: PREFS },
    ...routes,
  }
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    const key = `${init.method} ${url.replace('/api', '')}`
    const body = typeof init.body === 'string' ? JSON.parse(init.body) : init.body
    calls.push({ key, body, token: new Headers(init.headers).get('Authorization') })
    const entry = table[key]
    if (!entry) throw new Error(`Requête non prévue : ${key}`)
    const { status = 200, body: reply } = typeof entry === 'function' ? entry() : entry
    if (reply instanceof Blob) return new Response(reply, { status })
    return new Response(reply === undefined ? null : JSON.stringify(reply), { status })
  })
  return { calls, routes: table }
}

export const detection = (part: Partial<Detection> = {}): Detection => ({
  class: 'bus',
  confidence: 0.9,
  bbox: [10, 20, 300, 400],
  zone: 'CENTRE',
  riskScore: 0.93,
  riskLevel: 'ELEVE',
  ...part,
})

export const detail = (session: Partial<Session> = {}, part: Partial<SessionDetail> = {}): SessionDetail => ({
  session: {
    id: 's1',
    type: 'IMAGE',
    status: 'TERMINEE',
    progress: 100,
    startedAt: '2026-12-21T10:00:00Z',
    totalDetections: 3,
    highestRisk: 'ELEVE',
    ...session,
  },
  imageWidth: 810,
  imageHeight: 1080,
  detections: [
    detection(),
    detection({ class: 'personne', zone: 'GAUCHE', riskLevel: 'MOYEN', riskScore: 0.5 }),
    detection({ class: 'personne', zone: 'GAUCHE', riskLevel: 'FAIBLE', riskScore: 0.38 }),
  ],
  alerts: [{ message: 'Bus, devant', level: 'ELEVE' }],
  ...part,
})
