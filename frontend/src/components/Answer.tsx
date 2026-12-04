import { Fragment, type MouseEvent, useState } from 'react'
import { type AskResponse, type Citation, DOMAIN_LABEL, type OfficialPdf, splitCitations, type Suggestion } from '../api'
import { parseBlocks, plainText, splitBold } from '../format'
import { DOMAIN_STYLE } from '../theme'
import { isPdfUrl, useOpenViewer } from '../viewer-context'
import { CheckIcon, CopyIcon, ExternalIcon, FileIcon, InfoIcon, ShieldIcon } from './Icons'

export function IntentTag({ intent }: { intent: AskResponse['intent'] }) {
  const style = DOMAIN_STYLE[intent]
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-[0.06em] ${style.tile}`}
      title="Detected topic of your question"
    >
      <style.Icon aria-hidden className="h-3.5 w-3.5" />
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

type SourceGroup = { citation: Citation; ids: number[]; pages: Citation[] }

/** One card per document; each distinct cited page of it becomes a page link on the card. */
function groupBySource(citations: Citation[]): SourceGroup[] {
  const groups = new Map<string, SourceGroup>()
  for (const c of citations) {
    const key = c.source_id || c.url
    const g = groups.get(key)
    if (!g) {
      groups.set(key, { citation: c, ids: [c.id], pages: [c] })
      continue
    }
    g.ids.push(c.id)
    if (!g.pages.some((p) => p.page === c.page)) g.pages.push(c)
  }
  for (const g of groups.values()) g.pages.sort((a, b) => (a.page ?? 0) - (b.page ?? 0))
  return [...groups.values()]
}

function SourceCard({ group }: { group: SourceGroup }) {
  const onClick = useCitationClick()
  const { citation, ids, pages } = group
  const pdf = isPdfUrl(citation.url)
  const first = pages[0]
  return (
    <div className="group relative flex h-full min-w-0 items-start gap-3 rounded-lg border border-line bg-surface px-3.5 py-3 text-xs text-ink transition duration-200 hover:bg-white hover:shadow-lift">
      <span className="mt-px flex shrink-0 gap-0.5" aria-label={`Source ${ids.join(', ')}`}>
        {ids.map((id) => (
          <span
            key={id}
            aria-hidden
            className="flex h-5 min-w-5 items-center justify-center rounded-[4px] border border-line bg-white px-1 font-mono text-[10.5px] font-medium text-ink-strong"
          >
            {id}
          </span>
        ))}
      </span>
      <span className="min-w-0 flex-1">
        {/* The title link covers the whole card (::after); the page links sit above it. */}
        <a
          href={citationHref(first)}
          onClick={onClick(first)}
          target="_blank"
          rel="noopener noreferrer"
          title={first.snippet}
          className="line-clamp-2 text-[13px] font-medium leading-5 text-ink-strong after:absolute after:inset-0 after:rounded-lg focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-accent"
        >
          {citation.title}
          <span className="sr-only">{pdf ? ' (opens the PDF viewer)' : ' (opens in a new tab)'}</span>
        </a>
        <span className="mt-1 flex flex-wrap items-center gap-1 text-muted">
          {pdf && first.page ? (
            pages.map((p) => (
              <a
                key={p.page}
                href={citationHref(p)}
                onClick={onClick(p)}
                target="_blank"
                rel="noopener noreferrer"
                title={p.snippet}
                className="relative z-10 rounded-[4px] border border-line bg-white px-1.5 py-px font-mono text-[10.5px] text-ink transition hover:border-ink-strong hover:text-ink-strong"
              >
                {pageLabel(p)}
              </a>
            ))
          ) : (
            <span className="font-mono text-[10.5px] uppercase tracking-[0.04em]">{pageLabel(first)}</span>
          )}
          {pdf && <span className="text-[11px]">· view in app</span>}
        </span>
      </span>
      <ExternalIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted opacity-0 transition group-hover:opacity-100" />
    </div>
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
      <h3 className="mb-2.5 font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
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
              className="inline-flex max-w-full items-start gap-1.5 rounded-lg border border-line bg-white px-3 py-1.5 text-left text-xs font-medium leading-5 text-ink-strong transition duration-200 hover:shadow-lift"
            >
              <FileIcon className="mt-[3px] h-3.5 w-3.5 shrink-0 text-muted" />
              <span className="line-clamp-2">{p.title}</span>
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

  const inline = (text: string) =>
    splitBold(text).map((run, j) => {
      const parts = splitCitations(run.text).map((part, i) => {
        if (typeof part === 'string') return <Fragment key={i}>{part}</Fragment>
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
            className="relative -top-1.5 mx-0.5 inline-flex h-4 min-w-4 items-center justify-center rounded-[4px] border border-line bg-surface px-1 font-mono text-[10px] text-ink-strong no-underline transition hover:border-ink-strong hover:bg-ink-strong hover:text-white"
            aria-label={`Source ${part}: ${c.title}`}
          >
            {part}
          </a>
        )
      })
      return run.bold ? (
        <strong key={j} className="font-semibold text-ink-strong">
          {parts}
        </strong>
      ) : (
        <Fragment key={j}>{parts}</Fragment>
      )
    })

  return (
    <div className="space-y-3 text-[15.5px] leading-7 text-ink">
      {parseBlocks(response.answer).map((b, i) => {
        if (b.kind === 'p') return <p key={i}>{inline(b.text)}</p>
        const List = b.kind
        return (
          <List
            key={i}
            className={`space-y-1 pl-5 marker:text-muted ${b.kind === 'ul' ? 'list-disc' : 'list-decimal'}`}
          >
            {b.items.map((item, k) => (
              <li key={k} className="pl-1">
                {inline(item)}
              </li>
            ))}
          </List>
        )
      })}
    </div>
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
      className="ml-auto inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-xs text-muted transition hover:bg-accent-soft hover:text-ink-strong active:scale-[0.98]"
    >
      {copied ? <CheckIcon className="h-3.5 w-3.5" /> : <CopyIcon className="h-3.5 w-3.5" />}
      {copied ? 'Copied' : 'Copy'}
    </button>
  )
}

/** The closest official documents, shown when no passage answers the question. */
function Suggestions({ items }: { items: Suggestion[] }) {
  const open = useOpenViewer()
  return (
    <div className="pt-2">
      <h3 className="mb-2.5 font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
        Closest official documents
      </h3>
      <ul className="flex flex-wrap gap-2">
        {items.map((s) => {
          const pdf = isPdfUrl(s.url)
          return (
            <li key={`${s.source_id}:${s.page ?? 0}`} className="min-w-0 max-w-full">
              <a
                href={s.page ? `${s.url}#page=${s.page}` : s.url}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => {
                  if (!pdf || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return
                  e.preventDefault()
                  open({ sourceId: s.source_id, title: s.title, url: s.url, page: s.page })
                }}
                className="inline-flex max-w-full items-start gap-1.5 rounded-lg border border-line bg-white px-3 py-1.5 text-left text-xs font-medium leading-5 text-ink-strong transition duration-200 hover:shadow-lift"
              >
                <FileIcon className="mt-[3px] h-3.5 w-3.5 shrink-0 text-muted" />
                <span className="line-clamp-2">{s.title}</span>
                {s.page ? <span className="mt-px shrink-0 font-mono text-[10.5px] text-muted">p. {s.page}</span> : null}
                <span className="sr-only">{pdf ? '(opens the PDF viewer)' : '(opens in a new tab)'}</span>
              </a>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function AssistantMessage({ response }: { response: AskResponse }) {
  const plain = plainText(response.answer)

  if (response.status !== 'answered') {
    const refused = response.status === 'refused'
    const Icon = refused ? ShieldIcon : InfoIcon
    return (
      <div className="flex gap-3">
        <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${refused ? 'text-muted' : 'text-pale-yellow-ink'}`} />
        <div className="min-w-0 space-y-1">
          <p className="font-serif text-lg leading-6 tracking-[-0.01em] text-ink-strong">
            {refused ? "I can't help with that one" : 'No direct answer in the official documents'}
          </p>
          <p className="text-sm leading-6 text-ink">{response.answer}</p>
          {!refused && (response.suggestions?.length ?? 0) > 0 && (
            <Suggestions items={response.suggestions!} />
          )}
          {!refused && (
            <p className="pt-1 font-mono text-[10.5px] uppercase tracking-[0.06em] text-muted">
              Topic: {DOMAIN_LABEL[response.intent]} · {(response.latency_ms / 1000).toFixed(1)}s
            </p>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2.5">
        <IntentTag intent={response.intent} />
        <span className="font-mono text-[11px] text-muted">{(response.latency_ms / 1000).toFixed(1)}s</span>
        <CopyButton text={plain} />
      </div>
      <AnswerBody response={response} />
      {response.citations.length > 0 && (
        <div className="border-t border-line pt-4">
          <h3 className="mb-2.5 font-mono text-[10.5px] uppercase tracking-[0.08em] text-muted">
            Sources
          </h3>
          <ul className="grid gap-2 sm:grid-cols-2">
            {groupBySource(response.citations).map((g) => (
              <li key={g.ids[0]} className="min-w-0">
                <SourceCard group={g} />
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
