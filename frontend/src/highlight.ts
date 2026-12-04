/** Find the lines of a PDF page (pdf.js text-layer spans) that belong to a cited passage. */

export const norm = (s: string) =>
  s
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()

/** Mark the text-layer spans that are part of the cited passage. Returns the marked spans. */
export function highlight(divs: HTMLElement[], snippet: string): HTMLElement[] {
  const target = norm(snippet.replace(/…$/, ''))
  if (target.length < 20) return []
  const hits: HTMLElement[] = []
  for (const div of divs) {
    const t = norm(div.textContent ?? '')
    if (t.length < 8) continue
    // A PDF line can start or end mid-sentence outside the passage, so accept a line when most
    // of it is a run of words that appears in the passage, not only an exact substring.
    if (target.includes(t) || longestRun(t.split(' '), target) >= 0.5) {
      div.classList.add('od-hit')
      hits.push(div)
    }
  }
  return hits
}

/** Share of a line's words covered by its longest run (>= 4 words) found in `target`. */
export function longestRun(words: string[], target: string): number {
  let best = 0
  for (let i = 0; i < words.length && words.length - i > best; i++) {
    for (let j = words.length; j - i > best; j--) {
      if (target.includes(words.slice(i, j).join(' '))) {
        best = j - i
        break
      }
    }
  }
  return best >= 4 ? best / words.length : 0
}
