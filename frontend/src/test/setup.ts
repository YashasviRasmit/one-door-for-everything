import '@testing-library/jest-dom/vitest'

import { createElement } from 'react'
import { vi } from 'vitest'

// thinking-orbs paints on a <canvas>, which jsdom does not implement: stand in with its accessible shell.
vi.mock('thinking-orbs', () => ({
  ThinkingOrb: ({ state = 'working', 'aria-label': label, 'aria-hidden': hidden }: Record<string, unknown>) =>
    createElement('span', { role: hidden ? undefined : 'img', 'aria-label': hidden ? undefined : (label ?? state), 'aria-hidden': hidden, 'data-orb': state }),
}))

// matchMedia is missing in jsdom; the theme hook asks it for the OS colour scheme.
if (!window.matchMedia) {
  window.matchMedia = ((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
  })) as typeof window.matchMedia
}
