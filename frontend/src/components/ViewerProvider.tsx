import { type ReactNode, Suspense, lazy, useCallback, useRef, useState } from 'react'
import { ViewerContext, type ViewerDoc } from '../viewer-context'
import { ThinkingOrb } from 'thinking-orbs'

// pdf.js is large: load the viewer only when a document is first opened.
const PdfViewer = lazy(() => import('./PdfViewer'))

export function ViewerProvider({ children }: { children: ReactNode }) {
  const [doc, setDoc] = useState<ViewerDoc | null>(null)
  const returnFocus = useRef<HTMLElement | null>(null)

  const open = useCallback((d: ViewerDoc) => {
    returnFocus.current = document.activeElement as HTMLElement | null
    setDoc(d)
  }, [])

  const close = useCallback(() => {
    setDoc(null)
    returnFocus.current?.focus?.()
  }, [])

  return (
    <ViewerContext.Provider value={open}>
      {children}
      {doc && (
        <Suspense
          fallback={
            <div className="fixed inset-0 z-50 flex items-center justify-center gap-3 bg-black/40 text-sm text-white">
              <ThinkingOrb state="working" size={32} theme="dark" aria-hidden />
              Opening document…
            </div>
          }
        >
          <PdfViewer key={`${doc.sourceId}:${doc.page ?? 0}:${doc.snippet ?? ''}`} doc={doc} onClose={close} />
        </Suspense>
      )}
    </ViewerContext.Provider>
  )
}
