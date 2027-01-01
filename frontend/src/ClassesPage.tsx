import { useEffect, useState } from 'react'
import { api } from './api/client'
import type { CourseView } from './api/types'
import { Field, FieldError, FormDialog } from './FormDialog'
import { useLoaded } from './useLoaded'

const dateFormat = new Intl.DateTimeFormat('en-CA', { dateStyle: 'medium', timeZone: 'UTC' })

/** An empty or unfinished number is sent as null, which the server answers with a message. */
const toNumber = (text: string) => (text.trim() === '' ? null : Number(text))

interface Props {
  readonly onSignedOut: () => void
}

export function ClassesPage({ onSignedOut }: Props) {
  const { data: classes, error, reload } = useLoaded(api.classes)
  const [editing, setEditing] = useState<CourseView | 'new' | null>(null)
  useEffect(() => {
    if (error?.status === 401) onSignedOut()
  }, [error, onSignedOut])

  return (
    <>
      <div className="title">
        <h1>Classes</h1>
        <button className="primary" onClick={() => setEditing('new')}>
          Add class
        </button>
      </div>
      {error && <p role="alert">{error.message}</p>}
      {classes?.length === 0 && <p className="muted">No classes yet. Add the first one.</p>}
      {classes && classes.length > 0 && (
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Day</th>
                <th>First session</th>
                <th>Length</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {classes.map((course) => (
                <tr key={course.id}>
                  <td dir="auto">{course.name}</td>
                  <td>{course.weekday}</td>
                  <td>
                    No. {course.first_session_number} on{' '}
                    {dateFormat.format(new Date(course.first_session_on))}
                  </td>
                  <td>
                    {course.planned_sessions === null
                      ? 'Open-ended'
                      : `${course.planned_sessions} session${course.planned_sessions === 1 ? '' : 's'}`}
                  </td>
                  <td className="end">
                    <button aria-label={`Edit ${course.name}`} onClick={() => setEditing(course)}>
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && (
        <ClassForm
          course={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSignedOut={onSignedOut}
          onSaved={() => {
            setEditing(null)
            reload()
          }}
        />
      )}
    </>
  )
}

interface FormProps extends Props {
  readonly course: CourseView | null
  readonly onClose: () => void
  readonly onSaved: () => void
}

function ClassForm({ course, ...handlers }: FormProps) {
  const [name, setName] = useState(course?.name ?? '')
  const [firstOn, setFirstOn] = useState(course?.first_session_on ?? '')
  const [firstNumber, setFirstNumber] = useState(String(course?.first_session_number ?? 1))
  const [fixed, setFixed] = useState(course?.planned_sessions != null)
  const [planned, setPlanned] = useState(String(course?.planned_sessions ?? ''))

  return (
    <FormDialog
      title={course ? 'Edit class' : 'Add class'}
      save={() =>
        api.saveClass(course?.id ?? null, {
          name,
          first_session_on: firstOn,
          first_session_number: toNumber(firstNumber) as number,
          // 0 makes the server ask for a number, where null would mean open-ended.
          planned_sessions: fixed ? (toNumber(planned) ?? 0) : null,
        })
      }
      {...handlers}
    >
      {(error) => (
        <>
          <Field
            label="Name"
            field="name"
            error={error}
            autoFocus
            dir="auto"
            value={name}
            onChange={setName}
          />
          <Field
            label="Date of first session"
            hint="The class then meets every week on the same day."
            field="first_session_on"
            error={error}
            type="date"
            value={firstOn}
            onChange={setFirstOn}
          />
          <Field
            label="Number of that session"
            hint="For a class that is already running, its next session number."
            field="first_session_number"
            error={error}
            type="number"
            min={1}
            value={firstNumber}
            onChange={setFirstNumber}
          />
          <fieldset>
            <legend>Length</legend>
            <label className="choice">
              <input type="radio" name="length" checked={!fixed} onChange={() => setFixed(false)} />
              Open-ended
            </label>
            <label className="choice">
              <input type="radio" name="length" checked={fixed} onChange={() => setFixed(true)} />
              Fixed number of sessions
            </label>
            {fixed && (
              <input
                type="number"
                min={1}
                aria-label="Number of sessions"
                value={planned}
                onChange={(e) => setPlanned(e.target.value)}
              />
            )}
            <FieldError error={error} field="planned_sessions" />
          </fieldset>
        </>
      )}
    </FormDialog>
  )
}
