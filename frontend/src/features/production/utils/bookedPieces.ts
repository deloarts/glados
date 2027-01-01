interface WithCompletions {
  completions?: { quantity: number }[]
}

/**
 * Whether the orders hold pieces booked and not reversed. A reversal is a
 * completion with a negative quantity, so orders whose results were all
 * reversed count as not booked.
 */
export function hasBookedPieces(orders: WithCompletions[] | null | undefined): boolean {
  const booked = (orders ?? [])
    .flatMap((order) => order.completions ?? [])
    .reduce((sum, completion) => sum + completion.quantity, 0)
  return booked > 0
}
