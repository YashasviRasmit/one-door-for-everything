import { useEffect, useState } from 'react'
import { DOMAIN_LABEL, type Source, api } from '../api'
import { DOMAIN_STYLE } from '../theme'
import { useOpenViewer } from '../viewer-context'
import { ExternalIcon } from './Icons'

const ORDER: Source['domain'][] = ['academics', 'hostel', 'placements', 'policy']

export function Sources() {
  const [sources, setSources] = useState<Source[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const openViewer = useOpenViewer()

  useEffect(() => {
    api.sources().then(setSources, (e: Error) => setError(e.message))
  }, [])

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 sm:py-12">
        <h2 className="text-3xl font-semibold tracking-tight">Indexed sources</h2>
        <p className="mt-3 max-w-xl text-[15px] leading-7 text-muted">
          Every answer is built only from these public Bennett University pages and PDFs. Nothing
          behind a student login is included.
        </p>
        {sources && (
          <ul className="mt-6 flex flex-wrap gap-2" aria-label="Documents per area">
            {ORDER.map((d) => {
              const n = sources.filter((s) => s.domain === d).length
              if (!n) return null
              return (
                <li key={d}>
                  <a
                    href={`#h-${d}`}
                    onClick={(e) => {
                      e.preventDefault()
                      document.getElementById(`h-${d}`)?.scrollIntoView?.({ behavior: 'smooth' })
                    }}
                    className="inline-flex items-center gap-1.5 rounded-full border border-line bg-white px-3 py-1 text-xs font-medium shadow-card transition hover:border-accent/40"
                  >
                    <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${DOMAIN_STYLE[d].dot}`} />
                    {DOMAIN_LABEL[d]} · {n}
                  </a>
                </li>
              )
            })}
          </ul>
        )}
        {error && (
          <p role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
            Couldn't load sources: {error}
          </p>
        )}
        {!sources && !error && (
          <div className="mt-8 space-y-3" aria-label="Loading sources">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-14 animate-pulse rounded-xl bg-stone-200/60" />
            ))}
          </div>
        )}
        {sources &&
          ORDER.map((domain) => {
            const list = sources.filter((s) => s.domain === domain)
            if (!list.length) return null
            const style = DOMAIN_STYLE[domain]
            return (
              <section key={domain} className="mt-10 scroll-mt-20" id={`h-${domain}`} aria-labelledby={`t-${domain}`}>
                <h3 id={`t-${domain}`} className="flex items-center gap-2.5 text-base font-semibold">
                  <span aria-hidden className={`flex h-7 w-7 items-center justify-center rounded-lg ${style.tile}`}>
                    <style.Icon className="h-4 w-4" />
                  </span>
                  {DOMAIN_LABEL[domain]} <span className="font-normal text-muted">({list.length})</span>
                </h3>
                <ul className="mt-3 divide-y divide-line overflow-hidden rounded-2xl border border-line bg-white shadow-card">
                  {list.map((s) => {
                    const pdf = s.pdf ?? s.url.toLowerCase().endsWith('.pdf')
                    return (
                      <li key={s.id}>
                        <a
                          href={s.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={(e) => {
                            if (!pdf || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return
                            e.preventDefault()
                            openViewer({ sourceId: s.id, title: s.title, url: s.url })
                          }}
                          className="group flex items-center gap-3 px-4 py-3 transition hover:bg-paper"
                        >
                          <span
                            className={`w-10 shrink-0 rounded-md py-0.5 text-center text-[10px] font-semibold tracking-wide ${
                              pdf ? 'bg-red-50 text-red-700' : 'bg-sky-50 text-sky-700'
                            }`}
                          >
                            {pdf ? 'PDF' : 'WEB'}
                          </span>
                          <span className="min-w-0 flex-1 truncate text-sm group-hover:text-accent">
                            {s.title}
                            <span className="sr-only">
                              {pdf ? ' (opens the PDF viewer)' : ' (opens in a new tab)'}
                            </span>
                          </span>
                          <span className="hidden shrink-0 text-xs text-muted sm:inline">
                            fetched {s.fetched_at.slice(0, 10)}
                          </span>
                          <ExternalIcon className="h-3.5 w-3.5 shrink-0 text-muted opacity-40 transition group-hover:opacity-100" />
                        </a>
                      </li>
                    )
                  })}
                </ul>
              </section>
            )
          })}
      </div>
    </div>
  )
}
