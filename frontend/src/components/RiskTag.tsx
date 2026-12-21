import { RISK_LABEL } from '../results'
import type { RiskLevel } from '../types'

/** Forme, texte et couleur : le niveau ne dépend jamais de la seule couleur. */
export function RiskTag({ level }: { level: RiskLevel }) {
  return (
    <span className={`risk risk-${level}`}>
      <svg viewBox="0 0 16 16" aria-hidden="true">
        {level === 'ELEVE' && <path d="M8 1 15.5 15H.5Z" />}
        {level === 'MOYEN' && <path d="M8 .5 15.5 8 8 15.5.5 8Z" />}
        {level === 'FAIBLE' && <circle cx="8" cy="8" r="6.5" />}
      </svg>
      {RISK_LABEL[level]}
    </span>
  )
}
