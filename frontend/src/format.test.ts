import { describe, expect, it } from 'vitest'
import { parseBlocks, plainText, splitBold } from './format'

describe('parseBlocks', () => {
  it('keeps plain prose as paragraphs', () => {
    expect(parseBlocks('One line\nsame paragraph.\n\nSecond [1].')).toEqual([
      { kind: 'p', text: 'One line same paragraph.' },
      { kind: 'p', text: 'Second [1].' },
    ])
  })

  it('groups bullet and numbered lines into lists', () => {
    expect(parseBlocks('Outlets:\n- Cafeteria [1]\n* Juice bar [2]\n\n1. Apply\n2) Wait\nDone.')).toEqual([
      { kind: 'p', text: 'Outlets:' },
      { kind: 'ul', items: ['Cafeteria [1]', 'Juice bar [2]'] },
      { kind: 'ol', items: ['Apply', 'Wait'] },
      { kind: 'p', text: 'Done.' },
    ])
  })

  it('does not mistake numbers in prose for a list', () => {
    expect(parseBlocks('1.5 CGPA is needed.')).toEqual([{ kind: 'p', text: '1.5 CGPA is needed.' }])
  })
})

describe('splitBold', () => {
  it('marks **bold** runs', () => {
    expect(splitBold('A **75%** rule')).toEqual([
      { text: 'A ', bold: false },
      { text: '75%', bold: true },
      { text: ' rule', bold: false },
    ])
  })
  it('leaves stray asterisks alone', () => {
    expect(splitBold('2 * 3')).toEqual([{ text: '2 * 3', bold: false }])
  })
})

describe('plainText', () => {
  it('drops citation markers and markdown', () => {
    expect(plainText('**Yes** [1].\n* Item [2]')).toBe('Yes.\n- Item')
  })
})
