import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, beforeEach, vi } from 'vitest'
import { speaker } from '../speech'

/** Voix simulée : garde les phrases prononcées ; `finish()` termine celle en cours. */
export const voice = {
  spoken: [] as string[],
  current: null as SpeechSynthesisUtterance | null,
  finish() {
    const u = voice.current
    voice.current = null
    u?.onend?.({} as SpeechSynthesisEvent)
  },
}

class FakeUtterance {
  lang = ''
  rate = 1
  volume = 1
  onend: (() => void) | null = null
  onerror: ((e: { error: string }) => void) | null = null
  constructor(readonly text: string) {}
}

beforeEach(() => {
  voice.spoken = []
  voice.current = null
  document.documentElement.lang = 'fr' // comme dans index.html
  document.title = 'SmartVision' // comme dans index.html
  localStorage.clear()
  vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance)
  Object.defineProperty(window, 'speechSynthesis', {
    configurable: true,
    value: {
      speak(u: SpeechSynthesisUtterance) {
        if (!u.text.trim()) return
        voice.spoken.push(u.text)
        voice.current = u
      },
      cancel() {
        voice.current = null
      },
    },
  })
  speaker.stop()
  speaker.prefs = { language: 'fr-FR', speechRate: 1, volume: 1, alertsEnabled: true }
  window.scrollTo = () => {}
  URL.createObjectURL = () => 'blob:test'
  URL.revokeObjectURL = () => {}
  // jsdom n'affiche pas les fenêtres modales
  HTMLDialogElement.prototype.showModal = function () {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function () {
    this.removeAttribute('open')
  }
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})
