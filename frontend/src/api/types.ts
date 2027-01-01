// Generated from the Python dataclasses by `npm run types`. Do not edit.

export type Role = 'accountant' | 'teacher' | 'student'

export type SignInProblem = 'not_registered' | 'no_access' | 'different_account' | 'not_confirmed'

export interface PersonInput {
  readonly name: string
  readonly email: string | null
  readonly roles: readonly Role[]
}

export interface CourseInput {
  readonly name: string
  readonly first_session_on: string
  readonly first_session_number: number
  readonly planned_sessions: number | null
}

export interface PersonView {
  readonly id: string
  readonly name: string
  readonly email: string | null
  readonly roles: readonly Role[]
}

export interface CourseView {
  readonly id: string
  readonly name: string
  readonly weekday: string
  readonly first_session_on: string
  readonly first_session_number: number
  readonly planned_sessions: number | null
}

export interface ErrorView {
  readonly message: string
  readonly field: string | null
}
