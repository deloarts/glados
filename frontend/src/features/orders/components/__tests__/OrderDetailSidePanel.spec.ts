import { describe, it, expect, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

import { makeOrderResponse } from '@/test-utils/factories'
import { mountWithApp } from '@/test-utils/mountWithApp'
import type { ChangelogEntry } from '@/shared/utils/changelog'

const getChangelogMock = vi.fn<(id: number) => Promise<ChangelogEntry[]>>()
vi.mock('../../api/getOrderChangelog', () => ({
  getOrderChangelog: (id: number) => getChangelogMock(id),
}))
const getFilesMock = vi.fn<(id: number) => Promise<OrderFile[]>>()
vi.mock('../../api/getOrderFiles', () => ({ getOrderFiles: (id: number) => getFilesMock(id) }))
vi.mock('../../api/deleteOrderAttachment', () => ({
  deleteOrderAttachment: vi.fn<() => Promise<void>>().mockResolvedValue(undefined),
}))

import { useOrderFilesStore } from '../../stores/orderFilesStore'
import type { OrderFile } from '../../types/ordersResponse'
import OrderDetailSidePanel from '../OrderDetailSidePanel.vue'

const entry = (message: string): ChangelogEntry => ({
  timestamp: '2026-12-01 09:00',
  username: 'buyer',
  message,
})

describe('OrderDetailSidePanel', () => {
  it("shows the order's change log and reads it again when the order changes", async () => {
    getChangelogMock.mockResolvedValueOnce([entry('Created.')])
    const wrapper = mountWithApp(OrderDetailSidePanel, {
      props: { order: makeOrderResponse({ id: 9 }), canWrite: true, showFiles: false },
    })
    await flushPromises()
    expect(getChangelogMock).toHaveBeenCalledWith(9)
    expect(wrapper.text()).toContain('Created.')

    getChangelogMock.mockResolvedValueOnce([entry("File 'invoice.pdf' deleted."), entry('Created.')])
    await wrapper.setProps({ order: makeOrderResponse({ id: 9 }) })
    await flushPromises()

    expect(wrapper.text()).toContain("File 'invoice.pdf' deleted.")
  })

  it('reads the log again when a file of the order goes, though the order stays the same', async () => {
    getChangelogMock.mockReset()
    getChangelogMock.mockResolvedValue([entry('Created.')])
    getFilesMock.mockResolvedValueOnce([{ id: 4, order_id: 9, category: 'invoice' } as OrderFile])
    mountWithApp(OrderDetailSidePanel, {
      props: { order: makeOrderResponse({ id: 9 }), canWrite: true, showFiles: false },
    })
    const files = useOrderFilesStore()
    await files.fetchFiles(9)
    await flushPromises()
    getChangelogMock.mockClear()

    await files.remove(9, 4)
    await flushPromises()

    expect(getChangelogMock).toHaveBeenCalledWith(9)
  })
})
