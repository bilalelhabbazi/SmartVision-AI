import type { Detection, RiskLevel, SessionDetail, Zone } from './types'

// Classes de docs/classes.md : [singulier, pluriel]
const NAMES: Record<string, [string, string]> = {
  voiture: ['Voiture', 'voitures'],
  bus: ['Bus', 'bus'],
  tram: ['Tram ou train', 'trams ou trains'],
  camion: ['Camion', 'camions'],
  moto: ['Moto', 'motos'],
  velo: ['Vélo', 'vélos'],
  borne_incendie: ["Borne d'incendie", "bornes d'incendie"],
  horodateur: ['Horodateur', 'horodateurs'],
  personne: ['Personne', 'personnes'],
  chien: ['Chien', 'chiens'],
  banc: ['Banc', 'bancs'],
  chaise: ['Chaise', 'chaises'],
  table: ['Table', 'tables'],
  valise: ['Valise', 'valises'],
  plante: ['Plante', 'plantes'],
  canape: ['Canapé', 'canapés'],
  lit: ['Lit', 'lits'],
  chat: ['Chat', 'chats'],
  escalier: ['Escalier', 'escaliers'],
  trou: ['Trou ou plaque', 'trous ou plaques'],
  bordure: ['Bordure de trottoir', 'bordures de trottoir'],
  poteau: ['Poteau', 'poteaux'],
  barriere: ['Barrière', 'barrières'],
  arbre: ['Arbre', 'arbres'],
  poubelle: ['Poubelle', 'poubelles'],
  cone: ['Cône', 'cônes'],
  porte: ['Porte', 'portes'],
}

export const POSITION: Record<Zone, string> = { GAUCHE: 'à gauche', CENTRE: 'devant', DROITE: 'à droite' }
export const RISK_LABEL: Record<RiskLevel, string> = {
  FAIBLE: 'danger faible',
  MOYEN: 'danger moyen',
  ELEVE: 'danger élevé',
}
const RANK: Record<RiskLevel, number> = { FAIBLE: 0, MOYEN: 1, ELEVE: 2 }
export const atLeast = (level: RiskLevel, min: RiskLevel) => RANK[level] >= RANK[min]
export const higher = (a: RiskLevel, b: RiskLevel) => RANK[a] > RANK[b]

export const NOT_CLEAR = 'Cela ne veut pas dire que la voie est libre.'
const MAX_SPOKEN = 4

export const nameOf = (cls: string) => NAMES[cls]?.[0] ?? cls

export interface Group {
  key: string
  text: string
  level: RiskLevel
  items: Detection[]
}

/** Objets identiques dans la même zone réunis (§ 5.4), du plus dangereux au moins dangereux. */
export function groupDetections(detections: Detection[]): Group[] {
  const groups = new Map<string, Group>()
  for (const d of detections) {
    const key = `${d.class}|${d.zone}`
    const group = groups.get(key)
    if (!group) {
      groups.set(key, { key, text: `${nameOf(d.class)}, ${POSITION[d.zone]}`, level: d.riskLevel, items: [d] })
      continue
    }
    group.items.push(d)
    group.text = `Plusieurs ${NAMES[d.class]?.[1] ?? d.class}, ${POSITION[d.zone]}`
    if (higher(d.riskLevel, group.level)) group.level = d.riskLevel
  }
  const score = (g: Group) => Math.max(...g.items.map((d) => d.riskScore))
  return [...groups.values()].sort((a, b) => RANK[b.level] - RANK[a.level] || score(b) - score(a))
}

/** Phrase prononcée à la fin d'une analyse. */
export function spokenSummary({ detections }: SessionDetail, min: RiskLevel): string {
  if (detections.length === 0) return `Aucun obstacle reconnu. ${NOT_CLEAR}`
  const groups = groupDetections(detections)
  const spoken = groups.filter((g) => atLeast(g.level, min))
  if (spoken.length === 0) return `Seulement des obstacles de ${RISK_LABEL[groups[0]!.level]}. ${NOT_CLEAR}`
  const parts = spoken.slice(0, MAX_SPOKEN).map((g) => `${g.text}, ${RISK_LABEL[g.level]}.`)
  const rest = spoken.length - MAX_SPOKEN
  if (rest > 0) parts.push(rest === 1 ? 'Et un autre obstacle.' : `Et ${rest} autres obstacles.`)
  return parts.join(' ')
}

export function formatTime(ms: number): string {
  const s = Math.floor(ms / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

const DATE = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'long', timeStyle: 'short' })
export const formatDate = (iso: string) => DATE.format(new Date(iso))
