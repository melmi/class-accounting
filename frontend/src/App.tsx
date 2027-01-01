import { useEffect, useState } from 'react'
import { api } from './api/client'
import { ClassesPage } from './ClassesPage'
import { PeoplePage } from './PeoplePage'
import { SignInPage } from './SignInPage'
import { useLoaded } from './useLoaded'

const PAGES = { classes: 'Classes', people: 'People' }
type Page = keyof typeof PAGES

function usePage(): Page {
  const read = (): Page => (location.hash === '#people' ? 'people' : 'classes')
  const [page, setPage] = useState(read)
  useEffect(() => {
    const update = () => setPage(read())
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return page
}

export function App() {
  const page = usePage()
  const { data: me, error, reload } = useLoaded(api.me)
  const [signOutError, setSignOutError] = useState<string | null>(null)

  if (error?.status === 401 || error?.status === 403) return <SignInPage />
  if (error) {
    return (
      <main className="narrow">
        <p role="alert">{error.message}</p>
        <button onClick={reload}>Try again</button>
      </main>
    )
  }
  if (!me) return null

  async function signOut() {
    try {
      await api.signOut()
      reload()
    } catch {
      setSignOutError('You are still signed in. Please try signing out again.')
    }
  }

  return (
    <>
      <header>
        <strong>Class Accounting</strong>
        <nav>
          {Object.entries(PAGES).map(([key, label]) => (
            <a key={key} href={`#${key}`} aria-current={key === page ? 'page' : undefined}>
              {label}
            </a>
          ))}
        </nav>
        <span className="me">{me.name}</span>
        <button onClick={signOut}>Sign out</button>
      </header>
      <main>
        {signOutError && <p role="alert">{signOutError}</p>}
        {page === 'people' ? (
          <PeoplePage onSaved={reload} onSignedOut={reload} />
        ) : (
          <ClassesPage onSignedOut={reload} />
        )}
      </main>
    </>
  )
}
