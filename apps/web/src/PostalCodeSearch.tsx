import { useState, type FormEvent } from 'react'

type Region = {
  id: number
  name: string
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'found'; region: Region }
  | { kind: 'error'; message: string }

// Même format que extract_prefix (ventes-de-garage-core) : l'API reste l'autorité,
// ceci évite seulement un aller-retour pour une faute de frappe.
const POSTAL_CODE_PATTERN = '\\s*[A-Za-z][0-9][A-Za-z] ?[0-9][A-Za-z][0-9]\\s*'

async function findRegion(postalCode: string): Promise<SearchState> {
  const response = await fetch(
    `/api/regions/by-postal-code/${encodeURIComponent(postalCode.trim())}`,
  )
  if (response.ok) {
    return { kind: 'found', region: (await response.json()) as Region }
  }
  // 404 (non couvert) et 422 (invalide) : l'API fournit un message en français.
  if (response.status === 404 || response.status === 422) {
    const { detail } = (await response.json()) as { detail: string }
    return { kind: 'error', message: detail }
  }
  throw new Error(`Réponse inattendue de l'API : ${response.status}`)
}

function PostalCodeSearch() {
  const [postalCode, setPostalCode] = useState('')
  const [state, setState] = useState<SearchState>({ kind: 'idle' })

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setState({ kind: 'loading' })
    try {
      setState(await findRegion(postalCode))
    } catch {
      setState({
        kind: 'error',
        message: 'La recherche est impossible pour le moment. Réessayez plus tard.',
      })
    }
  }

  return (
    <section>
      <h2>Trouver ma région</h2>
      <form className="postal-code-search" onSubmit={handleSubmit}>
        <label htmlFor="postal-code">Code postal</label>
        <input
          id="postal-code"
          name="postal-code"
          autoComplete="postal-code"
          placeholder="A1A 1A1"
          title="Format attendu : A1A 1A1"
          pattern={POSTAL_CODE_PATTERN}
          required
          value={postalCode}
          onChange={(event) => setPostalCode(event.target.value)}
        />
        <button type="submit" disabled={state.kind === 'loading'}>
          Rechercher
        </button>
      </form>
      {/* Toujours présent, pour que les lecteurs d'écran annoncent le résultat. */}
      <div role="status">
        {state.kind === 'loading' && <p>Recherche…</p>}
        {state.kind === 'found' && <p className="ok">Votre région : {state.region.name}</p>}
        {state.kind === 'error' && <p className="ko">{state.message}</p>}
      </div>
    </section>
  )
}

export default PostalCodeSearch
