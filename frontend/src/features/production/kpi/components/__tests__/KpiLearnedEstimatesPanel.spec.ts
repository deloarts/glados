import { describe, it, expect, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { mountWithApp } from '@/test-utils/mountWithApp'

import KpiLearnedEstimatesPanel from '../KpiLearnedEstimatesPanel.vue'
import type { LearningReportResponse } from '../../../learning/types/learnedEstimates'

vi.mock('@/features/inspection-methods/api/getInspectionMethods', () => ({
  getInspectionMethods: vi.fn<() => Promise<unknown>>().mockResolvedValue({
    items: [{ id: 4, name: { enGB: 'Visual Check' }, archived: false }],
    total: 1,
    skip: 0,
    limit: 100,
  }),
}))

function makeReport(overrides: Partial<LearningReportResponse> = {}): LearningReportResponse {
  return {
    mode: 'show_only',
    samples: 5,
    sources: [
      { source: 'pdm', samples: 5, factor: 1.25, median_ratio: 1.2, spread: 0.1 },
      { source: 'glados', samples: 0, factor: null, median_ratio: null, spread: null },
      { source: 'none', samples: 5, factor: 3, median_ratio: 3, spread: 0.4 },
    ],
    complexity: [
      { expected: 'normal', assessed: 'normal', count: 3 },
      { expected: 'normal', assessed: 'very', count: 1 },
    ],
    inspection: [
      {
        inspection_method_id: 4,
        samples: 2,
        median_minutes_per_piece: 1.5,
        median_setup_minutes: 5,
      },
    ],
    ...overrides,
  }
}

describe('KpiLearnedEstimatesPanel', () => {
  it('rates each source with samples and leaves the empty ones out', async () => {
    const wrapper = mountWithApp(KpiLearnedEstimatesPanel, { props: { report: makeReport() } })
    await flushPromises()

    const text = wrapper.text()
    expect(text).toContain('Learned Estimates')
    expect(text).toContain('PDM')
    expect(text).toContain('× 1.25')
    expect(text).toContain('3 min per piece')
    expect(text).not.toContain('Glados estimate')
  })

  it('shows the complexity agreement and the inspection minutes by method name', async () => {
    const wrapper = mountWithApp(KpiLearnedEstimatesPanel, { props: { report: makeReport() } })
    await flushPromises()

    expect(wrapper.find('[data-testid="complexity-agreement"]').text()).toBe(
      '75.0% of 4 orders agree',
    )
    const text = wrapper.text()
    expect(text).toContain('Expected Normal, assessed Very Complex: 1')
    expect(text).toContain('Visual Check: 1.5 min per piece, setup 5 min (2)')
  })

  it('says so when only inspection orders are sampled and leaves out an unknown setup', async () => {
    const wrapper = mountWithApp(KpiLearnedEstimatesPanel, {
      props: {
        report: makeReport({
          samples: 1,
          sources: [{ source: 'pdm', samples: 0, factor: null, median_ratio: null, spread: null }],
          inspection: [
            {
              inspection_method_id: 4,
              samples: 1,
              median_minutes_per_piece: 6.75,
              median_setup_minutes: null,
            },
          ],
        }),
      },
    })
    await flushPromises()

    expect(wrapper.find('[data-testid="no-fabrication"]').text()).toBe(
      'No fabrication orders sampled yet.',
    )
    expect(wrapper.text()).not.toContain('Estimate Source')
    expect(wrapper.text()).toContain('Visual Check: 6.8 min per piece (1)')
  })

  it('shows the empty state without samples and nothing while learning is off', async () => {
    const empty = mountWithApp(KpiLearnedEstimatesPanel, {
      props: { report: makeReport({ samples: 0, sources: [], complexity: [], inspection: [] }) },
    })
    await flushPromises()
    expect(empty.text()).toContain('No completed orders sampled yet.')

    const off = mountWithApp(KpiLearnedEstimatesPanel, {
      props: { report: makeReport({ mode: 'off' }) },
    })
    await flushPromises()
    expect(off.text()).toBe('')
  })
})
