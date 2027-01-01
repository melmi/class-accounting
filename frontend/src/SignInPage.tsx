import type { SignInProblem } from './api/types'

const PROBLEMS: Record<SignInProblem, string> = {
  not_registered:
    'This Google account is not registered. Ask the accountant to add its email address.',
  no_access: 'Your account is registered, but only accountants can sign in for now.',
  different_account:
    'This email address is linked to another Google account. Ask the accountant for help.',
  not_confirmed: 'Google did not confirm the sign-in. Please try again.',
}

export function SignInPage() {
  const code = new URLSearchParams(location.search).get('sign_in_problem')
  const problem = code && code in PROBLEMS ? PROBLEMS[code as SignInProblem] : null
  return (
    <main className="narrow">
      <h1>Class Accounting</h1>
      {problem && <p role="alert">{problem}</p>}
      <a className="button primary" href="/api/auth/sign-in">
        Sign in with Google
      </a>
    </main>
  )
}
