import { useEffect, useState } from 'react'
import { Chat } from './components/Chat'
import { DoorIcon } from './components/Icons'
import { Sources } from './components/Sources'
import { ViewerProvider } from './components/ViewerProvider'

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
      className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
        page === target ? 'bg-white text-ink shadow-card' : 'text-muted hover:text-ink'
      }`}
    >
      {label}
    </a>
  )

  return (
    <ViewerProvider>
      <div className="flex h-full flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-20 focus:rounded focus:bg-white focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <header className="sticky top-0 z-10 border-b border-line/80 bg-paper/80 backdrop-blur-md">
          <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-2.5 sm:px-6">
            <a href="#/" className="flex items-center gap-2.5 rounded-lg" aria-label="One Door, home">
              <span
                aria-hidden
                className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-accent to-accent-strong text-white shadow-sm"
              >
                <DoorIcon className="h-[18px] w-[18px]" />
              </span>
              <span className="leading-tight">
                <span className="block text-[15px] font-semibold tracking-tight">One Door</span>
                <span className="hidden text-xs text-muted sm:block">Bennett University, answered</span>
              </span>
            </a>
            <nav aria-label="Main" className="flex gap-0.5 rounded-lg bg-stone-200/60 p-0.5">
              {link('chat', 'Chat')}
              {link('sources', 'Sources')}
            </nav>
          </div>
        </header>
        <main id="main" className="min-h-0 flex-1">
          {page === 'chat' ? <Chat /> : <Sources />}
        </main>
      </div>
    </ViewerProvider>
  )
}
