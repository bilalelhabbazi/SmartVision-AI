import { PageTitle } from '../components/PageTitle'
import { speaker } from '../speech'

const POINTS = [
  'SmartVision repère des obstacles sur une photo ou une vidéo, et vous les annonce à voix haute.',
  "L'application peut se tromper ou ne pas voir un obstacle. Le silence ne veut jamais dire que la voie est libre.",
  'Elle manque souvent des poteaux, des portes et des bordures de trottoir. Elle ne distingue pas un trou d’une plaque d’égout.',
  "C'est un prototype d'étudiants. Gardez toujours votre canne, votre chien guide ou votre accompagnateur.",
]

export function WelcomePage({ onDone }: { onDone: () => void }) {
  return (
    <>
      <PageTitle title="Avant de commencer" />
      <ul className="points">
        {POINTS.map((p) => (
          <li key={p}>{p}</li>
        ))}
      </ul>
      <div className="actions">
        <button type="button" onClick={() => speaker.say(POINTS.join(' '))}>
          Écouter
        </button>
        <button
          type="button"
          className="primary"
          onClick={() => {
            speaker.stop()
            onDone()
          }}
        >
          J'ai compris
        </button>
      </div>
    </>
  )
}
