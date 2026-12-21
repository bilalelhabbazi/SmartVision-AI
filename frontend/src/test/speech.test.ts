import { beforeEach, describe, expect, it, vi } from 'vitest'
import { groupDetections, spokenSummary } from '../results'
import { Speaker } from '../speech'
import { detail, detection } from './server'
import { voice } from './setup'

describe("règles d'alerte vocale (§ 5.4)", () => {
  let s: Speaker
  beforeEach(() => {
    vi.useFakeTimers()
    s = new Speaker()
  })

  it('une alerte élevée interrompt une alerte moyenne', () => {
    s.alert('Chien, devant', 'MOYEN')
    s.alert('Voiture, devant', 'ELEVE')
    expect(voice.spoken).toEqual(['Chien, devant', 'Voiture, devant'])
  })

  it('une alerte moyenne attend la fin de la précédente, et une seule attend', () => {
    s.alert('Voiture, devant', 'ELEVE')
    s.alert('Chien, devant', 'MOYEN')
    s.alert('Banc, à droite', 'MOYEN')
    expect(voice.spoken).toHaveLength(1)
    voice.finish()
    expect(voice.spoken).toEqual(['Voiture, devant', 'Banc, à droite'])
    voice.finish()
    expect(voice.spoken).toHaveLength(2)
  })

  it('une alerte moyenne ne remplace pas une alerte élevée en attente', () => {
    s.alert('Voiture, devant', 'ELEVE')
    s.alert('Bus, à gauche', 'ELEVE')
    s.alert('Chien, devant', 'MOYEN')
    voice.finish()
    expect(voice.spoken.at(-1)).toBe('Bus, à gauche')
  })

  it('abandonne un message qui a attendu plus d’une seconde', () => {
    s.alert('Voiture, devant', 'ELEVE')
    s.alert('Chien, devant', 'MOYEN')
    vi.advanceTimersByTime(1001)
    voice.finish()
    expect(voice.spoken).toEqual(['Voiture, devant'])
  })

  it('se tait si les annonces sont désactivées', () => {
    s.prefs = { ...s.prefs, alertsEnabled: false }
    s.alert('Voiture, devant', 'ELEVE')
    expect(voice.spoken).toEqual([])
  })

  it("prévient si l'appareil ne peut pas parler", () => {
    const failed = vi.fn()
    s.say('Bonjour', failed)
    voice.current?.onerror?.({ error: 'synthesis-failed' } as SpeechSynthesisErrorEvent)
    expect(failed).toHaveBeenCalledOnce()
  })
})

describe('résumé prononcé', () => {
  it('regroupe les objets identiques et ignore ceux sous le niveau choisi', () => {
    expect(groupDetections(detail().detections).map((g) => g.text)).toEqual([
      'Bus, devant',
      'Plusieurs personnes, à gauche',
    ])
    expect(spokenSummary(detail(), 'ELEVE')).toBe('Bus, devant, danger élevé.')
    expect(spokenSummary(detail(), 'MOYEN')).toContain('Plusieurs personnes, à gauche, danger moyen.')
  })

  it('ne laisse jamais croire que la voie est libre', () => {
    expect(spokenSummary(detail({}, { detections: [] }), 'MOYEN')).toMatch(/Aucun obstacle reconnu.*pas dire/)
    const low = detail({}, { detections: [detection({ riskLevel: 'FAIBLE' })] })
    expect(spokenSummary(low, 'MOYEN')).toMatch(/pas dire que la voie est libre/)
  })

  it('limite la longueur du message', () => {
    const many = ['bus', 'moto', 'chien', 'banc', 'velo', 'table'].map((c) => detection({ class: c }))
    expect(spokenSummary(detail({}, { detections: many }), 'MOYEN')).toMatch(/Et 2 autres obstacles\.$/)
  })
})
