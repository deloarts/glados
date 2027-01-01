import { describe, expect, it } from 'vitest'

import { hasBookedPieces } from '../bookedPieces'

const order = (...quantities: number[]) => ({ completions: quantities.map((quantity) => ({ quantity })) })

describe('hasBookedPieces', () => {
  it('is true once any order has pieces booked', () => {
    expect(hasBookedPieces([order(), order(3)])).toBe(true)
  })

  it('is false without a booking and after a full reversal', () => {
    expect(hasBookedPieces([])).toBe(false)
    expect(hasBookedPieces(null)).toBe(false)
    expect(hasBookedPieces([{}, order()])).toBe(false)
    expect(hasBookedPieces([order(3, -3)])).toBe(false)
  })

  it('stays true while part of the results stands', () => {
    expect(hasBookedPieces([order(3, 2, -3)])).toBe(true)
  })
})
