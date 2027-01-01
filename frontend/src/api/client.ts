import type { CourseInput, CourseView, ErrorView, PersonInput, PersonView } from './types'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly field: string | null = null,
  ) {
    super(message)
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? null : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'The server could not be reached. Please try again.')
  }
  if (!response.ok) {
    const error: Partial<ErrorView> = await response.json().catch(() => ({}))
    throw new ApiError(
      response.status,
      error.message ?? 'Something went wrong. Please try again.',
      error.field,
    )
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export const api = {
  me: () => request<PersonView>('GET', '/me'),
  signOut: () => request<void>('POST', '/auth/sign-out'),
  people: () => request<PersonView[]>('GET', '/people'),
  savePerson: (id: string | null, input: PersonInput) =>
    id
      ? request<PersonView>('PUT', `/people/${id}`, input)
      : request<PersonView>('POST', '/people', input),
  classes: () => request<CourseView[]>('GET', '/classes'),
  saveClass: (id: string | null, input: CourseInput) =>
    id
      ? request<CourseView>('PUT', `/classes/${id}`, input)
      : request<CourseView>('POST', '/classes', input),
}
