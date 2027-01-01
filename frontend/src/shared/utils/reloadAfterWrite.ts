/**
 * Waits for the reads that follow a stored write, and ignores their failure.
 * A failed reload only leaves older numbers on the page until the next one,
 * while reporting it as a failed booking makes people book a second time.
 */
export async function reloadAfterWrite(...reloads: Promise<unknown>[]): Promise<void> {
  await Promise.allSettled(reloads)
}
