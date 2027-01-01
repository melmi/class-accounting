import { useCallback, useEffect, useState } from 'react'
import { ApiError } from './api/client'

interface Loaded<T> {
  readonly data: T | null
  readonly error: ApiError | null
}

/** Loads data when the component appears, and again on `reload`. `load` must not change. */
export function useLoaded<T>(load: () => Promise<T>) {
  const [state, setState] = useState<Loaded<T>>({ data: null, error: null })
  const [round, setRound] = useState(0)

  useEffect(() => {
    let current = true
    load().then(
      (data) => current && setState({ data, error: null }),
      (error: ApiError) => current && setState({ data: null, error }),
    )
    return () => {
      current = false
    }
  }, [load, round])

  const reload = useCallback(() => setRound((value) => value + 1), [])
  return { ...state, reload }
}
