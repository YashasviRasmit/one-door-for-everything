import { useEffect, useState } from 'react'
import { DOMAIN_LABEL, type Source, api } from '../api'

const ORDER: Source['domain'][] = ['academics', 'hostel', 'placements', 'policy']

export function Sources() {
  const [sources, setSources] = useState<Source[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.sources().then(setSources, (e: Error) => setError(e.message))
  }, [])

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
        <h2 className="text-2xl font-semibold tracking-tight">Indexed sources</h2>
        <p className="mt-2 text-muted">
          Every answer is built only from these public Bennett University pages and PDFs.
        </p>
        {error && (
          <p role="alert" className="mt-6 text-red-700">
            Couldn't load sources: {error}
          </p>
        )}
        {!sources && !error && <p className="mt-6 text-muted">Loading…</p>}
        {sources &&
          ORDER.map((domain) => {
            const list = sources.filter((s) => s.domain === domain)
            if (!list.length) return null
            return (
              <section key={domain} className="mt-8" aria-labelledby={`h-${domain}`}>
                <h3 id={`h-${domain}`} className="text-sm font-semibold uppercase tracking-wide text-accent">
                  {DOMAIN_LABEL[domain]} <span className="text-muted">({list.length})</span>
                </h3>
                <ul className="mt-3 divide-y divide-line rounded-xl border border-line bg-white">
                  {list.map((s) => (
                    <li key={s.id} className="flex items-center justify-between gap-4 px-4 py-3">
                      <a
                        href={s.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="min-w-0 truncate hover:text-accent hover:underline"
                      >
                        {s.title}
                        <span className="sr-only"> (opens in a new tab)</span>
                      </a>
                      <span className="shrink-0 text-xs text-muted">
                        {s.url.toLowerCase().endsWith('.pdf') ? 'PDF' : 'Web'} · {s.fetched_at.slice(0, 10)}
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            )
          })}
      </div>
    </div>
  )
}
