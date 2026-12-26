import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from '../App'
import { AppProvider } from '../state'
import { detection, fakeServer } from './server'
import { voice } from './setup'

/** WebSocket simulé : garde les messages envoyés, le test joue le rôle du service IA. */
class FakeSocket {
  static all: FakeSocket[] = []
  static OPEN = 1
  readyState = 0
  sent: unknown[] = []
  binaryType = ''
  onopen: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onclose: ((e: { code: number }) => void) | null = null
  constructor(readonly url: string) {
    FakeSocket.all.push(this)
    queueMicrotask(() => {
      this.readyState = 1
      this.onopen?.()
    })
  }
  send(data: unknown) {
    this.sent.push(typeof data === 'string' ? JSON.parse(data) : data)
  }
  close() {
    this.readyState = 3
  }
  reply(msg: object) {
    act(() => this.onmessage?.({ data: JSON.stringify(msg) }))
  }
  drop(code = 1006) {
    this.readyState = 3
    act(() => this.onclose?.({ code }))
  }
  get frames() {
    return this.sent.filter((m) => m instanceof Blob).length
  }
}
const last = () => FakeSocket.all[FakeSocket.all.length - 1]!

const stopTrack = vi.fn()
const getUserMedia = vi.fn()

function result(part: object = {}) {
  return { type: 'result', frameId: 1, imageWidth: 640, imageHeight: 480, inferenceMs: 40,
    visibility: 'BONNE', detections: [detection()], alert: null, ...part }
}

beforeEach(() => {
  FakeSocket.all = []
  vi.stubGlobal('WebSocket', FakeSocket)
  getUserMedia.mockReset().mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] })
  stopTrack.mockReset()
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia } })
  Object.defineProperty(HTMLVideoElement.prototype, 'videoWidth', { configurable: true, get: () => 1280 })
  Object.defineProperty(HTMLVideoElement.prototype, 'videoHeight', { configurable: true, get: () => 720 })
  HTMLVideoElement.prototype.play = () => Promise.resolve()
  HTMLCanvasElement.prototype.getContext = (() => ({ drawImage() {} })) as never
  HTMLCanvasElement.prototype.toBlob = function (cb: BlobCallback) {
    cb(new Blob(['jpeg']))
  }
})

function openLive() {
  localStorage.setItem('smartvision.connecte', '1')
  localStorage.setItem('smartvision.presentation-lue', '1')
  render(
    <MemoryRouter initialEntries={['/direct']}>
      <AppProvider>
        <App />
      </AppProvider>
    </MemoryRouter>,
  )
}

const created = { status: 201, body: { session: { id: 'live1', type: 'LIVE' }, streamTicket: 'ticket-1' } }

describe('caméra en direct', () => {
  it('démarre, prononce les alertes, signale une image peu visible et s’arrête', async () => {
    const { calls } = fakeServer({ 'POST /sessions': created })
    openLive()
    await userEvent.click(await screen.findByRole('button', { name: "Démarrer l'analyse" }))
    await waitFor(() => expect(last().sent[0]).toEqual({ type: 'auth', ticket: 'ticket-1' }))
    expect(calls.find((c) => c.key === 'POST /sessions')?.body).toEqual({ type: 'LIVE' })
    expect(getUserMedia.mock.calls[0]![0].video.facingMode).toEqual({ ideal: 'environment' })
    expect(last().url).toBe('ws://localhost:3000/ws/detect')

    last().reply({ type: 'ready', modelVersion: 'm' })
    await waitFor(() => expect(last().frames).toBe(1))
    expect(voice.spoken).toEqual(['Analyse démarrée.'])
    voice.finish()

    last().reply(result({ alert: { message: 'Bus, devant', level: 'ELEVE', class: 'bus' } }))
    expect(voice.spoken.at(-1)).toBe('Bus, devant')
    expect(document.querySelectorAll('svg.boxes g')).toHaveLength(1)
    // après la première réponse, deux images sont en route, jamais plus
    await waitFor(() => expect(last().frames).toBe(3))
    await new Promise((r) => setTimeout(r, 300))
    expect(last().frames).toBe(3)
    voice.finish()

    last().reply(result({ frameId: 2, visibility: 'SOMBRE', detections: [] }))
    expect(voice.spoken.at(-1)).toBe('Image peu visible')
    voice.finish()

    await userEvent.click(screen.getByRole('button', { name: "Arrêter l'analyse" }))
    expect(voice.spoken.at(-1)).toBe('Analyse arrêtée.')
    expect(stopTrack).toHaveBeenCalled()
    expect(last().readyState).toBe(3)
    expect(screen.getByRole('link', { name: "Voir le résumé de l'analyse" })).toHaveAttribute('href', '/analyses/live1')
  })

  it('reprend après une coupure avec un nouveau ticket', async () => {
    const { calls } = fakeServer({
      'POST /sessions': created,
      'POST /sessions/live1/ticket': { body: { streamTicket: 'ticket-2' } },
    })
    openLive()
    await userEvent.click(await screen.findByRole('button', { name: "Démarrer l'analyse" }))
    await waitFor(() => expect(last().sent).toHaveLength(1))
    last().reply({ type: 'ready', modelVersion: 'm' })
    last().drop()
    expect(voice.spoken.at(-1)).toBe('Analyse interrompue.')
    await waitFor(() => expect(FakeSocket.all).toHaveLength(2), { timeout: 2500 })
    await waitFor(() => expect(last().sent[0]).toEqual({ type: 'auth', ticket: 'ticket-2' }))
    expect(calls.filter((c) => c.key === 'POST /sessions')).toHaveLength(1) // même session
    last().reply({ type: 'ready', modelVersion: 'm' })
    expect(voice.spoken.at(-1)).toBe('Analyse reprise.')
  })

  it('abandonne après trois tentatives', async () => {
    fakeServer({ 'POST /sessions': created, 'POST /sessions/live1/ticket': { status: 503, body: {} } })
    openLive()
    await userEvent.click(await screen.findByRole('button', { name: "Démarrer l'analyse" }))
    await waitFor(() => expect(last().sent).toHaveLength(1))
    last().drop()
    await waitFor(() => expect(voice.spoken.at(-1)).toBe('Service indisponible, utilisez votre aide habituelle.'), {
      timeout: 5000,
    })
    expect(screen.getByRole('button', { name: "Démarrer l'analyse" })).toBeEnabled()
    expect(stopTrack).toHaveBeenCalled()
  }, 8000)

  it('explique un refus de la caméra et propose l’autre', async () => {
    fakeServer({})
    getUserMedia.mockRejectedValueOnce(new DOMException('non', 'NotAllowedError'))
    openLive()
    await userEvent.click(await screen.findByRole('button', { name: "Démarrer l'analyse" }))
    await screen.findByText(/L'accès à la caméra est refusé/)
    await userEvent.click(screen.getByRole('button', { name: "Essayer l'autre caméra" }))
    expect(getUserMedia.mock.calls[1]![0].video.facingMode).toEqual({ ideal: 'user' })
  })
})
