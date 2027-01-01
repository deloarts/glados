import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ToastMessageOptions } from 'openvue/toast'

import { mountWithApp } from '@/test-utils/mountWithApp'

const toastAdd = vi.fn<(options: ToastMessageOptions) => void>()
vi.mock('openvue/usetoast', () => ({ useToast: () => ({ add: toastAdd }) }))

import ProductDeviceImagesSection from '../ProductDeviceImagesSection.vue'

async function flushWith(uploaded: boolean) {
  const flushPendingUploads = vi.fn<(id: number) => Promise<boolean>>().mockResolvedValue(uploaded)
  const wrapper = mountWithApp(ProductDeviceImagesSection, {
    props: { productId: 3, deviceId: null, canEdit: true },
    global: { stubs: { FilesSection: { methods: { flushPendingUploads }, template: '<div />' } } },
  })
  await (wrapper.vm as unknown as { flushPendingUploads: (id: number) => Promise<void> }).flushPendingUploads(8)
  expect(flushPendingUploads).toHaveBeenCalledWith(8)
  wrapper.unmount()
}

describe('ProductDeviceImagesSection', () => {
  beforeEach(() => {
    toastAdd.mockReset()
  })

  it('warns when a picture of a new device could not be uploaded', async () => {
    await flushWith(false)
    expect(toastAdd).toHaveBeenCalledWith(
      expect.objectContaining({ severity: 'warn', summary: expect.stringContaining('The device is saved') }),
    )
  })

  it('says nothing when every picture is there', async () => {
    await flushWith(true)
    expect(toastAdd).not.toHaveBeenCalled()
  })
})
