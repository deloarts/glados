import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import type { VueWrapper } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

const { camera, scanners, resolvePublicId } = vi.hoisted(() => ({
  camera: { has: () => Promise.resolve(true), start: () => Promise.resolve() },
  scanners: [] as { decode: (result: { data: string }) => void; destroyed: boolean }[],
  resolvePublicId: vi.fn<(id: string) => Promise<unknown>>(),
}))

vi.mock('qr-scanner', () => ({
  default: class {
    static hasCamera(): Promise<boolean> {
      return camera.has()
    }
    destroyed = false
    decode: (result: { data: string }) => void
    constructor(_video: unknown, decode: (result: { data: string }) => void) {
      this.decode = decode
      scanners.push(this)
    }
    start(): Promise<void> {
      return camera.start()
    }
    stop(): void {}
    destroy(): void {
      this.destroyed = true
    }
  },
}))
vi.mock('../../api/resolvePublicId', () => ({ resolvePublicId: (id: string) => resolvePublicId(id) }))
vi.mock('vue-router', async (importOriginal) => ({
  ...(await importOriginal<Record<string, unknown>>()),
  useRouter: () => ({ push: vi.fn<() => void>() }),
}))

import ScanDialog from '../ScanDialog.vue'

const CODE = { data: '11111111-1111-1111-1111-111111111111' }

let wrapper: VueWrapper | null = null

async function openScanner() {
  wrapper = mountWithApp(ScanDialog, { attachTo: document.body, props: { visible: false } })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

describe('ScanDialog', () => {
  beforeEach(() => {
    scanners.length = 0
    camera.has = () => Promise.resolve(true)
    camera.start = () => Promise.resolve()
    resolvePublicId.mockReset()
    resolvePublicId.mockRejectedValue(new Error('not found'))
  })

  afterEach(() => {
    wrapper?.unmount()
    wrapper = null
    document.body.innerHTML = ''
    vi.useRealTimers()
  })

  it('asks once for a code that stays in view, and again after three seconds', async () => {
    await openScanner()
    vi.useFakeTimers()
    for (let frame = 0; frame < 5; frame++) {
      scanners[0]!.decode(CODE)
      await vi.advanceTimersByTimeAsync(200)
    }
    expect(resolvePublicId).toHaveBeenCalledTimes(1)

    await vi.advanceTimersByTimeAsync(3000)
    scanners[0]!.decode(CODE)
    await vi.advanceTimersByTimeAsync(0)
    expect(resolvePublicId).toHaveBeenCalledTimes(2)
  })

  it('asks for another code at once', async () => {
    await openScanner()
    scanners[0]!.decode(CODE)
    await flushPromises()
    scanners[0]!.decode({ data: '22222222-2222-2222-2222-222222222222' })
    await flushPromises()
    expect(resolvePublicId).toHaveBeenCalledTimes(2)
  })

  it('starts no camera when it was closed meanwhile', async () => {
    let answer: (has: boolean) => void = () => {}
    camera.has = () => new Promise((resolve) => (answer = resolve))
    const dialog = await openScanner()
    await dialog.setProps({ visible: false })
    answer(true)
    await flushPromises()
    expect(scanners).toHaveLength(0)
  })

  it('lets go of a camera that started after it was closed', async () => {
    let started: () => void = () => {}
    camera.start = () => new Promise((resolve) => (started = resolve))
    const dialog = await openScanner()
    await dialog.setProps({ visible: false })
    started()
    await flushPromises()
    expect(scanners.every((scanner) => scanner.destroyed)).toBe(true)
  })

  it('starts one camera when Try Again is pressed twice', async () => {
    camera.start = () => Promise.reject(new Error('denied'))
    await openScanner()
    const answers: ((has: boolean) => void)[] = []
    camera.has = () => new Promise((resolve) => answers.push(resolve))
    const retry = document.body.querySelector<HTMLButtonElement>('.scan-state--error button')!
    retry.click()
    retry.click()
    for (const answer of answers) answer(true)
    await flushPromises()
    expect(answers).toHaveLength(2)
    expect(scanners).toHaveLength(2)
  })

  it('destroys the old scanner on Try Again', async () => {
    camera.start = () => Promise.reject(new Error('denied'))
    await openScanner()
    document.body.querySelector<HTMLButtonElement>('.scan-state--error button')!.click()
    await flushPromises()
    expect(scanners).toHaveLength(2)
    expect(scanners[0]!.destroyed).toBe(true)
  })
})
