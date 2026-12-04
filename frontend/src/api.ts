export type Intent = 'academics' | 'hostel' | 'placements' | 'policy' | 'other'

export interface Citation {
  id: number
  title: string
  url: string
  page: number | null
  snippet: string
  source_id: string
  /** Indexed official PDFs that a cited web page links to, most relevant first. */
  official_pdfs?: OfficialPdf[]
}

export interface OfficialPdf {
  source_id: string
  title: string
  url: string
}

export interface AskResponse {
  answer: string
  citations: Citation[]
  intent: Intent
  latency_ms: number
  status: 'answered' | 'not_found' | 'refused'
  /** When nothing answers the question: the closest official documents, best first. */
  suggestions?: Suggestion[]
}

export interface Suggestion {
  source_id: string
  title: string
  url: string
  page: number | null
}

export interface Source {
  id: string
  title: string
  domain: Exclude<Intent, 'other'>
  url: string
  fetched_at: string
  pdf: boolean
}

export interface Health {
  status: string
  documents: number
  chunks: number
  embedding_model: string
  llm: string
  classifier: string
}

/** Base URL of the backend. Empty in dev (Vite proxies /api), set VITE_API_URL in production. */
const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? ''

const UNREACHABLE =
  "Can't reach the One Door server right now. Please try again in a moment." +
  (import.meta.env.DEV ? ' (Dev: is the API running on port 8000? Start it with `npm run dev`.)' : '')

/** The API could not be reached (down, still starting, or offline): worth retrying. */
export class ServerUnreachableError extends Error {
  constructor() {
    super(UNREACHABLE)
    this.name = 'ServerUnreachableError'
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, init)
  } catch {
    throw new ServerUnreachableError() // network error: server down or offline
  }
  if (!res.ok) {
    let detail: string | null = null
    try {
      const body = (await res.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* no JSON body */
    }
    // A 5xx without an API error body comes from the dev proxy or a gateway: the API is not up.
    if (detail === null && res.status >= 500) throw new ServerUnreachableError()
    throw new Error(detail ?? `Request failed (${res.status})`)
  }
  return (await res.json()) as T
}

export const api = {
  ask: (question: string) =>
    request<AskResponse>('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    }),
  sources: () => request<Source[]>('/api/sources'),
  health: () => request<Health>('/api/health'),
}

/** URL of the stored copy of a PDF source, served by the API for the built-in viewer. */
export const pdfUrl = (sourceId: string) => `${BASE}/api/sources/${encodeURIComponent(sourceId)}/pdf`

export const DOMAIN_LABEL: Record<Intent, string> = {
  academics: 'Academics',
  hostel: 'Hostel & campus',
  placements: 'Placements',
  policy: 'Policies',
  other: 'General',
}

/** Split an answer into text and [n] citation markers. */
export function splitCitations(answer: string): Array<string | number> {
  const parts: Array<string | number> = []
  const re = /\[(\d{1,2})\]/g
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(answer)) !== null) {
    if (m.index > last) parts.push(answer.slice(last, m.index))
    parts.push(Number(m[1]))
    last = m.index + m[0].length
  }
  if (last < answer.length) parts.push(answer.slice(last))
  return parts
}
