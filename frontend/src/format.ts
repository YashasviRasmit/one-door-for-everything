/** Light formatting for LLM answers: paragraphs, bullet and numbered lists, **bold**. No HTML. */

export type Block =
  | { kind: 'p'; text: string }
  | { kind: 'ul' | 'ol'; items: string[] }

const LIST_ITEM = /^(?:[-*•]|(\d{1,2})[.)])\s+(.+)$/

export function parseBlocks(answer: string): Block[] {
  const out: Block[] = []
  let para: string[] = []
  const flush = () => {
    if (para.length) out.push({ kind: 'p', text: para.join(' ') })
    para = []
  }
  for (const raw of answer.split('\n')) {
    const line = raw.trim()
    if (!line) {
      flush()
      continue
    }
    const m = LIST_ITEM.exec(line)
    if (!m) {
      para.push(line) // after a list item this starts a new paragraph
      continue
    }
    flush()
    const kind = m[1] ? 'ol' : 'ul'
    const last = out.at(-1)
    if (last && last.kind === kind) last.items.push(m[2])
    else out.push({ kind, items: [m[2]] })
  }
  flush()
  return out
}

/** Text split into plain and **bold** runs. */
export function splitBold(text: string): Array<{ text: string; bold: boolean }> {
  return text
    .split(/(\*\*[^*\n]+\*\*)/)
    .filter(Boolean)
    .map((s) =>
      s.startsWith('**') && s.endsWith('**') && s.length > 4
        ? { text: s.slice(2, -2), bold: true }
        : { text: s, bold: false },
    )
}

/** The answer as plain text, for the clipboard: no citation markers, no markdown. */
export function plainText(answer: string): string {
  return answer
    .replace(/\s*\[\d{1,2}\]/g, '')
    .replace(/\*\*([^*\n]+)\*\*/g, '$1')
    .replace(/^\s*[*•]\s+/gm, '- ')
}
