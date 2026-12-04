import { type FormEvent, type KeyboardEvent, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { type AskResponse, type Health, type Intent, ServerUnreachableError, api } from '../api'
import { DOMAIN_STYLE } from '../theme'
import { AssistantMessage } from './Answer'
import { DoorIcon, PlusIcon, SendIcon } from './Icons'

type Message =
  | { id: number; role: 'user'; text: string }
  | { id: number; role: 'assistant'; response: AskResponse }
  | { id: number; role: 'error'; text: string }

const EXAMPLES: Array<{ intent: Intent; domain: string; question: string }> = [
  { intent: 'academics', domain: 'Academics', question: 'What is the minimum attendance needed to sit the end-term exam?' },
  { intent: 'hostel', domain: 'Hostel', question: 'Are hostel rooms air-conditioned, and how many students share a room?' },
  { intent: 'placements', domain: 'Placements', question: 'What is the dress code for placement days?' },
  { intent: 'policy', domain: 'Policies', question: 'How much of my fee is refunded if I withdraw before classes start?' },
]

const MAX = 500

function Avatar() {
  return (
    <span
      aria-hidden
      className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-accent to-accent-strong text-white shadow-sm"
    >
      <DoorIcon className="h-4 w-4" />
    </span>
  )
}

/** How long a question waits for a server that is still starting (the API needs ~30 s to load). */
const RETRY_MS = import.meta.env.MODE === 'test' ? 0 : 60_000
const RETRY_EVERY_MS = 2_000

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

type ServerState = 'checking' | 'up' | 'down'

/** Poll /api/health until the server answers, so a page opened before the API is ready recovers. */
function useHealth() {
  const [health, setHealth] = useState<Health | null>(null)
  const [state, setState] = useState<ServerState>('checking')
  useEffect(() => {
    let alive = true
    let timer: ReturnType<typeof setTimeout> | undefined
    const check = () => {
      api.health().then(
        (h) => {
          if (!alive) return
          setState('up')
          if (typeof h?.documents === 'number') setHealth(h)
        },
        () => {
          if (!alive) return
          setState('down')
          timer = setTimeout(check, RETRY_EVERY_MS)
        },
      )
    }
    check()
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [])
  return { health, state, markUp: () => setState('up') }
}

function EmptyState({ onPick, health }: { onPick: (q: string) => void; health: Health | null }) {
  return (
    <section aria-labelledby="empty-title" className="pt-4 sm:pt-12">
      <span
        aria-hidden
        className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-accent to-accent-strong text-white shadow-lift"
      >
        <DoorIcon className="h-6 w-6" />
      </span>
      <h2 id="empty-title" className="mt-6 text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
        Ask anything about life at Bennett.
      </h2>
      <p className="mt-3 max-w-xl text-[15px] leading-7 text-muted">
        Exams, hostel, placements, fees and rules. Answers come only from official university
        documents, and every answer links to the page it came from.
      </p>
      {health && (
        <p className="mt-4 inline-flex items-center gap-2 rounded-full border border-line bg-white/70 px-3 py-1 text-xs text-muted">
          <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
          {health.documents} official documents · {health.chunks.toLocaleString()} searchable passages
        </p>
      )}
      <h3 className="mt-10 text-[11px] font-semibold uppercase tracking-wider text-muted">
        Try asking
      </h3>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {EXAMPLES.map((ex) => {
          const s = DOMAIN_STYLE[ex.intent]
          return (
            <li key={ex.domain}>
              <button
                type="button"
                onClick={() => onPick(ex.question)}
                className={`group flex h-full w-full gap-3 rounded-2xl border border-line bg-white p-4 text-left shadow-card transition hover:-translate-y-0.5 hover:shadow-lift ${s.ring}`}
              >
                <span aria-hidden className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${s.tile}`}>
                  <s.Icon className="h-[18px] w-[18px]" />
                </span>
                <span className="min-w-0">
                  <span className={`text-xs font-semibold ${s.text}`}>{ex.domain}</span>
                  <span className="mt-1 block text-sm leading-6 text-ink">{ex.question}</span>
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export function Chat() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [pending, setPending] = useState(false)
  const nextId = useRef(0)
  const endRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const { health, state: server, markUp } = useHealth()
  const [waiting, setWaiting] = useState(false)

  useEffect(() => {
    if (messages.length === 0) return // keep the welcome screen at the top
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [messages, pending])

  // Grow the textarea with its content (up to its max height).
  useLayoutEffect(() => {
    const el = inputRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [input])

  async function send(question: string) {
    const q = question.trim()
    if (!q || pending) return
    setInput('')
    setMessages((m) => [...m, { id: nextId.current++, role: 'user', text: q }])
    setPending(true)
    try {
      // If the server is still starting, keep the question and retry for a while.
      const deadline = Date.now() + RETRY_MS
      let response: AskResponse
      for (;;) {
        try {
          response = await api.ask(q)
          break
        } catch (err) {
          if (!(err instanceof ServerUnreachableError) || Date.now() >= deadline) throw err
          setWaiting(true)
          await sleep(RETRY_EVERY_MS)
        }
      }
      markUp()
      setMessages((m) => [...m, { id: nextId.current++, role: 'assistant', response }])
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Something went wrong.'
      setMessages((m) => [...m, { id: nextId.current++, role: 'error', text }])
    } finally {
      setPending(false)
      setWaiting(false)
      inputRef.current?.focus()
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    void send(input)
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      void send(input)
    }
  }

  function newChat() {
    setMessages([])
    setInput('')
    inputRef.current?.focus()
  }

  const left = MAX - input.length

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto" aria-live="polite" aria-busy={pending}>
        <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6">
          {messages.length === 0 ? (
            <EmptyState onPick={(q) => void send(q)} health={health} />
          ) : (
            <>
              <div className="mb-4 flex justify-end">
                <button
                  type="button"
                  onClick={newChat}
                  disabled={pending}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-muted shadow-card transition hover:text-ink disabled:opacity-50"
                >
                  <PlusIcon className="h-3.5 w-3.5" />
                  New chat
                </button>
              </div>
              <ol className="space-y-6">
                {messages.map((m) => (
                  <li key={m.id} className={`rise ${m.role === 'user' ? 'flex justify-end' : 'flex gap-3'}`}>
                    {m.role === 'user' && (
                      <div className="max-w-[85%] rounded-2xl rounded-br-md bg-accent px-4 py-2.5 text-[15px] leading-6 text-white shadow-card">
                        <span className="sr-only">You asked: </span>
                        {m.text}
                      </div>
                    )}
                    {m.role === 'assistant' && (
                      <>
                        <Avatar />
                        <article
                          className={`min-w-0 flex-1 rounded-2xl rounded-tl-md border p-4 shadow-card sm:p-5 ${
                            m.response.status === 'not_found'
                              ? 'border-amber-200 bg-amber-50/60'
                              : 'border-line bg-white'
                          }`}
                        >
                          <span className="sr-only">Answer: </span>
                          <AssistantMessage response={m.response} />
                        </article>
                      </>
                    )}
                    {m.role === 'error' && (
                      <>
                        <Avatar />
                        <div
                          role="alert"
                          className="flex-1 rounded-2xl rounded-tl-md border border-red-200 bg-red-50 p-4 text-sm text-red-800"
                        >
                          {m.text}
                        </div>
                      </>
                    )}
                  </li>
                ))}
                {pending && (
                  <li className="rise flex gap-3" aria-label="Looking through the documents">
                    <Avatar />
                    <div className="flex items-center gap-1.5 rounded-2xl rounded-tl-md border border-line bg-white px-4 py-3 text-muted shadow-card">
                      <span className="dot h-1.5 w-1.5 rounded-full bg-accent" />
                      <span className="dot h-1.5 w-1.5 rounded-full bg-accent" />
                      <span className="dot h-1.5 w-1.5 rounded-full bg-accent" />
                      <span className="ml-2 text-sm">
                        {waiting ? 'Waiting for the server to start…' : 'Searching official documents…'}
                      </span>
                    </div>
                  </li>
                )}
              </ol>
            </>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <form onSubmit={onSubmit} className="bg-gradient-to-t from-paper via-paper to-paper/0 pt-2">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          {server === 'down' && !pending && (
            <p
              role="status"
              className="mb-2 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900"
            >
              <span aria-hidden className="dot h-1.5 w-1.5 rounded-full bg-amber-500" />
              Connecting to the server… it can take about 30 seconds after it starts. You can type
              your question now; it will be sent once the server is ready.
            </p>
          )}
          <div className="flex items-end gap-2 rounded-2xl border border-line bg-white p-1.5 pl-4 shadow-card transition focus-within:border-accent/60 focus-within:shadow-lift">
            <label htmlFor="question" className="sr-only">
              Your question
            </label>
            <textarea
              id="question"
              ref={inputRef}
              rows={1}
              maxLength={MAX}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Ask about exams, hostel, fees…"
              className="max-h-40 min-h-10 flex-1 resize-none bg-transparent py-2 text-[15px] leading-6 placeholder:text-muted/70 focus:outline-none focus-visible:outline-none"
            />
            {left <= 80 && (
              <span className={`self-center text-xs tabular-nums ${left <= 20 ? 'text-red-700' : 'text-muted'}`}>
                {left}
              </span>
            )}
            <button
              type="submit"
              aria-label="Ask"
              disabled={pending || !input.trim()}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent text-white transition hover:bg-accent-strong disabled:cursor-not-allowed disabled:bg-stone-300"
            >
              <SendIcon className="h-[18px] w-[18px]" />
            </button>
          </div>
        </div>
        <p className="mx-auto max-w-3xl px-4 pb-3 pt-2 text-center text-xs text-muted sm:px-6">
          Unofficial student project. Answers can be out of date: confirm important details with
          the university.
        </p>
      </form>
    </div>
  )
}
