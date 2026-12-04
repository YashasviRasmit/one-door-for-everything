import {
  GlobalWorkerOptions,
  type PDFDocumentProxy,
  type RenderTask,
  TextLayer,
  getDocument,
} from 'pdfjs-dist'
import workerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { type FormEvent, useEffect, useRef, useState } from 'react'
import { pdfUrl } from '../api'
import { highlight } from '../highlight'
import type { ViewerDoc } from '../viewer-context'
import {
  ChevronLeftIcon,
  ChevronRightIcon,
  CloseIcon,
  DownloadIcon,
  ExternalIcon,
  FileIcon,
  MinusIcon,
  PlusIcon,
} from './Icons'

GlobalWorkerOptions.workerSrc = workerSrc

const ZOOMS = [0.5, 0.75, 1, 1.25, 1.5, 2, 3]

type TextState = 'pending' | 'highlighted' | 'not-found' | 'scanned'

export default function PdfViewer({ doc, onClose }: { doc: ViewerDoc; onClose: () => void }) {
  const citedPage = doc.page && doc.page > 0 ? doc.page : null
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [page, setPageState] = useState(citedPage ?? 1)
  const [pageInput, setPageInput] = useState(String(citedPage ?? 1))
  const [zoom, setZoom] = useState<number | 'fit'>('fit')
  const [scale, setScale] = useState(1)
  const [width, setWidth] = useState(0)
  // What the last finished render showed; the page is "rendering" until it matches the request.
  const [done, setDone] = useState<{ key: string; text: TextState } | null>(null)
  const [quoteOpen, setQuoteOpen] = useState(false)

  const scrollRef = useRef<HTMLDivElement>(null)
  const pageRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const textRef = useRef<HTMLDivElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)

  const pages = pdf?.numPages ?? 0
  const onCitedPage = citedPage !== null && page === citedPage
  const renderKey = `${page}|${zoom}|${width}`
  const rendering = done?.key !== renderKey
  const textState: TextState = rendering ? 'pending' : (done?.text ?? 'pending')

  /** Change page (clamped), keeping the page-number box in step. */
  const setPage = (next: number | ((n: number) => number)) =>
    setPageState((n) => {
      const v = typeof next === 'function' ? next(n) : next
      const clamped = Math.max(1, pages ? Math.min(v, pages) : v)
      setPageInput(String(clamped))
      return clamped
    })

  // Load the document.
  useEffect(() => {
    const task = getDocument({ url: pdfUrl(doc.sourceId) })
    let alive = true
    task.promise.then(
      (p) => {
        if (!alive) return
        setPdf(p)
        setPageState((n) => Math.min(Math.max(1, n), p.numPages))
      },
      (e: unknown) => alive && setError(e instanceof Error ? e.message : 'Could not open this PDF.'),
    )
    return () => {
      alive = false
      void task.destroy()
    }
  }, [doc.sourceId])

  // Track the available width (fit-to-width zoom, window resizes).
  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const ro = new ResizeObserver(() => setWidth(el.clientWidth))
    ro.observe(el)
    setWidth(el.clientWidth)
    return () => ro.disconnect()
  }, [])

  // Render the current page: canvas, then a text layer for selection and highlighting.
  useEffect(() => {
    if (!pdf || !width) return
    let cancelled = false
    let task: RenderTask | null = null
    let layer: TextLayer | null = null
    const key = `${page}|${zoom}|${width}`
    ;(async () => {
      const p = await pdf.getPage(page)
      if (cancelled) return
      const base = p.getViewport({ scale: 1 })
      const s = zoom === 'fit' ? Math.max(0.4, Math.min(3, (width - 32) / base.width)) : zoom
      const viewport = p.getViewport({ scale: s })
      const dpr = window.devicePixelRatio || 1
      const canvas = canvasRef.current
      const box = pageRef.current
      const text = textRef.current
      if (!canvas || !box || !text) return
      canvas.width = Math.floor(viewport.width * dpr)
      canvas.height = Math.floor(viewport.height * dpr)
      canvas.style.width = `${viewport.width}px`
      canvas.style.height = `${viewport.height}px`
      box.style.width = `${viewport.width}px`
      box.style.height = `${viewport.height}px`
      setScale(s)

      task = p.render({
        canvas,
        viewport,
        transform: dpr === 1 ? undefined : [dpr, 0, 0, dpr, 0, 0],
      })
      await task.promise
      if (cancelled) return

      text.replaceChildren()
      text.style.setProperty('--total-scale-factor', String(s))
      layer = new TextLayer({ textContentSource: p.streamTextContent(), container: text, viewport })
      await layer.render()
      if (cancelled) return

      const chars = layer.textContentItemsStr.join('').trim().length
      if (chars < 20) {
        setDone({ key, text: 'scanned' }) // image-only (OCR'd) page: nothing to highlight
      } else if (citedPage === page && doc.snippet) {
        const hits = highlight(layer.textDivs, doc.snippet)
        setDone({ key, text: hits.length ? 'highlighted' : 'not-found' })
        if (hits.length) {
          hits[0].scrollIntoView?.({ block: 'center' })
          return
        }
      } else {
        setDone({ key, text: 'not-found' })
      }
      scrollRef.current?.scrollTo?.({ top: 0 })
    })().catch((e: unknown) => {
      const name = (e as { name?: string })?.name
      if (!cancelled && name !== 'RenderingCancelledException' && name !== 'AbortException') {
        setError(e instanceof Error ? e.message : 'Could not render this page.')
      }
    })
    return () => {
      cancelled = true
      task?.cancel()
      layer?.cancel()
    }
  }, [pdf, page, zoom, width, citedPage, doc.snippet])

  // Move focus into the dialog once, when it opens.
  useEffect(() => closeRef.current?.focus(), [])

  // Keyboard: Esc closes, arrows turn pages (not while typing in the page box).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
      if ((e.target as HTMLElement)?.tagName === 'INPUT') return
      if (e.key === 'ArrowRight' || e.key === 'PageDown') turn(1)
      if (e.key === 'ArrowLeft' || e.key === 'PageUp') turn(-1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  function turn(dir: 1 | -1) {
    setPage((n) => n + dir)
  }

  function goTo(e: FormEvent) {
    e.preventDefault()
    const n = Number.parseInt(pageInput, 10)
    if (Number.isFinite(n) && pages) setPage(n)
    else setPageInput(String(page))
  }

  function zoomBy(dir: 1 | -1) {
    const next =
      dir > 0 ? ZOOMS.find((z) => z > scale + 0.01) : [...ZOOMS].reverse().find((z) => z < scale - 0.01)
    setZoom(next ?? (dir > 0 ? ZOOMS[ZOOMS.length - 1] : ZOOMS[0]))
  }

  const btn =
    'flex h-8 w-8 items-center justify-center rounded-md text-muted transition hover:bg-accent-soft hover:text-ink-strong active:scale-[0.96] disabled:pointer-events-none disabled:opacity-35'
  const snippet = doc.snippet?.replace(/…$/, '…')

  return (
    <div className="fixed inset-0 z-50 flex" role="presentation">
      <div aria-hidden className="hidden flex-1 bg-ink/35 backdrop-blur-[2px] md:block" onClick={onClose} />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="pdf-title"
        className="rise flex h-full w-full flex-col border-l border-line bg-paper md:w-[min(880px,72vw)]"
      >
        <header className="border-b border-line bg-white">
          <div className="flex items-center gap-3 px-4 py-3">
            <span aria-hidden className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-pale-red text-pale-red-ink">
              <FileIcon className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <h2 id="pdf-title" className="truncate text-sm font-semibold">
                {doc.title}
              </h2>
              <p className="text-xs text-muted">
                PDF{pages ? ` · ${pages} pages` : ''}
                {citedPage ? ` · cited on page ${citedPage}` : ''}
              </p>
            </div>
            <a
              href={doc.url}
              target="_blank"
              rel="noopener noreferrer"
              className={btn}
              title="Open the original on bennett.edu.in"
            >
              <ExternalIcon className="h-4 w-4" />
              <span className="sr-only">Open the original (new tab)</span>
            </a>
            <a href={pdfUrl(doc.sourceId)} download className={btn} title="Download PDF">
              <DownloadIcon className="h-4 w-4" />
              <span className="sr-only">Download PDF</span>
            </a>
            <button ref={closeRef} type="button" onClick={onClose} className={btn} title="Close (Esc)">
              <CloseIcon className="h-[18px] w-[18px]" />
              <span className="sr-only">Close viewer</span>
            </button>
          </div>

          <div className="flex items-center gap-1 border-t border-line px-3 py-1.5">
            <button
              type="button"
              className={btn}
              onClick={() => turn(-1)}
              disabled={page <= 1}
              aria-label="Previous page"
            >
              <ChevronLeftIcon className="h-4 w-4" />
            </button>
            <form onSubmit={goTo} className="flex items-center gap-1.5 text-xs text-muted">
              <label htmlFor="pdf-page" className="sr-only">
                Page number
              </label>
              <input
                id="pdf-page"
                inputMode="numeric"
                value={pageInput}
                onChange={(e) => setPageInput(e.target.value.replace(/\D/g, ''))}
                onBlur={goTo}
                className="h-7 w-11 rounded-md border border-line bg-white text-center text-sm text-ink tabular-nums focus:border-accent focus:outline-none"
              />
              <span>of {pages || '…'}</span>
            </form>
            <button
              type="button"
              className={btn}
              onClick={() => turn(1)}
              disabled={!pages || page >= pages}
              aria-label="Next page"
            >
              <ChevronRightIcon className="h-4 w-4" />
            </button>
            {citedPage && !onCitedPage && (
              <button
                type="button"
                onClick={() => setPage(citedPage)}
                className="ml-1 rounded-md border border-line bg-white px-2 py-1 text-xs font-medium text-ink-strong transition hover:bg-ink-strong hover:text-white"
              >
                Back to cited page {citedPage}
              </button>
            )}
            <div className="ml-auto flex items-center gap-1">
              <button type="button" className={btn} onClick={() => zoomBy(-1)} aria-label="Zoom out">
                <MinusIcon className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setZoom('fit')}
                className="min-w-16 rounded-md px-1.5 py-1 text-xs tabular-nums text-muted transition hover:bg-accent-soft hover:text-ink-strong"
                title="Fit to width"
              >
                {zoom === 'fit' ? 'Fit width' : `${Math.round(scale * 100)}%`}
              </button>
              <button type="button" className={btn} onClick={() => zoomBy(1)} aria-label="Zoom in">
                <PlusIcon className="h-4 w-4" />
              </button>
            </div>
          </div>

          {snippet && (
            <div className="border-t border-pale-yellow-ink/15 bg-pale-yellow px-4 py-2.5 text-xs text-ink-strong">
              <div className="flex items-start gap-2">
                <span aria-hidden className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-pale-yellow-ink" />
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">
                    Cited passage
                    <span className="font-normal text-pale-yellow-ink" aria-live="polite">
                      {onCitedPage && textState === 'highlighted' && ' · highlighted on this page'}
                      {onCitedPage && textState === 'scanned' && ' · this page is a scan, so it can’t be highlighted'}
                      {onCitedPage && textState === 'not-found' && ' · on this page'}
                    </span>
                  </p>
                  <p className={`mt-0.5 leading-5 ${quoteOpen ? '' : 'line-clamp-2'}`}>{snippet}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setQuoteOpen((o) => !o)}
                  className="shrink-0 rounded px-1.5 py-0.5 font-medium text-pale-yellow-ink hover:bg-white/60"
                  aria-expanded={quoteOpen}
                >
                  {quoteOpen ? 'Less' : 'More'}
                </button>
              </div>
            </div>
          )}
        </header>

        <div ref={scrollRef} className="relative min-h-0 flex-1 overflow-auto">
          {error ? (
            <div role="alert" className="m-6 rounded-lg border border-pale-red-ink/15 bg-pale-red p-4 text-sm text-pale-red-ink">
              Couldn’t open this PDF: {error}{' '}
              <a href={doc.url} target="_blank" rel="noopener noreferrer" className="font-medium underline">
                Open the original instead
              </a>
              .
            </div>
          ) : (
            <div className="flex min-w-fit justify-center p-4">
              <div ref={pageRef} className="relative bg-white shadow-card ring-1 ring-black/5">
                <canvas ref={canvasRef} className="block" aria-label={`Page ${page} of ${doc.title}`} />
                <div ref={textRef} className="textLayer" />
                {rendering && (
                  <div className="absolute inset-0 flex min-h-40 min-w-40 items-center justify-center bg-white/70">
                    <span className="flex items-center gap-1.5 text-sm text-muted">
                      <span className="dot h-1.5 w-1.5 rounded-full bg-ink-strong" />
                      <span className="dot h-1.5 w-1.5 rounded-full bg-ink-strong" />
                      <span className="dot h-1.5 w-1.5 rounded-full bg-ink-strong" />
                      <span className="ml-1">Loading page…</span>
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
