import { describe, it, expect, vi, afterEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import Tooltip from 'openvue/tooltip'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { i18n } from '@/core/i18n'

import type {
  ReleaseCandidateResponse,
  ReleaseLotsRequest,
  ReleaseLotsResponse,
} from '../../../types/scheduleBoardResponse'

// The open lots not yet released with their material, forecast start and
// readiness, the warning for selected lots that are not ready, and releasing
// the selected ones.

const getCandidatesMock = vi.fn<() => Promise<ReleaseCandidateResponse[]>>()
const releaseMock = vi.fn<(payload: ReleaseLotsRequest) => Promise<ReleaseLotsResponse>>()

vi.mock('../../../api/releaseLots', () => ({
  getReleaseCandidates: () => getCandidatesMock(),
  releaseLots: (payload: ReleaseLotsRequest) => releaseMock(payload),
}))

import ReleaseLotsDialog from '../ReleaseLotsDialog.vue'

function makeCandidate(overrides: Partial<ReleaseCandidateResponse> = {}): ReleaseCandidateResponse {
  return {
    lot_id: 7,
    lot_number: 'LS-7',
    project_number: 'P-100',
    made_item_part_number: 'MI-1',
    made_item_article_name: 'Bracket',
    material: 'ready',
    material_day: null,
    forecast_start: '2026-12-28T07:00:00Z',
    ready: true,
    ...overrides,
  }
}

const WAITING = makeCandidate({
  lot_id: 8,
  lot_number: 'LS-8',
  material: 'assumed',
  ready: false,
})

function mountDialog() {
  return mountWithApp(ReleaseLotsDialog, {
    props: { visible: true },
    global: { directives: { tooltip: Tooltip } },
    attachTo: document.body,
  })
}

function releaseButton(): HTMLButtonElement {
  return document.querySelector('[data-testid="release-submit"]') as HTMLButtonElement
}

afterEach(() => {
  vi.clearAllMocks()
  document.body.innerHTML = ''
})

describe('ReleaseLotsDialog', () => {
  it('lists each candidate with its material and whether it is ready', async () => {
    getCandidatesMock.mockResolvedValue([makeCandidate(), WAITING])
    const wrapper = mountDialog()
    await flushPromises()

    const text = document.body.textContent ?? ''
    expect(text).toContain('LS-7')
    expect(text).toContain('LS-8')
    expect(text).toContain(i18n.global.t('productionSchedule.release.material.ready'))
    expect(text).toContain(i18n.global.t('productionSchedule.release.material.assumed'))
    expect(text).toContain(i18n.global.t('productionSchedule.release.notReady'))
    expect(releaseButton().disabled).toBe(true)

    wrapper.unmount()
  })

  it('warns about a selected lot that is not ready and still releases it', async () => {
    getCandidatesMock.mockResolvedValue([makeCandidate(), WAITING])
    releaseMock.mockResolvedValue({ released: 2 })
    const wrapper = mountDialog()
    await flushPromises()

    await wrapper
      .findComponent({ name: 'DataTable' })
      .vm.$emit('update:selection', [makeCandidate(), WAITING])
    await flushPromises()
    expect(document.body.textContent).toContain(
      i18n.global.t('productionSchedule.release.notReadyWarning', { count: 1 }),
    )

    releaseButton().click()
    await flushPromises()

    expect(releaseMock).toHaveBeenCalledWith({ lot_ids: [7, 8] })
    expect(wrapper.emitted('released')).toHaveLength(1)
    expect(wrapper.emitted('update:visible')?.at(-1)).toEqual([false])

    wrapper.unmount()
  })

  it('says so when every open lot is released', async () => {
    getCandidatesMock.mockResolvedValue([])
    const wrapper = mountDialog()
    await flushPromises()

    expect(document.body.textContent).toContain(i18n.global.t('productionSchedule.release.empty'))

    wrapper.unmount()
  })
})
