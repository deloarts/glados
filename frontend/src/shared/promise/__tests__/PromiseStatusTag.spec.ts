import { describe, expect, it } from 'vitest'

import PromiseStatusTag from '../PromiseStatusTag.vue'
import type { LotPromiseResponse } from '../promiseTypes'
import { i18n } from '@/core/i18n'
import { mountWithApp } from '@/test-utils/mountWithApp'

function promise(overrides: Partial<LotPromiseResponse>): LotPromiseResponse {
  return {
    status: 'yellow',
    reason: 'material_date_assumed',
    deciding_position_id: 1,
    estimated: true,
    assumed: true,
    forecast_finish: '2026-03-06T11:00:00Z',
    target_date: '2026-03-09',
    status_since: '2026-03-02T08:00:00Z',
    pending_status: 'red',
    frozen: false,
    ...overrides,
  }
}

describe('PromiseStatusTag', () => {
  it('names the colour and says in its label what set the forecast', () => {
    const wrapper = mountWithApp(PromiseStatusTag, { props: { promise: promise({}) } })

    const tag = wrapper.findComponent({ name: 'Tag' })
    expect(tag.props('value')).toBe(i18n.global.t('production.promise.status.yellow'))
    expect(tag.props('severity')).toBe('warn')
    const label = tag.attributes('aria-label') ?? ''
    expect(label).toContain(i18n.global.t('production.promise.reason.material_date_assumed'))
    expect(label).toContain(i18n.global.t('production.promise.basis.assumed'))
    expect(label).toContain(
      i18n.global.t('production.promise.tooltip.pending', {
        status: i18n.global.t('production.promise.status.red'),
      }),
    )
  })

  it('shows a placeholder without a promise', () => {
    const wrapper = mountWithApp(PromiseStatusTag, { props: { promise: null } })

    expect(wrapper.findComponent({ name: 'Tag' }).exists()).toBe(false)
    expect(wrapper.find('.promise-status-empty').exists()).toBe(true)
  })
})
