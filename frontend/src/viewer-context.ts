import { createContext, useContext } from 'react'

/** A document to show in the built-in PDF viewer. */
export interface ViewerDoc {
  sourceId: string
  title: string
  /** Original public URL (for "open original"). */
  url: string
  /** 1-based page to open at; null/undefined for the first page. */
  page?: number | null
  /** Text of the cited passage, highlighted on the page when the PDF has a text layer. */
  snippet?: string
}

export const ViewerContext = createContext<(doc: ViewerDoc) => void>(() => undefined)

/** Returns a function that opens a document in the built-in viewer. */
export function useOpenViewer() {
  return useContext(ViewerContext)
}

export const isPdfUrl = (url: string) => /\.pdf($|[?#])/i.test(url)
