import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import type { VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { mountWithApp } from '@/test-utils/mountWithApp'
import type { PrinterResponse } from '../../types/printerResponse'

vi.mock('@/core/api', () => ({
  default: { get: vi.fn<() => Promise<unknown>>().mockResolvedValue({ data: { items: [], total: 0 } }) },
}))

import { usePrintersStore } from '../../stores/printersStore'
import PrinterFormDialog from '../PrinterFormDialog.vue'

const LABEL_PRINTER = {
  id: 1,
  name: 'Label printer',
  internal_name: null,
  kind: 'zpl_label',
  host: '192.0.2.10',
  port: 9100,
  timeout_seconds: 5,
  transport: 'raw',
  ipp_uri_path: '/',
  head_dpi: 203,
  format_convert_factor: 2,
  default_media: null,
  location: null,
  vendor: null,
  model: null,
  firmware: null,
  bought_item_ids: [],
  enabled: true,
  is_default: false,
  note: null,
} as unknown as PrinterResponse

const RAW_DOCUMENT_PRINTER = {
  ...LABEL_PRINTER,
  id: 2,
  name: 'Office printer',
  kind: 'ipp_document',
  head_dpi: null,
  format_convert_factor: null,
} as PrinterResponse

let wrapper: VueWrapper | null = null

async function openDialog(printer: PrinterResponse | null) {
  wrapper ??= mountWithApp(PrinterFormDialog, {
    attachTo: document.body,
    pinia,
    props: { visible: false },
  })
  await wrapper.setProps({ visible: false })
  await wrapper.setProps({ visible: true, printer })
  await flushPromises()
  return wrapper
}

async function submit() {
  document.body.querySelector<HTMLFormElement>('form.printer-form')!.requestSubmit()
  await flushPromises()
}

async function chooseKind(dialog: VueWrapper, kind: string) {
  dialog.findAllComponents({ name: 'Select' })[0]!.vm.$emit('update:modelValue', kind)
  await flushPromises()
}

let pinia: ReturnType<typeof createPinia>
let update: ReturnType<typeof vi.spyOn>
let create: ReturnType<typeof vi.spyOn>

describe('PrinterFormDialog', () => {
  beforeEach(() => {
    pinia = createPinia()
    setActivePinia(pinia)
    const store = usePrintersStore()
    update = vi.spyOn(store, 'update').mockResolvedValue(LABEL_PRINTER)
    create = vi.spyOn(store, 'create').mockResolvedValue(LABEL_PRINTER)
  })

  afterEach(() => {
    wrapper?.unmount()
    wrapper = null
    document.body.innerHTML = ''
  })

  it('keeps transport raw and port 9100 of a document printer that is opened and saved', async () => {
    await openDialog(RAW_DOCUMENT_PRINTER)
    await submit()
    expect(update).toHaveBeenCalledWith(2, expect.objectContaining({ transport: 'raw', port: 9100 }))
  })

  it('keeps the dpi fields of a label printer opened after a document printer', async () => {
    await openDialog(RAW_DOCUMENT_PRINTER)
    await openDialog(LABEL_PRINTER)
    await submit()
    expect(update).toHaveBeenCalledWith(
      1,
      expect.objectContaining({ head_dpi: 203, format_convert_factor: 2 }),
    )
  })

  it('sets IPP and port 631 when the user switches the kind to document', async () => {
    const dialog = await openDialog(LABEL_PRINTER)
    await chooseKind(dialog, 'ipp_document')
    await submit()
    expect(update).toHaveBeenCalledWith(
      1,
      expect.objectContaining({ kind: 'ipp_document', transport: 'ipp', port: 631, head_dpi: null }),
    )
    expect(create).not.toHaveBeenCalled()
  })

  it('keeps a port set by hand when the kind changes', async () => {
    const dialog = await openDialog({ ...LABEL_PRINTER, port: 9200 })
    await chooseKind(dialog, 'ipp_document')
    await submit()
    expect(update).toHaveBeenCalledWith(1, expect.objectContaining({ transport: 'ipp', port: 9200 }))
  })
})
