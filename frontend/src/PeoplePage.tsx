import { useEffect, useState } from 'react'
import { api } from './api/client'
import type { PersonView, Role } from './api/types'
import { Field, FieldError, FormDialog } from './FormDialog'
import { useLoaded } from './useLoaded'

const ROLES: Record<Role, string> = {
  accountant: 'Accountant',
  teacher: 'Teacher',
  student: 'Student',
}
const ROLE_NAMES = Object.entries(ROLES) as [Role, string][]

interface Props {
  readonly onSaved: () => void
  readonly onSignedOut: () => void
}

export function PeoplePage({ onSaved, onSignedOut }: Props) {
  const { data: people, error, reload } = useLoaded(api.people)
  const [editing, setEditing] = useState<PersonView | 'new' | null>(null)
  useEffect(() => {
    if (error?.status === 401) onSignedOut()
  }, [error, onSignedOut])

  return (
    <>
      <div className="title">
        <h1>People</h1>
        <button className="primary" onClick={() => setEditing('new')}>
          Add person
        </button>
      </div>
      {error && <p role="alert">{error.message}</p>}
      {people && (
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Roles</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {people.map((person) => (
                <tr key={person.id}>
                  <td dir="auto">{person.name}</td>
                  <td>{person.email ?? <span className="muted">No email</span>}</td>
                  <td>
                    {person.roles.map((role) => (
                      <span key={role} className="tag">
                        {ROLES[role]}
                      </span>
                    ))}
                  </td>
                  <td className="end">
                    <button aria-label={`Edit ${person.name}`} onClick={() => setEditing(person)}>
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
        <PersonForm
          person={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSignedOut={onSignedOut}
          onSaved={() => {
            setEditing(null)
            reload()
            onSaved()
          }}
        />
      )}
    </>
  )
}

interface FormProps extends Props {
  readonly person: PersonView | null
  readonly onClose: () => void
}

function PersonForm({ person, ...handlers }: FormProps) {
  const [name, setName] = useState(person?.name ?? '')
  const [email, setEmail] = useState(person?.email ?? '')
  const [roles, setRoles] = useState<readonly Role[]>(person?.roles ?? ['student'])

  return (
    <FormDialog
      title={person ? 'Edit person' : 'Add person'}
      save={() => api.savePerson(person?.id ?? null, { name, email: email || null, roles })}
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
            label="Email"
            hint="The Google account this person signs in with. Optional for students and teachers."
            field="email"
            error={error}
            type="email"
            value={email}
            onChange={setEmail}
          />
          <fieldset>
            <legend>Roles</legend>
            {ROLE_NAMES.map(([role, label]) => (
              <label key={role} className="choice">
                <input
                  type="checkbox"
                  checked={roles.includes(role)}
                  onChange={(e) =>
                    setRoles(
                      e.target.checked ? [...roles, role] : roles.filter((other) => other !== role),
                    )
                  }
                />
                {label}
              </label>
            ))}
            <FieldError error={error} field="roles" />
          </fieldset>
        </>
      )}
    </FormDialog>
  )
}
