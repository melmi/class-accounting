import {
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentProps,
  type FormEvent,
  type ReactNode,
} from 'react'
import { ApiError } from './api/client'

interface Props {
  readonly title: string
  readonly save: () => Promise<unknown>
  readonly onSaved: () => void
  readonly onClose: () => void
  readonly onSignedOut: () => void
  readonly children: (error: ApiError | null) => ReactNode
}

/** A form in a dialog. The server checks the values; its message appears next to the field. */
export function FormDialog({ title, save, onSaved, onClose, onSignedOut, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await save()
      onSaved()
    } catch (problem) {
      const apiError = problem as ApiError
      if (apiError.status === 401) onSignedOut()
      setError(apiError)
      setSaving(false)
    }
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby="dialog-title"
      onCancel={(event) => {
        event.preventDefault()
        if (!saving) onClose()
      }}
    >
      <form onSubmit={submit} noValidate>
        <h2 id="dialog-title">{title}</h2>
        {children(error)}
        {error && !error.field && <p role="alert">{error.message}</p>}
        <div className="actions">
          <button type="button" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button className="primary" disabled={saving}>
            {saving ? 'Saving…' : 'Save'}
          </button>
        </div>
      </form>
    </dialog>
  )
}

export function FieldError({ error, field }: { error: ApiError | null; field: string }) {
  return error?.field === field ? (
    <span className="field-error" role="alert">
      {error.message}
    </span>
  ) : null
}

interface FieldProps extends Omit<ComponentProps<'input'>, 'onChange'> {
  readonly label: string
  readonly hint?: string
  readonly field: string
  readonly error: ApiError | null
  readonly onChange: (value: string) => void
}

export function Field({ label, hint, field, error, onChange, ...input }: FieldProps) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        aria-describedby={hint && `${id}-hint`}
        aria-invalid={error?.field === field}
        onChange={(event) => onChange(event.target.value)}
        {...input}
      />
      {hint && (
        <span id={`${id}-hint`} className="hint">
          {hint}
        </span>
      )}
      <FieldError error={error} field={field} />
    </div>
  )
}
