import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import type { SseClientOptions } from '../sseClient'

// Each stream stays open until the test ends it.
const streams: { end: () => void }[] = []

vi.mock('../sseClient', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../sseClient')>()),
  streamSse: (options: SseClientOptions, signal: AbortSignal) =>
    new Promise<void>((resolve) => {
      streams.push({ end: resolve })
      signal.addEventListener('abort', () => resolve())
      options.onOpen()
    }),
}))

import { useLiveStore } from '../liveStore'

describe('liveStore', () => {
  let live: ReturnType<typeof useLiveStore>

  // Ends the open stream and tells after which delay the next one opened.
  async function reconnectDelay(): Promise<number> {
    const before = streams.length
    const ended = Date.now()
    streams.at(-1)!.end()
    while (streams.length === before) await vi.advanceTimersByTimeAsync(100)
    return Date.now() - ended
  }

  beforeEach(() => {
    vi.useFakeTimers()
    // The middle of the jitter, so a delay is exactly its step.
    vi.spyOn(Math, 'random').mockReturnValue(0.5)
    streams.length = 0
    setActivePinia(createPinia())
    live = useLiveStore()
    live.start()
  })

  afterEach(() => {
    live.stop()
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('waits longer each time the stream ends soon, and never stops trying', async () => {
    const delays: number[] = []
    for (let i = 0; i < 8; i++) delays.push(await reconnectDelay())

    expect(delays).toEqual([1000, 2000, 4000, 8000, 16000, 30000, 30000, 30000])
    expect(live.reconnectCount).toBe(8)
  })

  it('starts at one second again once a stream stayed open for thirty seconds', async () => {
    expect(await reconnectDelay()).toBe(1000)
    expect(await reconnectDelay()).toBe(2000)

    await vi.advanceTimersByTimeAsync(29_999)
    expect(await reconnectDelay()).toBe(4000)

    await vi.advanceTimersByTimeAsync(30_000)
    expect(await reconnectDelay()).toBe(1000)
  })

  it('starts at one second after a new sign-in', async () => {
    expect(await reconnectDelay()).toBe(1000)
    expect(await reconnectDelay()).toBe(2000)

    live.stop()
    live.start()

    expect(await reconnectDelay()).toBe(1000)
  })

  it('reconnects at once when the tab becomes visible', async () => {
    expect(await reconnectDelay()).toBe(1000)
    streams.at(-1)!.end()
    await vi.advanceTimersByTimeAsync(0)
    const before = streams.length

    document.dispatchEvent(new Event('visibilitychange'))

    expect(streams).toHaveLength(before + 1)
  })
})
