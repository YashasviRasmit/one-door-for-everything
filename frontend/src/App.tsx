import { useEffect, useState } from 'react'
import { Chat } from './components/Chat'
import { Sources } from './components/Sources'

type Page = 'chat' | 'sources'

function pageFromHash(): Page {
  return window.location.hash === '#/sources' ? 'sources' : 'chat'
}

export default function App() {
  const [page, setPage] = useState<Page>(pageFromHash)

  useEffect(() => {
    const onHash = () => setPage(pageFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const link = (target: Page, label: string) => (
    <a
      href={target === 'chat' ? '#/' : '#/sources'}
      aria-current={page === target ? 'page' : undefined}
      className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
        page === target ? 'bg-accent-soft text-accent' : 'text-muted hover:text-ink'
      }`}
    >
      {label}
    </a>
  )

  return (
    <div className="flex h-full flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:rounded focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      <header className="border-b border-line bg-paper">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-3 sm:px-6">
          <h1 className="flex items-center gap-2 font-semibold">
            <span aria-hidden className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent text-sm text-white">
              1
            </span>
            One Door
            <span className="hidden text-sm font-normal text-muted sm:inline">· Bennett University</span>
          </h1>
          <nav aria-label="Main" className="flex gap-1">
            {link('chat', 'Chat')}
            {link('sources', 'Sources')}
          </nav>
        </div>
      </header>
      <main id="main" className="min-h-0 flex-1">
        {page === 'chat' ? <Chat /> : <Sources />}
      </main>
    </div>
  )
}
