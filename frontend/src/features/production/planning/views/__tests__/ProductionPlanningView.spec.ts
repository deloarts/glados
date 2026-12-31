import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises, type VueWrapper } from '@vue/test-utils'
import { createPinia, type Pinia } from 'pinia'
import Tooltip from 'openvue/tooltip'

import { mountWithApp } from '@/test-utils/mountWithApp'
import { LiveResource } from '@/core/realtime/resources'
import { addDays, toDateKey, todayStart } from '@/core/utils/dates'

import type { ProjectRef } from '@/core/types/projectRef'
import type {
  CommitmentOverviewResponse,
  ScheduleBoardOrderResponse,
  ScheduleBoardResponse,
} from '../../../types/scheduleBoardResponse'

const getMock =
  vi.fn<(url: string, config?: { params?: Record<string, unknown> }) => Promise<unknown>>()

vi.mock('@/core/api', () => ({
  default: {
    get: (url: string, config?: { params?: Record<string, unknown> }) => getMock(url, config),
  },
}))

// useLiveRefresh is replaced wholesale, capturing what it was called with.
const useLiveRefreshMock = vi.fn<(resources: string[], refetch: () => void) => void>()
vi.mock('@/core/realtime/useLiveRefresh', () => ({
  useLiveRefresh: (resources: string[], refetch: () => void) =>
    useLiveRefreshMock(resources, refetch),
}))

import ProductionPlanningView from '../ProductionPlanningView.vue'
import { NO_HIGHLIGHT, usePlanningBoardStore } from '../../../stores/planningBoardStore'

const TODAY = toDateKey(todayStart())

function makeOrder(overrides: Partial<ScheduleBoardOrderResponse> = {}): ScheduleBoardOrderResponse {
  return {
    order_id: 10,
    production_order_number: 'PO-10',
    lot_id: 1,
    lot_number: 'LOT-10',
    committed_day: TODAY,
    delivery_late: false,
    committed_day_late: false,
    delivery_target_date: null,
    delivery_days_late: null,
    lot_released: true,
    edit_version: 0,
    estimated_duration_minutes: 90,
    project_number: 'P-1',
    made_item_id: 1,
    made_item_part_number: 'PN-1',
    made_item_revision: 'A',
    quantity: 5,
    queue_sequence: 1,
    status: 'queued',
    pinned: false,
    planned_start: `${TODAY}T10:00:00Z`,
    planned_end: `${TODAY}T11:00:00Z`,
    lot_position_sequence: 1,
    lot_position_count: 1,
    conflicts: [],
    machine_pool_id: null,
    is_floating: false,
    trial_machine_id: null,
    ...overrides,
  }
}

let boardFixture: ScheduleBoardResponse
let overviewFixture: CommitmentOverviewResponse

function setupApiMock(): void {
  getMock.mockImplementation((url: string) => {
    if (url === '/production-schedule/') return Promise.resolve({ data: boardFixture })
    if (url === '/production-schedule/commitments') return Promise.resolve({ data: overviewFixture })
    return Promise.resolve({ data: { items: [], total: 0 } })
  })
}

const mounted: VueWrapper[] = []

async function mountView(pinia: Pinia = createPinia()) {
  const wrapper = mountWithApp(ProductionPlanningView, {
    pinia,
    attachTo: document.body,
    global: {
      directives: { tooltip: Tooltip },
      // The controls open Auto-Plan and the commitment dialog, covered by
      // their own spec.
      stubs: { RouterLink: true, PlanningBoardControls: true },
    },
  })
  mounted.push(wrapper)
  await flushPromises()
  return wrapper
}

describe('ProductionPlanningView', () => {
  beforeEach(() => {
    getMock.mockReset()
    useLiveRefreshMock.mockReset()
    boardFixture = {
      machines: [
        {
          machine_id: 1,
          machine_internal_name: 'Lathe 1',
          orders: [makeOrder()],
          capacity: [{ date: TODAY, available_minutes: 480, booked_minutes: 60, overbooked_minutes: 0 }],
        },
      ],
      pools: [],
      unassigned: [],
      stale_since: null,
      crew_load: null,
      engine_failed: false,
    }
    overviewFixture = {
      horizon_working_days: 5,
      committed_through: '2026-08-28',
      dispatch_tolerance: 3,
      stale_after_working_days: 2,
      resources: [
        {
          machine_id: 1,
          machine_pool_id: null,
          name: 'Lathe 1',
          committed_through: '2026-08-28',
          last_commit: '2026-08-21',
          stale: true,
          new_orders: 0,
        },
      ],
      shifted: [],
    } as unknown as CommitmentOverviewResponse
    setupApiMock()
  })

  afterEach(() => {
    localStorage.clear()
    for (const wrapper of mounted) wrapper.unmount()
    mounted.length = 0
    document.body.innerHTML = ''
  })

  it('reads four weeks of the schedule board from today and the commitment overview', async () => {
    await mountView()

    expect(getMock).toHaveBeenCalledWith('/production-schedule/', {
      params: { date_from: TODAY, date_to: toDateKey(addDays(todayStart(), 27)) },
    })
    expect(getMock).toHaveBeenCalledWith('/production-schedule/commitments', undefined)
  })

  it('shows how far the plan is committed in its band, the last commit below the board and counts the stale resources', async () => {
    overviewFixture = { ...overviewFixture, committed_through: TODAY }
    const wrapper = await mountView()

    expect(wrapper.get('[data-testid="planning-committed-through"]').text()).toContain('5 working days')
    expect(wrapper.get('[data-testid="planning-last-commit"]').text()).toContain('Last commit')
    const stale = wrapper.get('[data-testid="planning-stale"]')
    expect(stale.text()).toContain('Show Stale')
    expect(stale.text()).toContain('1')
  })

  it('shows only the lanes of stale resources while Show Stale is on', async () => {
    const wrapper = await mountView()

    await wrapper.get('[data-testid="planning-stale"]').trigger('click')

    expect(wrapper.find('[data-testid="planning-lane-machine-1"]').exists()).toBe(true)
    expect(wrapper.find('[data-testid="planning-lane-manual"]').exists()).toBe(false)
  })

  it('highlights the orders of the picked project and fades the others', async () => {
    const project = (number: string) => ({ id: 1, project_number: number, description: '' }) as ProjectRef
    const pinia = createPinia()
    const wrapper = await mountView(pinia)
    const store = usePlanningBoardStore(pinia)

    store.highlight = { ...NO_HIGHLIGHT, project: project('P-1') }
    await flushPromises()
    expect(wrapper.get('[data-testid="planning-block"]').classes()).toContain('block--highlighted')

    store.highlight = { ...NO_HIGHLIGHT, project: project('P-2') }
    await flushPromises()
    expect(wrapper.get('[data-testid="planning-block"]').classes()).toContain('block--faded')
  })

  it('draws a lane per machine with its order as a committed block', async () => {
    const wrapper = await mountView()

    expect(wrapper.find('[data-testid="planning-lane-machine-1"]').exists()).toBe(true)
    const blocks = wrapper.findAll('[data-testid="planning-block"]')
    expect(blocks).toHaveLength(1)
    expect(blocks[0]!.classes()).toContain('block--committed')
    expect(wrapper.find('[data-testid="planning-lane-manual"]').exists()).toBe(true)
  })

  it("opens the machine's orders when its lane name is clicked", async () => {
    const wrapper = await mountView()

    await wrapper.get('[data-testid="planning-lane-open-machine-1"]').trigger('click')
    await flushPromises()

    expect(document.body.textContent).toContain('PO-10')
  })

  it('refreshes on machine, pool, order, lot and crew changes', async () => {
    await mountView()

    const [resources, refetch] = useLiveRefreshMock.mock.calls[0]!
    expect(resources).toEqual([
      LiveResource.PRODUCTION_MACHINES,
      LiveResource.MACHINE_POOLS,
      LiveResource.PRODUCTION_ORDERS,
      LiveResource.PRODUCTION_LOTS,
      LiveResource.CREWS,
      LiveResource.SHIFTS,
      LiveResource.CREW_PEOPLE,
    ])

    getMock.mockClear()
    refetch()
    await flushPromises()
    expect(getMock).toHaveBeenCalledWith('/production-schedule/', expect.anything())
  })

  it('reloads the open orders on order and lot changes, so the external lane finds new lots', async () => {
    await mountView()

    const call = useLiveRefreshMock.mock.calls.find(
      ([resources]) => resources.join() === [LiveResource.PRODUCTION_ORDERS, LiveResource.PRODUCTION_LOTS].join(),
    )
    getMock.mockClear()
    call![1]()
    await flushPromises()
    expect(getMock).toHaveBeenCalledWith('/production-orders/', expect.anything())
  })

  it('keeps the newer board when an older load answers last', async () => {
    const wrapper = await mountView()
    const [, refetch] = useLiveRefreshMock.mock.calls[0]!
    const answers: ((board: ScheduleBoardResponse) => void)[] = []
    getMock.mockImplementation((url: string) => {
      if (url === '/production-schedule/') return new Promise((resolve) => answers.push((data) => resolve({ data })))
      if (url === '/production-schedule/commitments') return Promise.resolve({ data: overviewFixture })
      return Promise.resolve({ data: { items: [], total: 0 } })
    })

    refetch()
    refetch()
    answers[1]!({ ...boardFixture, machines: [{ ...boardFixture.machines[0]!, machine_internal_name: 'Newer' }] })
    await flushPromises()
    answers[0]!({ ...boardFixture, machines: [{ ...boardFixture.machines[0]!, machine_internal_name: 'Older' }] })
    await flushPromises()

    expect(wrapper.get('[data-testid="planning-lane-machine-1"]').text()).toContain('Newer')
  })

  it('switches a lane off from the views bar, remembers it and shows it again on Clear', async () => {
    const wrapper = await mountView()

    await wrapper.get('[data-testid="planning-lanes"]').trigger('click')
    await flushPromises()
    document.querySelector<HTMLInputElement>('[data-testid="planning-lane-toggle-machine-1"] input')!.click()
    await flushPromises()

    expect(wrapper.find('[data-testid="planning-lane-machine-1"]').exists()).toBe(false)
    expect(JSON.parse(localStorage.getItem('glados.planningBoard.hiddenLanes.v1')!)).toEqual(['machine-1'])

    await wrapper.findAll('button').find((b) => b.text() === 'Clear')!.trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-testid="planning-lane-machine-1"]').exists()).toBe(true)
  })

  it('starts with the lanes this browser switched off', async () => {
    localStorage.setItem('glados.planningBoard.hiddenLanes.v1', JSON.stringify(['manual']))
    const wrapper = await mountView()

    expect(wrapper.find('[data-testid="planning-lane-manual"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="planning-lane-machine-1"]').exists()).toBe(true)
  })

  it('reads the board again for a picked range once both ends are set', async () => {
    const wrapper = await mountView()
    const picker = wrapper.getComponent({ name: 'DatePicker' })
    const from = addDays(todayStart(), 7)
    getMock.mockClear()

    picker.vm.$emit('update:modelValue', [from, null])
    await flushPromises()
    expect(getMock).not.toHaveBeenCalledWith('/production-schedule/', expect.anything())

    picker.vm.$emit('update:modelValue', [from, addDays(from, 60)])
    await flushPromises()
    expect(getMock).toHaveBeenCalledWith('/production-schedule/', {
      params: { date_from: toDateKey(from), date_to: toDateKey(addDays(from, 60)) },
    })
  })

  it('draws the board of the last visit at once and brings it up to date', async () => {
    const pinia = createPinia()
    const first = await mountView(pinia)
    first.unmount()
    mounted.length = 0

    let answer!: (board: ScheduleBoardResponse) => void
    getMock.mockImplementation((url: string) => {
      if (url === '/production-schedule/') return new Promise((resolve) => (answer = (data) => resolve({ data })))
      if (url === '/production-schedule/commitments') return Promise.resolve({ data: overviewFixture })
      return Promise.resolve({ data: { items: [], total: 0 } })
    })
    const again = await mountView(pinia)

    expect(again.get('[data-testid="planning-lane-machine-1"]').text()).toContain('Lathe 1')

    answer({ ...boardFixture, machines: [{ ...boardFixture.machines[0]!, machine_internal_name: 'Lathe 1 New' }] })
    await flushPromises()
    expect(again.get('[data-testid="planning-lane-machine-1"]').text()).toContain('Lathe 1 New')
  })
})
