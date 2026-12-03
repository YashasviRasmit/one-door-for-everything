import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { type AskResponse, api } from '../api'
import { AssistantMessage } from './Answer'

type Message =
  | { id: number; role: 'user'; text: string }
  | { id: number; role: 'assistant'; response: AskResponse }
  | { id: number; role: 'error'; text: string }

export const EXAMPLES: Array<{ domain: string; question: string }> = [
  { domain: 'Academics', question: 'What is the minimum attendance needed to sit the end-term exam?' },
  { domain: 'Hostel', question: 'Are hostel rooms air-conditioned, and how many students share a room?' },
  { domain: 'Placements', question: 'Can I apply to another company after I accept a placement offer?' },
  { domain: 'Policies', question: 'How much of my fee is refunded if I withdraw before classes start?' },
]

const MAX = 500

export function Chat() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [pending, setPending] = useState(false)
  const nextId = useRef(0)
  const endRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [messages, pending])

  async function send(question: string) {
    const q = question.trim()
    if (!q || pending) return
    setInput('')
    setMessages((m) => [...m, { id: nextId.current++, role: 'user', text: q }])
    setPending(true)
    try {
      const response = await api.ask(q)
      setMessages((m) => [...m, { id: nextId.current++, role: 'assistant', response }])
    } catch (err) {
      const text = err instanceof Error ? err.message : 'Something went wrong.'
      setMessages((m) => [...m, { id: nextId.current++, role: 'error', text }])
    } finally {
      setPending(false)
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

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto" aria-live="polite" aria-busy={pending}>
        <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6">
          {messages.length === 0 ? (
            <section aria-labelledby="empty-title" className="pt-6 sm:pt-12">
              <h2 id="empty-title" className="text-2xl font-semibold tracking-tight sm:text-3xl">
                Ask anything about life at Bennett.
              </h2>
              <p className="mt-2 max-w-xl text-muted">
                Answers come only from official university documents, and every answer links to the
                page it came from.
              </p>
              <ul className="mt-8 grid gap-3 sm:grid-cols-2">
                {EXAMPLES.map((ex) => (
                  <li key={ex.domain}>
                    <button
                      type="button"
                      onClick={() => void send(ex.question)}
                      className="h-full w-full rounded-xl border border-line bg-white p-4 text-left transition hover:border-accent hover:shadow-sm"
                    >
                      <span className="text-xs font-semibold uppercase tracking-wide text-accent">
                        {ex.domain}
                      </span>
                      <span className="mt-1 block text-sm">{ex.question}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : (
            <ol className="space-y-6">
              {messages.map((m) => (
                <li key={m.id} className={m.role === 'user' ? 'flex justify-end' : ''}>
                  {m.role === 'user' && (
                    <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-accent px-4 py-2.5 text-white">
                      <span className="sr-only">You asked: </span>
                      {m.text}
                    </div>
                  )}
                  {m.role === 'assistant' && (
                    <article className="rounded-2xl border border-line bg-white p-4 sm:p-5">
                      <span className="sr-only">Answer: </span>
                      <AssistantMessage response={m.response} />
                    </article>
                  )}
                  {m.role === 'error' && (
                    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
                      {m.text}
                    </div>
                  )}
                </li>
              ))}
              {pending && (
                <li aria-label="Looking through the documents" className="flex items-center gap-1 px-1 text-muted">
                  <span className="dot h-2 w-2 rounded-full bg-current" />
                  <span className="dot h-2 w-2 rounded-full bg-current" />
                  <span className="dot h-2 w-2 rounded-full bg-current" />
                  <span className="ml-2 text-sm">Searching official documents…</span>
                </li>
              )}
            </ol>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <form onSubmit={onSubmit} className="border-t border-line bg-paper/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-end gap-2 px-4 py-3 sm:px-6">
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
            placeholder="Ask about exams, hostel, placements, fees…"
            className="max-h-40 min-h-11 flex-1 resize-none rounded-xl border border-line bg-white px-3.5 py-2.5 text-[15px] placeholder:text-muted/70 focus:border-accent focus:outline-none"
          />
          <button
            type="submit"
            disabled={pending || !input.trim()}
            className="h-11 rounded-xl bg-accent px-4 font-medium text-white transition hover:bg-accent/90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Ask
          </button>
        </div>
        <p className="mx-auto max-w-3xl px-4 pb-3 text-xs text-muted sm:px-6">
          Unofficial student project. Answers can be out of date — confirm important details with the university.
        </p>
      </form>
    </div>
  )
}
