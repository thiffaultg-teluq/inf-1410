import { useEffect, useState } from 'react'
import PostalCodeSearch from './PostalCodeSearch.tsx'

type Health = {
  status: 'ok' | 'degraded'
  database: 'ok' | 'unavailable'
}

type HealthState =
  | { kind: 'loading' }
  | { kind: 'loaded'; health: Health }
  | { kind: 'error' }

function App() {
  const [state, setState] = useState<HealthState>({ kind: 'loading' })

  useEffect(() => {
    fetch('/api/health')
      // Un 503 renvoie quand même un corps JSON (base indisponible).
      .then((response) => response.json() as Promise<Health>)
      .then((health) => setState({ kind: 'loaded', health }))
      .catch(() => setState({ kind: 'error' }))
  }, [])

  return (
    <main>
      <h1>Ventes de garage</h1>
      <PostalCodeSearch />
      <h2>État du système</h2>
      {state.kind === 'loading' && <p>Vérification…</p>}
      {state.kind === 'error' && (
        <p className="ko">API injoignable : est-ce que FastAPI roule sur le port 8000?</p>
      )}
      {state.kind === 'loaded' && (
        <ul>
          <li className="ok">API : en ligne</li>
          <li className={state.health.database === 'ok' ? 'ok' : 'ko'}>
            Base de données : {state.health.database === 'ok' ? 'en ligne' : 'indisponible'}
          </li>
        </ul>
      )}
    </main>
  )
}

export default App
