import { useEffect, useState } from 'react'
import { Chat } from './components/Chat'
import { DoorIcon, MoonIcon, SunIcon } from './components/Icons'
import { Sources } from './components/Sources'
import { ViewerProvider } from './components/ViewerProvider'
import { useThemeMode } from './theme-mode'

type Page = 'chat' | 'sources'

function pageFromHash(): Page {
  return window.location.hash === '#/sources' ? 'sources' : 'chat'
}

export default function App() {
  const [page, setPage] = useState<Page>(pageFromHash)
  const { mode, toggle } = useThemeMode()
  const dark = mode === 'dark'

  useEffect(() => {
    const onHash = () => setPage(pageFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const link = (target: Page, label: string) => (
    <a
      href={target === 'chat' ? '#/' : '#/sources'}
      aria-current={page === target ? 'page' : undefined}
      className={`rounded-[5px] px-3 py-1 text-[13px] font-medium transition ${
        page === target ? 'bg-card text-ink-strong ring-1 ring-line' : 'text-muted hover:text-ink-strong'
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
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-20 focus:rounded focus:bg-card focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <header className="sticky top-0 z-10 border-b border-line bg-paper/80 backdrop-blur-md">
          <div className="mx-auto flex max-w-4xl items-center justify-between px-4 py-3 sm:px-6">
            <a href="#/" className="flex items-center gap-2.5 rounded-lg" aria-label="One Door, home">
              <span
                aria-hidden
                className="flex h-7 w-7 items-center justify-center rounded-md bg-ink-strong text-on-ink"
              >
                <DoorIcon className="h-4 w-4" />
              </span>
              <span className="leading-tight">
                <span className="block font-serif text-[19px] font-medium tracking-[-0.02em] text-ink-strong">
                  One Door
                </span>
                <span className="hidden font-mono text-[10px] uppercase tracking-[0.08em] text-muted sm:block">
                  Bennett University, answered
                </span>
              </span>
            </a>
            <div className="flex items-center gap-2">
              <nav aria-label="Main" className="flex gap-0.5 rounded-md border border-line bg-accent-soft p-0.5">
                {link('chat', 'Chat')}
                {link('sources', 'Sources')}
              </nav>
              <button
                type="button"
                onClick={toggle}
                aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}
                aria-pressed={dark}
                title={dark ? 'Light mode' : 'Dark mode'}
                className="flex h-8 w-8 items-center justify-center rounded-md border border-line bg-card text-muted transition hover:text-ink-strong active:scale-[0.96]"
              >
                {dark ? <SunIcon className="h-4 w-4" /> : <MoonIcon className="h-4 w-4" />}
              </button>
            </div>
          </div>
        </header>
        <main id="main" className="min-h-0 flex-1">
          {page === 'chat' ? <Chat /> : <Sources />}
        </main>
      </div>
    </ViewerProvider>
  )
}
