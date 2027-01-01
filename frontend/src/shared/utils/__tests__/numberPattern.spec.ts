import { describe, expect, it } from 'vitest'

import { matchesNumberPattern } from '../numberPattern'

describe('matchesNumberPattern', () => {
  it('leaves a number with an umlaut to the server, whose \\w includes it', () => {
    expect(matchesNumberPattern('Müller-01', String.raw`\w+-\d+`)).toBe(true)
  })

  it('refuses a plain number that does not match', () => {
    expect(matchesNumberPattern('Mueller', String.raw`\w+-\d+`)).toBe(false)
  })

  it('accepts everything without a pattern', () => {
    expect(matchesNumberPattern('anything', '')).toBe(true)
  })
})
