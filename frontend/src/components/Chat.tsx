import { type CSSProperties, type FormEvent, type KeyboardEvent, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { type AskResponse, type Health, type Intent, ServerUnreachableError, api } from '../api'
import { ThinkingOrb } from 'thinking-orbs'
import { DOMAIN_STYLE } from '../theme'
import { AssistantMessage } from './Answer'
import { DoorIcon, PlusIcon, SendIcon } from './Icons'

type Message =
  | { id: number; role: 'user'; text: string }
  | { id: number; role: 'assistant'; response: AskResponse }
  | { id: number; role: 'error'; text: string }

const EXAMPLES: Array<{ intent: Intent; domain: string; question: string; wide?: boolean }> = [
  { intent: 'academics', domain: 'Academics', question: 'What is the minimum attendance needed to sit the end-term exam?', wide: true },
  { intent: 'hostel', domain: 'Hostel', question: 'Are hostel rooms air-conditioned, and how many students share a room?' },
  { intent: 'placements', domain: 'Placements', question: 'What is the dress code for placement days?' },
  { intent: 'policy', domain: 'Policies', question: 'How much of my fee is refunded if I withdraw before classes start?', wide: true },
]

const MAX = 500

function Avatar() {
  return (
    <span
      aria-hidden
      className="mt-1 hidden h-7 w-7 shrink-0 items-center justify-center rounded-md bg-ink-strong text-on-ink sm:flex"
    >
      <DoorIcon className="h-3.5 w-3.5" />
    </span>
  )
}

/** Stagger index for the entry animation. */
const stagger = (i: number) => ({ '--index': i }) as CSSProperties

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
    <section aria-labelledby="empty-title" className="pt-6 pb-10 sm:pt-16">
      <ThinkingOrb state="breathing" size={64} aria-hidden className="rise -ml-2 mb-6" />
      {health && (
        <p className="rise inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.08em] text-muted">
          <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-pale-green-ink" />
          {health.documents} official documents · {health.chunks.toLocaleString()} passages
        </p>
      )}
      <h2
        id="empty-title"
        className="rise mt-5 max-w-2xl font-serif text-[2.6rem] leading-[1.08] font-normal tracking-[-0.03em] text-balance text-ink-strong sm:text-6xl"
        style={stagger(1)}
      >
        Ask anything about life at Bennett.
      </h2>
      <p className="rise mt-5 max-w-xl text-[15px] leading-7 text-muted" style={stagger(2)}>
        Exams, hostel, placements, fees and rules. Answers come only from official university
        documents, and every answer links to the page it came from.
      </p>
      <h3 className="mt-14 font-mono text-[11px] uppercase tracking-[0.08em] text-muted">Try asking</h3>
      <ul className="mt-4 grid gap-3 sm:grid-cols-5">
        {EXAMPLES.map((ex, i) => {
          const s = DOMAIN_STYLE[ex.intent]
          return (
            <li key={ex.domain} className={`rise ${ex.wide ? 'sm:col-span-3' : 'sm:col-span-2'}`} style={stagger(i + 3)}>
              <button
                type="button"
                onClick={() => onPick(ex.question)}
                className={`group flex h-full w-full flex-col justify-between gap-8 rounded-xl border border-line bg-card p-6 text-left transition duration-200 hover:shadow-lift active:scale-[0.99] ${s.ring}`}
              >
                <span
                  className={`inline-flex w-fit items-center gap-1.5 rounded-full px-2.5 py-1 text-[10.5px] font-semibold uppercase tracking-[0.06em] ${s.tile}`}
                >
                  <s.Icon aria-hidden className="h-3.5 w-3.5" />
                  {ex.domain}
                </span>
                <span className="flex items-end justify-between gap-4">
                  <span className="text-[15px] leading-6 text-ink-strong">{ex.question}</span>
                  <span
                    aria-hidden
                    className="shrink-0 text-muted transition duration-200 group-hover:translate-x-0.5 group-hover:text-ink-strong"
                  >
                    →
                  </span>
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
        <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
          {messages.length === 0 ? (
            <EmptyState onPick={(q) => void send(q)} health={health} />
          ) : (
            <>
              <div className="mb-4 flex justify-end">
                <button
                  type="button"
                  onClick={newChat}
                  disabled={pending}
                  className="inline-flex items-center gap-1.5 rounded-md border border-line bg-card px-2.5 py-1.5 text-xs font-medium text-muted transition hover:text-ink-strong active:scale-[0.98] disabled:opacity-50"
                >
                  <PlusIcon className="h-3.5 w-3.5" />
                  New chat
                </button>
              </div>
              <ol className="space-y-8">
                {messages.map((m) => (
                  <li key={m.id} className={`rise ${m.role === 'user' ? 'flex justify-end' : 'flex gap-3'}`}>
                    {m.role === 'user' && (
                      <div className="max-w-[85%] rounded-xl rounded-br-[4px] border border-line bg-accent-soft px-4 py-2.5 text-[15px] leading-6 text-ink-strong">
                        <span className="sr-only">You asked: </span>
                        {m.text}
                      </div>
                    )}
                    {m.role === 'assistant' && (
                      <>
                        <Avatar />
                        <article
                          className={`min-w-0 flex-1 rounded-xl rounded-tl-[4px] border p-5 sm:p-6 ${
                            m.response.status === 'not_found'
                              ? 'border-pale-yellow-ink/15 bg-pale-yellow/45'
                              : 'border-line bg-card'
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
                          className="flex-1 rounded-xl rounded-tl-[4px] border border-pale-red-ink/15 bg-pale-red p-4 text-sm text-pale-red-ink"
                        >
                          {m.text}
                        </div>
                      </>
                    )}
                  </li>
                ))}
                {pending && (
                  <li className="rise flex items-center gap-3" aria-label="Looking through the documents">
                    {/* The orb sits where the answer's avatar will appear. */}
                    <ThinkingOrb
                      state={waiting ? 'connecting' : 'searching'}
                      size={32}
                      aria-label={waiting ? 'Waiting for the server' : 'Searching the documents'}
                      className="-ml-0.5 shrink-0"
                    />
                    <span className="text-sm text-muted">
                      {waiting ? 'Waiting for the server to start…' : 'Searching official documents…'}
                    </span>
                  </li>
                )}
              </ol>
            </>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <form onSubmit={onSubmit} className="border-t border-line bg-paper/90 pt-3 backdrop-blur-md">
        <div className="mx-auto max-w-4xl px-4 sm:px-6">
          {server === 'down' && !pending && (
            <p
              role="status"
              className="mb-2 flex items-center gap-2 rounded-lg border border-pale-yellow-ink/15 bg-pale-yellow px-3 py-2 text-xs text-pale-yellow-ink"
            >
              <ThinkingOrb state="connecting" size={20} aria-hidden className="shrink-0" />
              Connecting to the server… it can take about 30 seconds after it starts. You can type
              your question now; it will be sent once the server is ready.
            </p>
          )}
          <div className="flex items-end gap-2 rounded-xl border border-line bg-card p-1.5 pl-4 transition duration-200 focus-within:border-ink/30 focus-within:shadow-lift">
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
              <span className={`self-center font-mono text-[11px] tabular-nums ${left <= 20 ? 'text-pale-red-ink' : 'text-muted'}`}>
                {left}
              </span>
            )}
            <button
              type="submit"
              aria-label="Ask"
              disabled={pending || !input.trim()}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-ink-strong text-on-ink transition hover:bg-accent-strong active:scale-[0.98] disabled:cursor-not-allowed disabled:bg-line disabled:text-muted"
            >
              <SendIcon className="h-[18px] w-[18px]" />
            </button>
          </div>
        </div>
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-4 px-4 pb-3 pt-2 text-[11px] text-muted sm:px-6">
          <p>
            Unofficial student project. Answers can be out of date: confirm important details with
            the university.
          </p>
          <p className="hidden shrink-0 sm:block" aria-hidden>
            <kbd>Enter</kbd> to ask · <kbd>Shift</kbd> + <kbd>Enter</kbd> new line
          </p>
        </div>
      </form>
    </div>
  )
}
