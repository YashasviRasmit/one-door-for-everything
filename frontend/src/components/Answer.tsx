import { type MouseEvent, useState } from 'react'
import { type AskResponse, type Citation, DOMAIN_LABEL, type OfficialPdf, splitCitations } from '../api'
import { DOMAIN_STYLE } from '../theme'
import { isPdfUrl, useOpenViewer } from '../viewer-context'
import { CheckIcon, CopyIcon, ExternalIcon, FileIcon, InfoIcon, ShieldIcon } from './Icons'

export function IntentTag({ intent }: { intent: AskResponse['intent'] }) {
  const style = DOMAIN_STYLE[intent]
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-line bg-white px-2.5 py-0.5 text-xs font-medium text-ink"
      title="Detected topic of your question"
    >
      <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      <span className="sr-only">Detected topic: </span>
      {DOMAIN_LABEL[intent]}
    </span>
  )
}

function pageLabel(c: Citation) {
  return c.page ? `p. ${c.page}` : 'web page'
}

function citationHref(c: Citation) {
  return c.page ? `${c.url}#page=${c.page}` : c.url
}

/** Click handler that opens PDF citations in the built-in viewer (Ctrl/Cmd-click still opens a tab). */
function useCitationClick() {
  const open = useOpenViewer()
  return (c: Citation) => (e: MouseEvent<HTMLAnchorElement>) => {
    if (!isPdfUrl(c.url) || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    open({ sourceId: c.source_id, title: c.title, url: c.url, page: c.page, snippet: c.snippet })
  }
}

/** One card per distinct page: citations of two chunks from the same page share a card. */
function groupByPage(citations: Citation[]): Array<{ citation: Citation; ids: number[] }> {
  const groups = new Map<string, { citation: Citation; ids: number[] }>()
  for (const c of citations) {
    const key = citationHref(c)
    const g = groups.get(key)
    if (g) g.ids.push(c.id)
    else groups.set(key, { citation: c, ids: [c.id] })
  }
  return [...groups.values()]
}

export function CitationChip({ citation, ids = [citation.id] }: { citation: Citation; ids?: number[] }) {
  const onClick = useCitationClick()
  const pdf = isPdfUrl(citation.url)
  return (
    <a
      href={citationHref(citation)}
      onClick={onClick(citation)}
      target="_blank"
      rel="noopener noreferrer"
      title={citation.snippet}
      className="group flex h-full min-w-0 items-start gap-2.5 rounded-xl border border-line bg-paper/60 px-3 py-2.5 text-left text-xs text-ink transition hover:border-accent/50 hover:bg-accent-soft/60"
    >
      <span className="mt-px flex shrink-0 gap-0.5" aria-label={`Source ${ids.join(', ')}`}>
        {ids.map((id) => (
          <span
            key={id}
            aria-hidden
            className="flex h-5 min-w-5 items-center justify-center rounded-md bg-accent px-1 text-[11px] font-semibold text-white"
          >
            {id}
          </span>
        ))}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate font-medium">{citation.title}</span>
        <span className="mt-0.5 block text-muted">
          {pageLabel(citation)}
          {pdf && <span className="text-accent"> · view in app</span>}
        </span>
      </span>
      <ExternalIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted opacity-0 transition group-hover:opacity-100" />
      <span className="sr-only">{pdf ? '(opens the PDF viewer)' : '(opens in a new tab)'}</span>
    </a>
  )
}

const MAX_OFFICIAL_PDFS = 4

/** Official PDFs linked from the cited web pages, minus PDFs the answer already cites. */
function officialPdfs(citations: Citation[]): OfficialPdf[] {
  const cited = new Set(citations.map((c) => c.source_id))
  const seen = new Set<string>()
  const out: OfficialPdf[] = []
  for (const c of citations) {
    for (const p of c.official_pdfs ?? []) {
      if (cited.has(p.source_id) || seen.has(p.source_id)) continue
      seen.add(p.source_id)
      out.push(p)
    }
  }
  return out.slice(0, MAX_OFFICIAL_PDFS)
}

function OfficialPdfs({ pdfs }: { pdfs: OfficialPdf[] }) {
  const open = useOpenViewer()
  return (
    <div className="mt-3">
      <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">
        Official PDFs
      </h3>
      <ul className="flex flex-wrap gap-2">
        {pdfs.map((p) => (
          <li key={p.source_id}>
            <a
              href={p.url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => {
                if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return
                e.preventDefault()
                open({ sourceId: p.source_id, title: p.title, url: p.url })
              }}
              className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-line bg-white px-3 py-1 text-xs font-medium text-ink transition hover:border-accent/50 hover:bg-accent-soft/60"
            >
              <FileIcon className="h-3.5 w-3.5 shrink-0 text-accent" />
              <span className="truncate">{p.title}</span>
              <span className="sr-only">(opens the PDF viewer)</span>
            </a>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function AnswerBody({ response }: { response: AskResponse }) {
  const byId = new Map(response.citations.map((c) => [c.id, c]))
  const onClick = useCitationClick()
  return (
    <p className="whitespace-pre-line text-[15px] leading-7">
      {splitCitations(response.answer).map((part, i) => {
        if (typeof part === 'string') return <span key={i}>{part}</span>
        const c = byId.get(part)
        if (!c) return null
        return (
          <a
            key={i}
            href={citationHref(c)}
            onClick={onClick(c)}
            target="_blank"
            rel="noopener noreferrer"
            title={c.snippet}
            className="relative -top-1.5 mx-0.5 inline-flex h-4 min-w-4 items-center justify-center rounded bg-accent-soft px-1 text-[10px] font-semibold text-accent no-underline transition hover:bg-accent hover:text-white"
            aria-label={`Source ${part}: ${c.title}`}
          >
            {part}
          </a>
        )
      })}
    </p>
  )
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)
  if (!navigator.clipboard) return null
  return (
    <button
      type="button"
      onClick={() => {
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 1500)
        })
      }}
      className="ml-auto inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-xs text-muted transition hover:bg-stone-100 hover:text-ink"
    >
      {copied ? <CheckIcon className="h-3.5 w-3.5" /> : <CopyIcon className="h-3.5 w-3.5" />}
      {copied ? 'Copied' : 'Copy'}
    </button>
  )
}

export function AssistantMessage({ response }: { response: AskResponse }) {
  const plain = response.answer.replace(/\s*\[\d{1,2}\]/g, '')

  if (response.status !== 'answered') {
    const refused = response.status === 'refused'
    const Icon = refused ? ShieldIcon : InfoIcon
    return (
      <div className="flex gap-3">
        <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${refused ? 'text-muted' : 'text-amber-600'}`} />
        <div className="space-y-1">
          <p className="text-sm font-semibold">
            {refused ? "I can't help with that one" : 'Not in the official documents'}
          </p>
          <p className="text-sm leading-6 text-muted">{response.answer}</p>
          {!refused && (
            <p className="pt-1 text-xs text-muted">
              Topic: {DOMAIN_LABEL[response.intent]} · {(response.latency_ms / 1000).toFixed(1)}s
            </p>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <IntentTag intent={response.intent} />
        <span className="text-xs text-muted">{(response.latency_ms / 1000).toFixed(1)}s</span>
        <CopyButton text={plain} />
      </div>
      <AnswerBody response={response} />
      {response.citations.length > 0 && (
        <div className="border-t border-line pt-3">
          <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">
            Sources
          </h3>
          <ul className="grid gap-2 sm:grid-cols-2">
            {groupByPage(response.citations).map((g) => (
              <li key={g.ids[0]} className="min-w-0">
                <CitationChip citation={g.citation} ids={g.ids} />
              </li>
            ))}
          </ul>
          {officialPdfs(response.citations).length > 0 && (
            <OfficialPdfs pdfs={officialPdfs(response.citations)} />
          )}
        </div>
      )}
    </div>
  )
}
