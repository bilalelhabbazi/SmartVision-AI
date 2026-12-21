import { type ReactNode, useId, useRef, useState } from 'react'
import { errorMessage } from '../api'

interface Props {
  children: ReactNode
  /** Nom complet pour le lecteur d'écran, quand plusieurs boutons se ressemblent. */
  label?: string
  question: string
  detail: string
  confirm: string
  onConfirm: () => Promise<void>
}

/** Bouton d'action irréversible, avec demande de confirmation. */
export function ConfirmButton({ children, label, question, detail, confirm, onConfirm }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useId()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function run() {
    setBusy(true)
    setError('')
    try {
      await onConfirm()
      dialog.current?.close()
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <button type="button" className="danger" aria-label={label} onClick={() => dialog.current?.showModal()}>
        {children}
      </button>
      <dialog ref={dialog} aria-labelledby={title}>
        <h2 id={title}>{question}</h2>
        <p>{detail}</p>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div className="actions">
          <button type="button" onClick={() => dialog.current?.close()}>
            Annuler
          </button>
          <button type="button" className="danger" disabled={busy} onClick={run}>
            {confirm}
          </button>
        </div>
      </dialog>
    </>
  )
}
