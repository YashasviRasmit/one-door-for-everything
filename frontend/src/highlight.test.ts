import { describe, expect, it } from 'vitest'
import { highlight } from './highlight'

function lines(...texts: string[]) {
  return texts.map((t) => {
    const span = document.createElement('span')
    span.textContent = t
    return span
  })
}

// Real lines from page 3 of the BU Placement Policy 2024-25, and the snippet the API cites.
const page = lines(
  '•',
  'All participating students are required to be present in the University on all days of placement-',
  'related activities in formal attires. For male students this means blazers/suits/shirt & tie, and for',
  'female students this means sarees/ business suits.',
  'It is the student’s responsibility to follow all deadlines arising out of the placement processes. For',
  'this purpose, the student must regularly check the emails, messages, or notices from the online',
)
const snippet =
  'For male students this means blazers/suits/shirt & tie, and for female students this means sarees/ business suits. ' +
  'It is the student’s responsibility to follow all deadlines arising out of the placement processes.'

describe('highlight', () => {
  it('marks every line of the cited passage, including lines that start mid-sentence', () => {
    const hits = highlight(page, snippet).map((s) => s.textContent)
    expect(hits).toEqual([page[2].textContent, page[3].textContent, page[4].textContent])
    expect(page[2].classList.contains('od-hit')).toBe(true)
  })

  it('leaves unrelated lines alone', () => {
    expect(page[1].classList.contains('od-hit')).toBe(false)
    expect(page[5].classList.contains('od-hit')).toBe(false)
  })

  it('does nothing for a very short snippet', () => {
    expect(highlight(lines('Fees are due'), 'Fees')).toEqual([])
  })
})
