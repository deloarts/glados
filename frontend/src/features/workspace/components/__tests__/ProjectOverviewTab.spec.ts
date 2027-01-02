import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import Tooltip from 'openvue/tooltip'

import { Permission } from '@/core/auth/permissions'
import { useCurrentUserStore } from '@/core/stores/currentUserStore'
import { userWithPermissions } from '@/test-utils/factories'
import { mountWithApp } from '@/test-utils/mountWithApp'
import type { ProjectResponse, ProjectSummaryResponse } from '@/features/projects'

const getCalculationsMock = vi.fn<(params: unknown) => Promise<{ total: number }>>()
const getChecklistsMock = vi.fn<(params: { verdict?: string }) => Promise<{ total: number }>>()
vi.mock('@/features/tools', () => ({ getCalculations: (params: unknown) => getCalculationsMock(params) }))
vi.mock('@/features/checklists', () => ({
  getChecklists: (params: { verdict?: string }) => getChecklistsMock(params),
}))

const getTimeAgainstSoldMock = vi.fn<(projectId: number) => Promise<unknown>>()
vi.mock('../../api/getProjectTimeAgainstSold', () => ({
  getProjectTimeAgainstSold: (projectId: number) => getTimeAgainstSoldMock(projectId),
}))

const getProjectCostMock = vi.fn<(projectId: number) => Promise<unknown>>()
vi.mock('../../api/getProjectCost', () => ({
  getProjectCost: (projectId: number) => getProjectCostMock(projectId),
}))

import ProjectOverviewTab from '../ProjectOverviewTab.vue'

function makeProject(overrides: Partial<ProjectResponse> = {}): ProjectResponse {
  return {
    id: 7,
    public_id: 'dddddddd-0000-0000-0000-000000000007',
    project_number: 'PRJ-007',
    customer_id: null,
    customer: null,
    product_id: null,
    product: null,
    description: null,
    status: 'active',
    designated_user_id: 1,
    created: '2026-01-01T00:00:00Z',
    changed: null,
    changed_by_id: null,
    changed_by: null,
    creator_id: 1,
    creator: null,
    production_time_budget: null,
    required_delivery_date_made: null,
    required_delivery_date_bought: null,
    edit_version: 0,
    actions: [],
    live_work: null,
    ...overrides,
  }
}

function makeSummary(overrides: Partial<ProjectSummaryResponse> = {}): ProjectSummaryResponse {
  return {
    cost_by_supplier: [],
    demand_counts: {},
    order_count: 0,
    total_delivered_cost: 0,
    total_ordered_cost: 0,
    ...overrides,
  }
}

function mountTab(project: ProjectResponse, summary: ProjectSummaryResponse | null = makeSummary(), bomCount = 0, permissions: string[] = [Permission.READ_COSTS]) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useCurrentUserStore().user = userWithPermissions(permissions)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/workspace/products/:id', name: 'ProductDetail', component: { template: '<div />' } },
    ],
  })
  return mountWithApp(ProjectOverviewTab, {
    pinia,
    props: { project, summary, bomCount },
    global: { plugins: [router], directives: { tooltip: Tooltip } },
  })
}

function count(wrapper: ReturnType<typeof mountTab>, row: string): string {
  return wrapper.get(`[data-testid="project-related-${row}"] [data-testid="related-count"]`).text()
}

describe('ProjectOverviewTab', () => {
  beforeEach(() => {
    getProjectCostMock.mockReset()
    getProjectCostMock.mockRejectedValue(new Error('not mocked'))
    getTimeAgainstSoldMock.mockReset()
    getTimeAgainstSoldMock.mockRejectedValue(new Error('not mocked'))
    getCalculationsMock.mockReset()
    getCalculationsMock.mockResolvedValue({ total: 0 })
    getChecklistsMock.mockReset()
    getChecklistsMock.mockResolvedValue({ total: 0 })
  })

  it('shows the project details, the description first, and links the product', () => {
    const wrapper = mountTab(
      makeProject({
        description: 'Line 2 retrofit',
        status: 'on_hold',
        customer: { id: 3, name: 'ACME Corp' } as ProjectResponse['customer'],
        product_id: 4,
        product: { id: 4, product_number: 'PN-4' } as ProjectResponse['product'],
      }),
    )

    expect(wrapper.findAll('dt').map((dt) => dt.text())[0]).toBe('Description')
    expect(wrapper.text()).toContain('Line 2 retrofit')
    expect(wrapper.text()).toContain('On Hold')
    expect(wrapper.text()).toContain('ACME Corp')
    expect(wrapper.get('[data-testid="project-product-link"]').attributes('href')).toBe('/workspace/products/4')
  })

  it('shows the in-house costs to a reader of costs only', async () => {
    getProjectCostMock.mockResolvedValue({
      project_id: 7,
      machine: 6200,
      labour: 4800,
      total: 11000,
      completed_orders: 3,
      uncosted_orders: 1,
    })
    const reader = mountTab(makeProject())
    await flushPromises()
    const row = reader.get('[data-testid="project-in-house-cost"]').text()
    expect(row).toContain('€110.00')
    expect(row).toContain('1 order without costs')

    getProjectCostMock.mockClear()
    const other = mountTab(makeProject(), makeSummary(), 0, [])
    await flushPromises()
    expect(other.find('[data-testid="project-in-house-cost"]').exists()).toBe(false)
    expect(getProjectCostMock).not.toHaveBeenCalled()
  })

  it('shows the procurement figures and tags only the demand statuses some demand has', () => {
    const wrapper = mountTab(
      makeProject({ production_time_budget: 480 }),
      makeSummary({ demand_counts: { open: 3, ordered: 2, canceled: 0 } }),
    )

    expect(wrapper.get('[data-testid="project-demands-open"]').text()).toBe('3 Open')
    expect(wrapper.get('[data-testid="project-demands-ordered"]').text()).toBe('2 Ordered')
    expect(wrapper.find('[data-testid="project-demands-canceled"]').exists()).toBe(false)
    expect(wrapper.get('[data-testid="project-procurement"]').text()).toContain('480 min')
  })

  it('counts the bill of material, orders, calculations and checklists of the project', async () => {
    getCalculationsMock.mockResolvedValue({ total: 4 })
    getChecklistsMock.mockImplementation(async (params) => ({ total: params.verdict === 'failed' ? 2 : 5 }))
    const wrapper = mountTab(makeProject(), makeSummary({ order_count: 6 }), 12)
    await flushPromises()

    expect(getCalculationsMock).toHaveBeenCalledWith({ project_id: 7, limit: 1 })
    expect(getChecklistsMock).toHaveBeenCalledWith({ project_id: 7, verdict: 'failed', limit: 1 })
    expect(count(wrapper, 'bom')).toBe('12')
    expect(count(wrapper, 'orders')).toBe('6')
    expect(count(wrapper, 'calculations')).toBe('4')
    expect(count(wrapper, 'checklists')).toBe('5')
    expect(wrapper.get('[data-testid="project-checklists-failed"]').text()).toBe('2 with findings')
  })

  it('leaves the ordered and delivered totals out for a user who may not see costs', () => {
    const wrapper = mountTab(
      makeProject(),
      makeSummary({ total_ordered_cost: null, total_delivered_cost: null }),
      0,
      [],
    )

    expect(wrapper.find('[data-testid="project-total-ordered"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="project-total-delivered"]').exists()).toBe(false)
  })

  it('shows empty figures while the summary is missing', () => {
    const wrapper = mountTab(makeProject(), null)

    expect(count(wrapper, 'orders')).not.toMatch(/\d/)
    expect(wrapper.get('[data-testid="project-total-ordered"]').text()).not.toMatch(/\d/)
  })

  it('opens the tab of a related row', async () => {
    const wrapper = mountTab(makeProject())

    for (const row of ['bom', 'orders', 'calculations', 'checklists']) {
      await wrapper.get(`[data-testid="project-related-${row}"]`).trigger('click')
    }

    expect(wrapper.emitted('openTab')).toEqual([['bom'], ['orders'], ['calculations'], ['checklists']])
  })

  it('shows the booked time against what was sold, warning above the budget', async () => {
    getTimeAgainstSoldMock.mockResolvedValue({
      project_id: 7,
      production_minutes: 660,
      production_budget_minutes: 600,
      qa_minutes: 45,
      qa_budget_minutes: null,
      completed_orders: 4,
    })
    const wrapper = mountTab(makeProject())
    await flushPromises()

    expect(getTimeAgainstSoldMock).toHaveBeenCalledWith(7)
    const production = wrapper.get('[data-testid="project-time-against-sold-production"]')
    expect(production.text()).toContain('11:00 h')
    expect(production.text()).toContain('10:00 h')
    expect(production.text()).toContain('110 %')
    expect(production.findComponent({ name: 'Tag' }).props('severity')).toBe('warn')
    const qa = wrapper.get('[data-testid="project-time-against-sold-qa"]')
    expect(qa.text()).toContain('0:45 h')
    expect(qa.text()).toContain('No budget')
    expect(wrapper.get('[data-testid="project-time-against-sold-note"]').text()).toContain('4')
  })

  it('reads the time against sold again when the budgets are saved', async () => {
    const sold = (production: number | null, qa: number | null) => ({
      project_id: 7,
      production_minutes: 60,
      production_budget_minutes: production,
      qa_minutes: 20,
      qa_budget_minutes: qa,
      completed_orders: 1,
    })
    getTimeAgainstSoldMock.mockResolvedValue(sold(120, null))
    const wrapper = mountTab(makeProject({ production_time_budget: 120 }))
    await flushPromises()

    getTimeAgainstSoldMock.mockResolvedValue(sold(300, 600))
    await wrapper.setProps({ project: makeProject({ production_time_budget: 300, qa_time_budget: 600 }) })
    await flushPromises()

    expect(getTimeAgainstSoldMock).toHaveBeenCalledTimes(2)
    expect(wrapper.get('[data-testid="project-time-against-sold-production"]').text()).toContain('5:00 h')
    expect(wrapper.get('[data-testid="project-time-against-sold-qa"]').text()).toContain('10:00 h')
    // The booked line names the budget, so the separate budget row is left out.
    expect(wrapper.text()).not.toContain('Production Time Budget')
    expect(wrapper.text()).not.toContain('300 min')
  })

  it('shows no time against sold while it cannot be read', async () => {
    const wrapper = mountTab(makeProject())
    await flushPromises()

    expect(wrapper.find('[data-testid="project-time-against-sold-production"]').exists()).toBe(false)
  })
})
