import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axe from 'axe-core'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { App } from '../App'
import { AppProvider } from '../state'
import type { SessionDetail } from '../types'
import { detail, fakeServer, PREFS } from './server'
import { voice } from './setup'

function open(path = '/', { connected = true, welcomed = true } = {}) {
  if (connected) localStorage.setItem('smartvision.connecte', '1')
  if (welcomed) localStorage.setItem('smartvision.presentation-lue', '1')
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppProvider>
        <App />
      </AppProvider>
    </MemoryRouter>,
  )
}

const title = (name: string | RegExp) => screen.findByRole('heading', { level: 1, name })
const photo = () => new File(['x'], 'rue.jpg', { type: 'image/jpeg' })
const choosePhoto = async (file = photo()) =>
  userEvent.upload(await screen.findByLabelText(/Choisir une photo/), file, { applyAccept: false })

async function expectAccessible() {
  // Les contrastes sont vérifiés dans un vrai navigateur : jsdom ne calcule pas les couleurs
  const { violations } = await axe.run(document, { rules: { 'color-contrast': { enabled: false } } })
  expect(violations.map((v) => `${v.id} : ${v.nodes[0]?.html}`)).toEqual([])
}

describe('première utilisation et connexion', () => {
  it('présente les limites, puis demande la connexion', async () => {
    fakeServer({})
    open('/', { connected: false, welcomed: false })
    await title('Avant de commencer')
    await expectAccessible()
    await userEvent.click(screen.getByRole('button', { name: 'Écouter' }))
    expect(voice.spoken[0]).toMatch(/silence ne veut jamais dire/)
    await userEvent.click(screen.getByRole('button', { name: "J'ai compris" }))
    expect(await title('Se connecter')).toHaveFocus()
    await expectAccessible()
  })

  it('crée un compte puis ouvre l’accueil', async () => {
    const { calls } = fakeServer({
      'POST /auth/register': { status: 201, body: {} },
      'POST /auth/login': { body: { accessToken: 'nouveau', expiresIn: 900 } },
    })
    open('/inscription', { connected: false })
    await title('Créer un compte')
    await expectAccessible()
    await userEvent.type(screen.getByLabelText('Nom'), 'Nadia')
    await userEvent.type(screen.getByLabelText('E-mail'), 'nadia@example.com')
    await userEvent.type(screen.getByLabelText('Mot de passe'), 'motdepasse1')
    await userEvent.click(screen.getByRole('button', { name: 'Créer mon compte' }))
    await title('Nouvelle analyse')
    expect(calls.find((c) => c.key === 'GET /users/me')?.token).toBe('Bearer nouveau')
  })

  it("lit l'erreur du serveur", async () => {
    fakeServer({
      'POST /auth/login': { status: 401, body: { code: 'BAD_CREDENTIALS', message: 'E-mail ou mot de passe incorrect.' } },
    })
    open('/', { connected: false })
    await userEvent.type(await screen.findByLabelText('E-mail'), 'a@example.com')
    await userEvent.type(screen.getByLabelText('Mot de passe'), 'faux')
    await userEvent.click(screen.getByRole('button', { name: 'Se connecter' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('E-mail ou mot de passe incorrect.')
  })

  it('renouvelle le jeton expiré une seule fois, puis reprend', async () => {
    let expired = true
    const { calls } = fakeServer({
      'GET /sessions?page=0&size=20': () => {
        if (!expired) return { body: { items: [], total: 0 } }
        expired = false
        return { status: 401, body: { code: 'UNAUTHORIZED', message: '' } }
      },
    })
    open('/historique')
    await screen.findByText(/Aucune analyse pour le moment/)
    expect(calls.filter((c) => c.key === 'POST /auth/refresh')).toHaveLength(2) // ouverture + expiration
  })

  it('revient à la connexion si la session est fermée', async () => {
    let first = true
    fakeServer({
      'POST /auth/refresh': () => {
        const ok = first
        first = false
        return ok ? { body: { accessToken: 'jeton' } } : { status: 401, body: {} }
      },
      'GET /sessions?page=0&size=20': { status: 401, body: {} },
    })
    open('/historique')
    await title('Se connecter')
    expect(localStorage.getItem('smartvision.connecte')).toBeNull()
  })
})

describe('analyse', () => {
  const upload = { 'POST /sessions': { status: 201, body: { session: { id: 's1' } } }, 'GET /sessions/s1/media': { body: new Blob(['x']) } }

  it('photo : envoie, affiche et prononce le résultat', async () => {
    const vibrate = vi.fn()
    Object.defineProperty(navigator, 'vibrate', { configurable: true, value: vibrate })
    const { calls } = fakeServer({ ...upload, 'POST /sessions/s1/media': { body: detail() }, 'GET /sessions/s1': { body: detail() } })
    open()
    await title('Nouvelle analyse')
    await expectAccessible()
    await choosePhoto()
    await title(/Bus, devant.*danger élevé/)
    expect(voice.spoken).toEqual([
      'Analyse en cours.',
      'Bus, devant, danger élevé. Plusieurs personnes, à gauche, danger moyen.',
    ])
    expect(vibrate).toHaveBeenCalledOnce()
    expect(calls.find((c) => c.key === 'POST /sessions')?.body).toEqual({ type: 'IMAGE' })
    await screen.findByAltText(/Photo analysée/)
    const boxes = document.querySelector('svg.boxes')
    expect(boxes).toHaveAttribute('aria-hidden', 'true')
    expect(boxes?.querySelectorAll('g')).toHaveLength(3)
    await expectAccessible()
  })

  it('utilise le lecteur d’écran si les annonces sont désactivées', async () => {
    fakeServer({
      ...upload,
      'GET /users/me/preferences': { body: { ...PREFS, alertsEnabled: false } },
      'POST /sessions/s1/media': { body: detail() },
      'GET /sessions/s1': { body: detail() },
    })
    open()
    await choosePhoto()
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent(/Bus, devant, danger élevé/))
    expect(voice.spoken).toEqual([])
  })

  it('refuse un mauvais fichier sans rien envoyer', async () => {
    const { calls } = fakeServer({})
    open()
    await choosePhoto(new File(['x'], 'a.gif', { type: 'image/gif' }))
    expect(await screen.findByText(/Format non pris en charge/)).toBeVisible()
    expect(voice.spoken.at(-1)).toMatch(/JPEG ou PNG/)
    const big = photo()
    Object.defineProperty(big, 'size', { value: 11 * 1024 * 1024 })
    await choosePhoto(big)
    expect(await screen.findByText(/10 Mo au maximum\.$/)).toBeVisible()
    expect(calls.some((c) => c.key.includes('/sessions'))).toBe(false)
  })

  it('après une panne, réessaie avec la même session', async () => {
    let down = true
    const { calls } = fakeServer({
      ...upload,
      'POST /sessions/s1/media': () =>
        down ? { status: 503, body: { code: 'AI_UNAVAILABLE', message: 'Analyse indisponible.' } } : { body: detail() },
      'GET /sessions/s1': { body: detail() },
    })
    open()
    await choosePhoto()
    const retry = await screen.findByRole('button', { name: 'Réessayer' })
    down = false
    await userEvent.click(retry)
    await title(/Bus, devant/)
    expect(calls.filter((c) => c.key === 'POST /sessions')).toHaveLength(1)
  })

  it('vidéo : suit la progression, puis prononce les alertes pendant la lecture', async () => {
    const running = detail({ type: 'VIDEO', status: 'EN_COURS', progress: 60 }, { detections: [], alerts: [] })
    const done: SessionDetail = detail(
      { type: 'VIDEO' },
      {
        detections: detail().detections.map((d, i) => ({ ...d, trackId: i + 1, timeMs: 1000 * i })),
        alerts: [
          { trackId: 1, message: 'Bus, devant', level: 'ELEVE', timeMs: 200 },
          { trackId: 2, message: 'Chien, devant', level: 'FAIBLE', timeMs: 300 },
        ],
      },
    )
    let polls = 0
    fakeServer({ 'GET /sessions/s1/media': upload['GET /sessions/s1/media'], 'GET /sessions/s1': () => ({ body: polls++ ? done : running }) })
    open('/analyses/s1')
    await title('Analyse en cours')
    expect(screen.getByRole('progressbar')).toHaveValue(60)
    await expectAccessible()
    await title(/Bus, devant/)

    const video = (await screen.findByLabelText(/Vidéo analysée/)) as HTMLVideoElement
    await expectAccessible()
    voice.spoken = []
    voice.finish()
    Object.defineProperty(video, 'paused', { configurable: true, value: false })
    const at = (s: number) => {
      video.currentTime = s
      fireEvent.timeUpdate(video)
    }
    at(0.1)
    at(0.4)
    expect(voice.spoken).toEqual(['Bus, devant']) // le chien, sous le niveau choisi, est ignoré
    voice.finish()
    at(10)
    at(0.1)
    expect(voice.spoken).toHaveLength(1) // aucun message lors d'un saut
  })

  it("explique l'échec", async () => {
    fakeServer({ 'GET /sessions/s1': { body: detail({ status: 'ECHEC', errorMessage: 'La vidéo est illisible.' }) } })
    open('/analyses/s1')
    await title("L'analyse a échoué")
    expect(screen.getByText('La vidéo est illisible.')).toBeVisible()
  })

  it('aucun obstacle ne veut pas dire voie libre', async () => {
    fakeServer({
      'GET /sessions/s1': { body: detail({ totalDetections: 0, highestRisk: undefined }, { detections: [], alerts: [] }) },
      'GET /sessions/s1/media': { status: 404, body: { code: 'NOT_FOUND', message: 'x' } },
    })
    open('/analyses/s1')
    await title('Aucun obstacle reconnu')
    expect(screen.getByText(/pas dire que la voie est libre/)).toBeVisible()
    expect(await screen.findByText(/effacés après 30 jours/)).toBeVisible()
  })
})

describe('historique et réglages', () => {
  it('liste les analyses et en supprime une après confirmation', async () => {
    const { calls } = fakeServer({
      'GET /sessions?page=0&size=20': { body: { items: [detail().session], total: 1 } },
      'GET /sessions/s1': { body: detail() },
      'GET /sessions/s1/media': { body: new Blob(['x']) },
      'DELETE /sessions/s1': { status: 204 },
    })
    open('/historique')
    const link = await screen.findByRole('link', { name: /Photo, 3 objets.*danger élevé/ })
    await expectAccessible()
    await userEvent.click(link)
    await userEvent.click(await screen.findByRole('button', { name: 'Supprimer cette analyse' }))
    expect(calls.some((c) => c.key.startsWith('DELETE'))).toBe(false)
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Supprimer' }))
    await title('Historique')
    expect(calls.some((c) => c.key === 'DELETE /sessions/s1')).toBe(true)
  })

  it('enregistre les réglages', async () => {
    const { calls } = fakeServer({ 'PUT /users/me/preferences': { body: { ...PREFS, minAlertLevel: 'ELEVE', speechRate: 1.5 } } })
    open('/reglages')
    await userEvent.click(await screen.findByLabelText('Dangers élevés seulement'))
    fireEvent.change(screen.getByLabelText('Débit de la voix'), { target: { value: '1.5' } })
    await expectAccessible()
    await userEvent.click(screen.getByRole('button', { name: 'Tester la voix' }))
    expect(voice.current?.rate).toBe(1.5)
    await userEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))
    expect(await screen.findByText('Réglages enregistrés.')).toBeVisible()
    expect(calls.at(-1)?.body).toMatchObject({ minAlertLevel: 'ELEVE', speechRate: 1.5, language: 'fr-FR' })
  })

  it('déconnecte même si le serveur ne répond pas', async () => {
    fakeServer({ 'POST /auth/logout': { status: 502 } })
    open('/reglages')
    await userEvent.click(await screen.findByRole('button', { name: 'Se déconnecter' }))
    await title('Se connecter')
    expect(localStorage.getItem('smartvision.connecte')).toBeNull()
  })
})

describe('administration', () => {
  const admin = { body: { id: 'u', username: 'Nadia', email: 'nadia@example.com', role: 'ADMIN' } }
  const sami = { id: 'c1', username: 'Sami', email: 'sami@example.com', role: 'USER', enabled: true, createdAt: '2026-12-20T10:00:00Z' }
  const stats = {
    days: 30,
    users: { total: 3, disabled: 0, active: 2 },
    perDay: [
      { date: '2026-12-26', image: 0, video: 0, live: 0, failed: 0 },
      { date: '2026-12-27', image: 4, video: 1, live: 2, failed: 1 },
    ],
    classes: [{ name: 'voiture', count: 12 }, { name: 'trou', count: 3 }],
    alerts: [{ name: 'ELEVE', count: 5 }],
    models: [{ version: 'smartvision-v2-s', sessions: 7, avgLatencyMs: 245.4 }],
  }
  const users = 'GET /admin/users?search=&page=0&size=20'
  const routes = {
    'GET /users/me': admin,
    'GET /admin/services': { body: { aiAvailable: true, modelVersion: 'smartvision-v2-s' } },
    'GET /admin/stats?days=30': { body: stats },
    [users]: { body: { items: [{ ...sami, id: 'u', username: 'Nadia', email: 'nadia@example.com', role: 'ADMIN' }, sami], total: 2 } },
  }

  it('est invisible et inaccessible sans le rôle', async () => {
    fakeServer({})
    open('/administration')
    await title('Nouvelle analyse')
    expect(screen.queryByRole('link', { name: 'Administration' })).toBeNull()
  })

  it('montre services, statistiques et comptes', async () => {
    fakeServer(routes)
    open('/administration')
    await title('Administration')
    await screen.findByText(/en marche, modèle smartvision-v2-s/)
    const row = await screen.findByRole('row', { name: '27 déc. 4 1 2 1', hidden: true })
    expect(row).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Trou ou plaque 3' })).toBeInTheDocument()
    expect(screen.getByText('Danger élevé : 5')).toBeInTheDocument()
    expect(screen.getByText(/7 analyses, 245 ms par image/)).toBeInTheDocument()
    await screen.findByText('sami@example.com')
    expect(screen.queryByRole('button', { name: /Désactiver le compte de Nadia/ })).toBeNull()
    await expectAccessible()
  })

  it('désactive un compte après confirmation, puis le réactive', async () => {
    let enabled = true
    const { calls } = fakeServer({
      ...routes,
      'PATCH /admin/users/c1': () => {
        enabled = !enabled
        return { body: { ...sami, enabled } }
      },
    })
    open('/administration')
    await userEvent.click(await screen.findByRole('button', { name: /Désactiver le compte de Sami/ }))
    expect(calls.some((c) => c.key.startsWith('PATCH'))).toBe(false)
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Désactiver le compte' }))
    await userEvent.click(await screen.findByRole('button', { name: /Réactiver le compte de Sami/ }))
    await screen.findByRole('button', { name: /Désactiver le compte de Sami/ })
    expect(calls.filter((c) => c.key.startsWith('PATCH')).map((c) => c.body)).toEqual([{ enabled: false }, { enabled: true }])
  })

  it('recherche un compte et signale une détection arrêtée', async () => {
    fakeServer({
      ...routes,
      'GET /admin/services': { body: { aiAvailable: false } },
      'GET /admin/users?search=a%26b&page=0&size=20': { body: { items: [], total: 0 } },
    })
    open('/administration')
    await screen.findByText(/Détection : arrêtée/)
    await userEvent.type(screen.getByLabelText('Nom ou e-mail'), 'a&b')
    await userEvent.click(screen.getByRole('button', { name: 'Rechercher' }))
    await screen.findByText('Aucun compte trouvé.')
  })
})
