// Types du contrat docs/api/backend.openapi.yaml et schemas.yaml
export type Zone = 'GAUCHE' | 'CENTRE' | 'DROITE'
export type RiskLevel = 'FAIBLE' | 'MOYEN' | 'ELEVE'
export type AnalysisType = 'IMAGE' | 'VIDEO' | 'LIVE'
export type SessionStatus = 'CREEE' | 'EN_COURS' | 'TERMINEE' | 'ECHEC'

export interface User {
  id: string
  username: string
  email: string
  role: 'USER' | 'ADMIN' | 'MLOPS'
}

export interface Preferences {
  language: string
  speechRate: number
  volume: number
  alertsEnabled: boolean
  vibrationEnabled: boolean
  minAlertLevel: RiskLevel
}

export interface Session {
  id: string
  type: AnalysisType
  status: SessionStatus
  progress?: number
  modelVersion?: string | null
  startedAt: string
  completedAt?: string | null
  totalDetections: number
  highestRisk?: RiskLevel
  errorMessage?: string
}

export interface Detection {
  trackId?: number | null
  class: string
  confidence: number
  bbox: [number, number, number, number]
  zone: Zone
  riskScore: number
  riskLevel: RiskLevel
  timeMs?: number
}

export interface Alert {
  trackId?: number | null
  message: string
  level: RiskLevel
  timeMs?: number
}

export interface SessionDetail {
  session: Session
  imageWidth?: number | null
  imageHeight?: number | null
  detections: Detection[]
  alerts: Alert[]
}

export interface Account extends User {
  enabled: boolean
  createdAt: string
}

export interface ServicesState {
  aiAvailable: boolean
  modelVersion?: string
}

export interface DayStats {
  date: string
  image: number
  video: number
  live: number
  failed: number
}

export interface Stats {
  days: number
  users: { total: number; disabled: number; active: number }
  perDay: DayStats[]
  classes: { name: string; count: number }[]
  alerts: { name: RiskLevel; count: number }[]
  models: { version: string; sessions: number; avgLatencyMs?: number }[]
}
