import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { isChunkLoadError, reloadOnceFor } from '../chunkReload'

const assign = vi.fn<(path: string) => void>()
const reload = vi.fn<() => void>()
const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>()

describe('isChunkLoadError', () => {
  it.each([
    'Failed to fetch dynamically imported module: https://glados.example/assets/OrdersView-abc.js',
    'error loading dynamically imported module: https://glados.example/assets/OrdersView-abc.js',
    'Importing a module script failed.',
    'Unable to preload CSS for /assets/OrdersView-abc.css',
  ])('recognises "%s"', (message) => {
    expect(isChunkLoadError(new Error(message))).toBe(true)
  })

  it('leaves other errors alone', () => {
    expect(isChunkLoadError(new Error('Network Error'))).toBe(false)
    expect(isChunkLoadError('dynamically imported module')).toBe(false)
  })
})

describe('reloadOnceFor', () => {
  beforeEach(() => {
    vi.useFakeTimers({ now: new Date('2026-11-06T08:00:00Z') })
    vi.stubGlobal('location', {
      assign,
      reload,
      href: 'https://glados.example/meetings/3#card-9',
      pathname: '/meetings/3',
      search: '',
    })
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockResolvedValue(new Response(null, { status: 200 }))
    window.sessionStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('reloads to the target once', async () => {
    expect(await reloadOnceFor('/procurement/orders/7')).toBe(true)
    expect(assign).toHaveBeenCalledExactlyOnceWith('/procurement/orders/7')
  })

  it('reloads the open page also when its address has a fragment', async () => {
    expect(await reloadOnceFor('https://glados.example/meetings/3#card-9')).toBe(true)
    expect(reload).toHaveBeenCalledTimes(1)
    expect(assign).not.toHaveBeenCalled()
  })

  it('does not reload a second time within a minute', async () => {
    await reloadOnceFor('/dashboard')
    vi.advanceTimersByTime(59_000)
    expect(await reloadOnceFor('/dashboard')).toBe(false)
    vi.advanceTimersByTime(2_000)
    expect(await reloadOnceFor('/dashboard')).toBe(true)
    expect(assign).toHaveBeenCalledTimes(2)
  })

  it('stays while the server does not answer, and reloads once it does', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    expect(await reloadOnceFor('/dashboard')).toBe(false)
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 502 }))
    expect(await reloadOnceFor('/dashboard')).toBe(false)
    expect(assign).not.toHaveBeenCalled()

    expect(await reloadOnceFor('/dashboard')).toBe(true)
  })

  it('does nothing when storage is blocked', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    expect(await reloadOnceFor('/dashboard')).toBe(false)
    expect(assign).not.toHaveBeenCalled()
  })
})
