import { higher } from './results'
import type { Preferences, RiskLevel } from './types'

/** Un message qui n'a pas commencé après une seconde est abandonné (§ 5.4). */
const STALE_MS = 1000

interface Message {
  text: string
  level: RiskLevel
  at: number
}

/** Voix de synthèse du navigateur, avec les règles d'alerte du § 5.4. */
export class Speaker {
  prefs: Pick<Preferences, 'language' | 'speechRate' | 'volume' | 'alertsEnabled'> = {
    language: 'fr-FR',
    speechRate: 1,
    volume: 1,
    alertsEnabled: true,
  }
  private current: { utterance: SpeechSynthesisUtterance; level: RiskLevel } | null = null
  private pending: Message | null = null

  get supported() {
    return typeof window !== 'undefined' && 'speechSynthesis' in window
  }

  /** iOS n'autorise la voix qu'après un premier appel pendant un geste de l'utilisateur. */
  unlock() {
    if (!this.supported || this.current) return
    const silent = new SpeechSynthesisUtterance(' ')
    silent.volume = 0
    speechSynthesis.speak(silent)
  }

  /** Remplace ce qui est en cours. `onFail` est appelé si l'appareil ne peut pas parler. */
  say(text: string, onFail?: () => void) {
    this.stop()
    this.start({ text, level: 'ELEVE', at: Date.now() }, onFail)
  }

  /** Alerte : une plus grave interrompt, sinon une seule attend son tour. */
  alert(text: string, level: RiskLevel) {
    if (!this.supported || !this.prefs.alertsEnabled) return
    const message = { text, level, at: Date.now() }
    if (!this.current) {
      this.start(message)
    } else if (higher(level, this.current.level)) {
      this.stop()
      this.start(message)
    } else if (!this.pending || this.isStale(this.pending) || !higher(this.pending.level, level)) {
      this.pending = message
    }
  }

  stop() {
    this.pending = null
    this.current = null
    if (this.supported) speechSynthesis.cancel()
  }

  private isStale(m: Message) {
    return Date.now() - m.at > STALE_MS
  }

  private start({ text, level }: Message, onFail?: () => void) {
    if (!this.supported) {
      onFail?.()
      return
    }
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = this.prefs.language
    utterance.rate = this.prefs.speechRate
    utterance.volume = this.prefs.volume
    const done = () => {
      if (this.current?.utterance !== utterance) return // déjà remplacé
      this.current = null
      const next = this.pending
      this.pending = null
      if (next && !this.isStale(next)) this.start(next)
    }
    utterance.onend = done
    utterance.onerror = (e) => {
      if (e.error !== 'interrupted' && e.error !== 'canceled') onFail?.()
      done()
    }
    this.current = { utterance, level }
    speechSynthesis.speak(utterance)
  }
}

export const speaker = new Speaker()
