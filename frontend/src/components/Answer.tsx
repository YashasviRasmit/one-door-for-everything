import { type AskResponse, type Citation, DOMAIN_LABEL, splitCitations } from '../api'

export function IntentTag({ intent }: { intent: AskResponse['intent'] }) {
  return (
    <span
      className="inline-flex items-center rounded-full border border-line bg-white px-2 py-0.5 text-xs font-medium text-muted"
      title="Detected topic — the search was limited to documents in this area"
    >
      <span className="sr-only">Detected topic: </span>
      {DOMAIN_LABEL[intent]}
    </span>
  )
}

function pageLabel(c: Citation) {
  return c.page ? `p. ${c.page}` : 'web page'
}

export function CitationChip({ citation }: { citation: Citation }) {
  const href = citation.page ? `${citation.url}#page=${citation.page}` : citation.url
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      title={citation.snippet}
      className="group inline-flex max-w-full items-center gap-2 rounded-lg border border-line bg-white px-2.5 py-1.5 text-left text-xs text-ink transition hover:border-accent hover:bg-accent-soft"
    >
      <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-accent text-[11px] font-semibold text-white">
        {citation.id}
      </span>
      <span className="truncate">
        {citation.title}
        <span className="text-muted"> · {pageLabel(citation)}</span>
      </span>
      <span className="sr-only">(opens in a new tab)</span>
    </a>
  )
}

export function AnswerBody({ response }: { response: AskResponse }) {
  const byId = new Map(response.citations.map((c) => [c.id, c]))
  return (
    <p className="whitespace-pre-line leading-relaxed">
      {splitCitations(response.answer).map((part, i) => {
        if (typeof part === 'string') return <span key={i}>{part}</span>
        const c = byId.get(part)
        if (!c) return null
        return (
          <a
            key={i}
            href={c.page ? `${c.url}#page=${c.page}` : c.url}
            target="_blank"
            rel="noopener noreferrer"
            className="mx-0.5 align-super text-[11px] font-semibold text-accent underline-offset-2 hover:underline"
            aria-label={`Source ${part}: ${c.title}`}
          >
            [{part}]
          </a>
        )
      })}
    </p>
  )
}

export function AssistantMessage({ response }: { response: AskResponse }) {
  const muted = response.status !== 'answered'
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {response.status !== 'refused' && <IntentTag intent={response.intent} />}
        <span className="text-xs text-muted">{(response.latency_ms / 1000).toFixed(1)}s</span>
      </div>
      <div className={muted ? 'text-muted' : ''}>
        <AnswerBody response={response} />
      </div>
      {response.citations.length > 0 && (
        <div>
          <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">Sources</h3>
          <ul className="flex flex-col gap-1.5 sm:flex-row sm:flex-wrap">
            {response.citations.map((c) => (
              <li key={c.id} className="min-w-0">
                <CitationChip citation={c} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
