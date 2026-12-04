import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { type AskResponse, splitCitations } from './api'
import App from './App'
import type { ViewerDoc } from './viewer-context'

// pdf.js needs a real browser (canvas, workers); stand in for the viewer in jsdom.
vi.mock('./components/PdfViewer', () => ({
  default: ({ doc, onClose }: { doc: ViewerDoc; onClose: () => void }) => (
    <div role="dialog" aria-label="PDF viewer">
      <p>
        {doc.sourceId} page {String(doc.page ?? 'none')}
      </p>
      <p>{doc.snippet ?? 'no snippet'}</p>
      <button type="button" onClick={onClose}>
        Close viewer
      </button>
    </div>
  ),
}))

const answer: AskResponse = {
  answer: 'Students need 75% attendance [1]. Make-up exams need approval [2].',
  citations: [
    { id: 1, title: 'Examination Manual 2024-25', url: 'https://example.edu/manual.pdf', page: 12, snippet: 'attendance 75%', source_id: 'exam' },
    { id: 2, title: 'First Ordinance', url: 'https://example.edu/ord.pdf', page: null, snippet: 'make-up', source_id: 'ord' },
  ],
  intent: 'academics',
  latency_ms: 840,
  status: 'answered',
}

function mockFetch(body: unknown, ok = true, status = 200) {
  const fn = vi.fn().mockResolvedValue({ ok, status, json: () => Promise.resolve(body) })
  vi.stubGlobal('fetch', fn)
  return fn
}

afterEach(() => {
  vi.unstubAllGlobals()
  window.location.hash = ''
})

describe('splitCitations', () => {
  it('separates text and citation markers', () => {
    expect(splitCitations('A [1] and B [12].')).toEqual(['A ', 1, ' and B ', 12, '.'])
  })
  it('returns plain text unchanged', () => {
    expect(splitCitations('no citations')).toEqual(['no citations'])
  })
})

describe('Chat', () => {
  it('shows one example question per domain in the empty state', () => {
    render(<App />)
    for (const d of ['Academics', 'Hostel', 'Placements', 'Policies']) {
      expect(screen.getByText(d)).toBeInTheDocument()
    }
  })

  it('sends a question and renders the answer, intent tag and citation chips', async () => {
    const fetchMock = mockFetch(answer)
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'What is the attendance rule?{Enter}')

    const article = await screen.findByRole('article')
    expect(article).toHaveTextContent('Detected topic: Academics')
    expect(fetchMock).toHaveBeenCalledWith('/api/ask', expect.objectContaining({ method: 'POST' }))
    const chip = screen.getByText('Examination Manual 2024-25').closest('a')!
    expect(chip).toHaveAttribute('href', 'https://example.edu/manual.pdf#page=12')
    expect(chip).toHaveAttribute('target', '_blank')
    expect(screen.getByRole('link', { name: 'p. 12' })).toHaveAttribute('href', 'https://example.edu/manual.pdf#page=12')
    expect(screen.getByRole('link', { name: 'Source 2: First Ordinance' })).toBeInTheDocument()
  })

  it('merges citations of the same page into one source card', async () => {
    const page = { title: 'Residential Facilities', url: 'https://example.edu/hostel/', page: null, snippet: 's', source_id: 'h' }
    mockFetch({
      ...answer,
      answer: 'Rooms are air conditioned [1][2].',
      citations: [{ id: 1, ...page }, { id: 2, ...page }],
    })
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'AC rooms?{Enter}')
    await screen.findByRole('article')
    expect(screen.getAllByText('Residential Facilities')).toHaveLength(1)
    expect(screen.getByLabelText('Source 1, 2')).toBeInTheDocument()
  })

  it('shows one card per document, with a link for each cited page', async () => {
    const at = (id: number, page: number) => ({
      id, title: 'Internship Policy', url: 'https://example.edu/intern.pdf', page, snippet: `s${page}`, source_id: 'intern',
    })
    mockFetch({ ...answer, answer: 'Get written consent [1][2]. Self-arranged ones need approval [3].', citations: [at(1, 6), at(2, 4), at(3, 6)] })
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'NOC?{Enter}')
    await screen.findByRole('article')
    expect(screen.getAllByText('Internship Policy')).toHaveLength(1)
    expect(screen.getByLabelText('Source 1, 2, 3')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'p. 4' })).toHaveAttribute('href', 'https://example.edu/intern.pdf#page=4')
    expect(screen.getByRole('link', { name: 'p. 6' })).toHaveAttribute('href', 'https://example.edu/intern.pdf#page=6')
    await userEvent.click(screen.getByRole('link', { name: 'p. 6' }))
    expect(await screen.findByRole('dialog', { name: 'PDF viewer' })).toHaveTextContent('intern page 6')
  })

  it('renders bullet lists and bold text in answers', async () => {
    mockFetch({ ...answer, answer: 'Outlets:\n- **Cafeteria** [1]\n- Juice bar [2]' })
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'food?{Enter}')
    const article = await screen.findByRole('article')
    const items = article.querySelectorAll('ul.list-disc > li')
    expect(items).toHaveLength(2)
    expect(screen.getByText('Cafeteria').tagName).toBe('STRONG')
    expect(article).not.toHaveTextContent('**')
  })

  it('shows a connecting notice while the server is not up yet', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    render(<App />)
    expect(await screen.findByRole('status')).toHaveTextContent('Connecting to the server')
  })

  it('explains when the server cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'hi there{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent("Can't reach the One Door server")
  })

  it('shows API errors in an alert', async () => {
    mockFetch({ detail: 'Too many requests' }, false, 429)
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'hi there{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent('Too many requests')
  })
})

describe('PDF viewer', () => {
  it('opens a PDF citation in the built-in viewer at the cited page', async () => {
    mockFetch(answer)
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'attendance?{Enter}')
    await screen.findByRole('article')
    await userEvent.click(screen.getByText('Examination Manual 2024-25'))
    const viewer = await screen.findByRole('dialog', { name: 'PDF viewer' })
    expect(viewer).toHaveTextContent('exam page 12')
    expect(viewer).toHaveTextContent('attendance 75%')
    await userEvent.click(screen.getByRole('button', { name: 'Close viewer' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('offers the official PDFs a cited web page links to, and opens them in the viewer', async () => {
    const form = { source_id: 're-eval', title: 'Re-evaluation Form', url: 'https://example.edu/re-eval.pdf' }
    mockFetch({
      ...answer,
      answer: 'Apply to the COE within 15 days [1]. The manual has the rules [2].',
      citations: [
        { id: 1, title: 'Examination Department', url: 'https://example.edu/exams/', page: null, snippet: 's', source_id: 'exam-page',
          official_pdfs: [form, { source_id: 'exam', title: 'Examination Manual 2024-25', url: 'https://example.edu/manual.pdf' }] },
        answer.citations[0],
      ],
    })
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 're-evaluation?{Enter}')
    await screen.findByRole('article')
    // The manual is already cited, so only the form is offered.
    expect(screen.getByText('Official PDFs')).toBeInTheDocument()
    expect(screen.getAllByText('Examination Manual 2024-25')).toHaveLength(1)
    const link = screen.getByText('Re-evaluation Form').closest('a')!
    expect(link).toHaveAttribute('href', 'https://example.edu/re-eval.pdf')
    await userEvent.click(link)
    expect(await screen.findByRole('dialog', { name: 'PDF viewer' })).toHaveTextContent('re-eval page none')
  })

  it('offers the closest official documents when nothing answers the question', async () => {
    mockFetch({
      answer: 'None of the official documents answers this directly.',
      citations: [],
      intent: 'placements',
      latency_ms: 90,
      status: 'not_found',
      suggestions: [
        { source_id: 'internship', title: 'BU Internship Policy AY 2024-25', url: 'https://example.edu/intern.pdf', page: 4 },
        { source_id: 'contact', title: 'Contact the Placement Cell', url: 'https://example.edu/contact/', page: null },
      ],
    })
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'NOC for internship?{Enter}')
    expect(await screen.findByText('No direct answer in the official documents')).toBeInTheDocument()
    expect(screen.getByText('Closest official documents')).toBeInTheDocument()
    expect(screen.getByText('Contact the Placement Cell').closest('a')).toHaveAttribute('href', 'https://example.edu/contact/')
    await userEvent.click(screen.getByText('BU Internship Policy AY 2024-25'))
    expect(await screen.findByRole('dialog', { name: 'PDF viewer' })).toHaveTextContent('internship page 4')
  })

  it('shows no official PDFs row when cited pages link to none', async () => {
    mockFetch(answer)
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'attendance?{Enter}')
    await screen.findByRole('article')
    expect(screen.queryByText('Official PDFs')).not.toBeInTheDocument()
  })

  it('opens a PDF from the Sources page; web pages stay external links', async () => {
    mockFetch([
      { id: 'pp', title: 'Placement Policy', domain: 'placements', url: 'https://x/p.pdf', fetched_at: '2026-12-04', pdf: true },
      { id: 'l', title: 'Laundry', domain: 'hostel', url: 'https://x/l/', fetched_at: '2026-12-04', pdf: false },
    ])
    window.location.hash = '#/sources'
    render(<App />)
    await userEvent.click(await screen.findByText('Placement Policy'))
    expect(await screen.findByRole('dialog', { name: 'PDF viewer' })).toHaveTextContent('pp page none')
    expect(screen.getByText('Laundry').closest('a')).toHaveAttribute('target', '_blank')
  })
})

describe('Sources page', () => {
  it('lists sources grouped by domain', async () => {
    mockFetch([
      { id: 'a', title: 'Placement Policy', domain: 'placements', url: 'https://x/p.pdf', fetched_at: '2026-12-04T00:00:00Z' },
      { id: 'b', title: 'Laundry', domain: 'hostel', url: 'https://x/l/', fetched_at: '2026-12-04T00:00:00Z' },
    ])
    window.location.hash = '#/sources'
    render(<App />)
    await waitFor(() => expect(screen.getByText('Placement Policy')).toBeInTheDocument())
    expect(screen.getByRole('heading', { name: /Placements/ })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: /Hostel & campus/ })).toBeInTheDocument()
  })
})

describe('Theme', () => {
  afterEach(() => {
    localStorage.clear()
    delete document.documentElement.dataset.theme
  })

  it('toggles dark mode on <html> and remembers the choice', async () => {
    mockFetch({ status: 'ok', documents: 86, chunks: 2235, embedding_model: 'm' })
    render(<App />)
    const toggle = screen.getByRole('button', { name: 'Switch to dark mode' })
    expect(document.documentElement.dataset.theme).toBe('light')
    await userEvent.click(toggle)
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.getItem('one-door-theme')).toBe('dark')
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('starts from a saved choice', () => {
    localStorage.setItem('one-door-theme', 'dark')
    mockFetch({ status: 'ok', documents: 86, chunks: 2235, embedding_model: 'm' })
    render(<App />)
    expect(document.documentElement.dataset.theme).toBe('dark')
  })
})

describe('Thinking orb', () => {
  it('shows a searching orb while a question is in flight', async () => {
    let resolve: (v: unknown) => void = () => {}
    const pendingAnswer = new Promise((r) => (resolve = r))
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) =>
        url === '/api/ask'
          ? pendingAnswer
          : Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ documents: 1, chunks: 1 }) }),
      ),
    )
    render(<App />)
    await userEvent.type(screen.getByLabelText('Your question'), 'attendance?{Enter}')
    expect(await screen.findByRole('img', { name: 'Searching the documents' })).toHaveAttribute('data-orb', 'searching')
    resolve({ ok: true, status: 200, json: () => Promise.resolve(answer) })
    await screen.findByRole('article')
    expect(screen.queryByRole('img', { name: 'Searching the documents' })).not.toBeInTheDocument()
  })
})
