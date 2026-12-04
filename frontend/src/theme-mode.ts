import { useCallback, useEffect, useState } from 'react'

export type ThemeMode = 'light' | 'dark'

const KEY = 'one-door-theme'

function systemMode(): ThemeMode {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function savedMode(): ThemeMode | null {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'dark' || v === 'light' ? v : null
  } catch {
    return null
  }
}

/** The theme on <html data-theme>, which index.html sets before the first paint. */
export function currentMode(): ThemeMode {
  const attr = document.documentElement.dataset.theme
  return attr === 'dark' || attr === 'light' ? attr : (savedMode() ?? systemMode())
}

function apply(mode: ThemeMode, animate: boolean) {
  const root = document.documentElement
  if (animate) {
    root.classList.add('theme-fade')
    window.setTimeout(() => root.classList.remove('theme-fade'), 300)
  }
  root.dataset.theme = mode
}

/**
 * Light/dark mode: follows the OS until the user picks one, then remembers the choice.
 * The thinking orbs read the same `data-theme` attribute, so they switch with the page.
 */
export function useThemeMode() {
  const [mode, setMode] = useState<ThemeMode>(currentMode)

  useEffect(() => {
    apply(mode, false)
  }, [mode])

  // Follow OS changes while the user hasn't chosen.
  useEffect(() => {
    const mq = window.matchMedia?.('(prefers-color-scheme: dark)')
    if (!mq) return
    const onChange = () => {
      if (!savedMode()) setMode(systemMode())
    }
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  const toggle = useCallback(() => {
    setMode((m) => {
      const next: ThemeMode = m === 'dark' ? 'light' : 'dark'
      try {
        localStorage.setItem(KEY, next)
      } catch {
        // private mode: the choice lasts for this page only
      }
      apply(next, true)
      return next
    })
  }, [])

  return { mode, toggle }
}
