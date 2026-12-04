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
      <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 sm:py-20">
        <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-muted">
          {sources ? `${sources.length} documents` : 'Documents'}
        </p>
        <h2 className="mt-4 font-serif text-[2.6rem] leading-[1.08] font-normal tracking-[-0.03em] text-ink-strong sm:text-5xl">
          Indexed sources
        </h2>
        <p className="mt-3 max-w-xl text-[15px] leading-7 text-muted">
          Every answer is built only from these public Bennett University pages and PDFs. Nothing
          behind a student login is included.
        </p>
        {sources && (
          <ul className="mt-8 flex flex-wrap gap-2" aria-label="Documents per area">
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
                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-[0.06em] transition hover:opacity-80 ${DOMAIN_STYLE[d].tile}`}
                  >
                    {DOMAIN_LABEL[d]} · {n}
                  </a>
                </li>
              )
            })}
          </ul>
        )}
        {error && (
          <p role="alert" className="mt-6 rounded-lg border border-pale-red-ink/15 bg-pale-red p-4 text-sm text-pale-red-ink">
            Couldn't load sources: {error}
          </p>
        )}
        {!sources && !error && (
          <div className="mt-8 space-y-3" aria-label="Loading sources">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-14 animate-pulse rounded-lg bg-accent-soft" />
            ))}
          </div>
        )}
        {sources &&
          ORDER.map((domain) => {
            const list = sources.filter((s) => s.domain === domain)
            if (!list.length) return null
            const style = DOMAIN_STYLE[domain]
            return (
              <section key={domain} className="mt-14 scroll-mt-20" id={`h-${domain}`} aria-labelledby={`t-${domain}`}>
                <h3 id={`t-${domain}`} className="flex items-center gap-2.5 font-serif text-2xl font-normal tracking-[-0.02em] text-ink-strong">
                  <span aria-hidden className={`flex h-7 w-7 items-center justify-center rounded-md ${style.tile}`}>
                    <style.Icon className="h-4 w-4" />
                  </span>
                  {DOMAIN_LABEL[domain]} <span className="font-mono text-xs text-muted">{list.length}</span>
                </h3>
                <ul className="mt-4 divide-y divide-line overflow-hidden rounded-xl border border-line bg-white">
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
                          className="group flex items-center gap-3 px-4 py-3.5 transition hover:bg-surface"
                        >
                          <span
                            className={`w-10 shrink-0 rounded-[4px] py-0.5 text-center font-mono text-[10px] tracking-[0.06em] ${
                              pdf ? 'bg-pale-red text-pale-red-ink' : 'bg-pale-blue text-pale-blue-ink'
                            }`}
                          >
                            {pdf ? 'PDF' : 'WEB'}
                          </span>
                          <span className="line-clamp-2 min-w-0 flex-1 text-sm leading-5 text-ink-strong">
                            {s.title}
                            <span className="sr-only">
                              {pdf ? ' (opens the PDF viewer)' : ' (opens in a new tab)'}
                            </span>
                          </span>
                          <span className="hidden shrink-0 font-mono text-[11px] text-muted sm:inline">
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
