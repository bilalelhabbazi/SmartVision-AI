import type { Account, AnalysisType, Preferences, ServicesState, Session, SessionDetail, Stats, User } from './types'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message)
  }
}

export function errorMessage(e: unknown): string {
  return e instanceof ApiError ? e.message : 'Une erreur est survenue. Réessayez dans un instant.'
}

// Le jeton d'accès reste en mémoire. Le jeton de renouvellement est dans un cookie que
// JavaScript ne peut pas lire ; ce repère évite seulement un appel inutile au démarrage.
const HINT = 'smartvision.connecte'
let accessToken: string | null = null
let refreshing: Promise<boolean> | null = null
let onExpired = () => {}

export function setExpiredHandler(handler: () => void) {
  onExpired = handler
}

function storeToken(token: string | null) {
  accessToken = token
  if (token) localStorage.setItem(HINT, '1')
  else localStorage.removeItem(HINT)
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {}
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`
  let payload: BodyInit | undefined
  if (body instanceof FormData) {
    payload = body
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  try {
    return await fetch(`/api${path}`, { method, headers, body: payload, credentials: 'same-origin' })
  } catch {
    throw new ApiError(0, 'NETWORK', 'Connexion au serveur impossible. Vérifiez votre réseau, puis réessayez.')
  }
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const { code, message } = await res.json()
    if (code && message) return new ApiError(res.status, code, message)
  } catch {
    // réponse sans JSON, par exemple une erreur du serveur web
  }
  return res.status === 413
    ? new ApiError(413, 'FILE_TOO_LARGE', 'Le fichier est trop volumineux.')
    : new ApiError(res.status, 'UNAVAILABLE', 'Le service est momentanément indisponible. Réessayez dans un instant.')
}

async function renew(): Promise<boolean> {
  accessToken = null // un jeton expiré ferait refuser la requête
  const res = await send('POST', '/auth/refresh')
  if (res.ok) {
    storeToken((await res.json()).accessToken)
    return true
  }
  if (res.status === 401) {
    storeToken(null)
    return false
  }
  throw await toError(res)
}

/** Un seul renouvellement à la fois, y compris entre onglets : chaque jeton ne sert qu'une fois. */
function refresh(): Promise<boolean> {
  refreshing ??= (navigator.locks ? navigator.locks.request('smartvision-refresh', renew) : renew()).finally(() => {
    refreshing = null
  })
  return refreshing
}

async function request(method: string, path: string, body?: unknown): Promise<Response> {
  let res = await send(method, path, body)
  if (res.status === 401 && !path.startsWith('/auth/')) {
    if (await refresh()) res = await send(method, path, body)
    if (res.status === 401) {
      storeToken(null)
      onExpired()
    }
  }
  if (!res.ok) throw await toError(res)
  return res
}

const json = async <T>(method: string, path: string, body?: unknown): Promise<T> =>
  (await request(method, path, body)).json()

export const api = {
  /** Reprend la connexion précédente si elle est encore valable. */
  resume: async (): Promise<boolean> => (localStorage.getItem(HINT) ? refresh() : false),

  async login(email: string, password: string) {
    accessToken = null
    storeToken((await json<{ accessToken: string }>('POST', '/auth/login', { email, password })).accessToken)
  },
  register: (username: string, email: string, password: string) =>
    json<User>('POST', '/auth/register', { username, email, password }),
  async logout() {
    storeToken(null)
    await request('POST', '/auth/logout')
  },

  me: () => json<User>('GET', '/users/me'),
  rename: (username: string) => json<User>('PATCH', '/users/me', { username }),
  async deleteAccount() {
    await request('DELETE', '/users/me')
    storeToken(null)
  },
  preferences: () => json<Preferences>('GET', '/users/me/preferences'),
  savePreferences: (p: Preferences) => json<Preferences>('PUT', '/users/me/preferences', p),

  createLiveSession: () => json<{ session: Session; streamTicket: string }>('POST', '/sessions', { type: 'LIVE' }),
  renewTicket: (id: string) => json<{ streamTicket: string }>('POST', `/sessions/${id}/ticket`),
  createSession: async (type: AnalysisType) =>
    (await json<{ session: Session }>('POST', '/sessions', { type })).session,
  async upload(id: string, file: File) {
    const form = new FormData()
    form.append('file', file)
    await request('POST', `/sessions/${id}/media`, form)
  },
  sessions: (page: number, size = 20) =>
    json<{ items: Session[]; total: number }>('GET', `/sessions?page=${page}&size=${size}`),
  session: (id: string) => json<SessionDetail>('GET', `/sessions/${id}`),
  media: async (id: string) => (await request('GET', `/sessions/${id}/media`)).blob(),
  deleteSession: async (id: string) => {
    await request('DELETE', `/sessions/${id}`)
  },

  adminServices: () => json<ServicesState>('GET', '/admin/services'),
  adminStats: (days: number) => json<Stats>('GET', `/admin/stats?days=${days}`),
  adminUsers: (search: string, page: number, size: number) =>
    json<{ items: Account[]; total: number }>(
      'GET',
      `/admin/users?search=${encodeURIComponent(search)}&page=${page}&size=${size}`,
    ),
  adminSetEnabled: (id: string, enabled: boolean) => json<Account>('PATCH', `/admin/users/${id}`, { enabled }),
}
