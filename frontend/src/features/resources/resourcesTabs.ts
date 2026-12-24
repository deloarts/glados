import { defineSectionTabs } from '@/shared/utils/sectionTabs'

// The resources section's tab views. They live outside the section page so the
// router can preload the opened tab together with the page.
export const RESOURCES_TABS = defineSectionTabs(
  {
    customers: () => import('@/features/customers/views/CustomerManagementView.vue'),
    suppliers: () => import('@/features/suppliers/views/SupplierManagementView.vue'),
    contacts: () => import('@/features/contacts/views/ContactManagementView.vue'),
    'article-groups': () =>
      import('@/features/article-groups/views/ArticleGroupManagementView.vue'),
    'product-families': () =>
      import('@/features/product-families/views/ProductFamilyManagementView.vue'),
    'fabrication-methods': () =>
      import('@/features/fabrication-method-management/views/FabricationMethodManagementView.vue'),
    'inspection-methods': () =>
      import('@/features/inspection-method-management/views/InspectionMethodManagementView.vue'),
    'product-devices': () =>
      import('@/features/product-devices/views/ProductDeviceResourcesView.vue'),
    'source-item-types': () =>
      import('@/features/source-item-types/views/SourceItemTypeManagementView.vue'),
    machines: () => import('@/features/production-machines/views/ProductionMachinesView.vue'),
    'machine-pools': () =>
      import('@/features/production-machines/views/MachinePoolManagementView.vue'),
    crews: () => import('@/features/crews/views/CrewsView.vue'),
    holidays: () => import('@/features/holidays/views/HolidayManagementView.vue'),
    printers: () => import('@/features/printers/views/PrinterManagementView.vue'),
    'print-labels': () => import('@/features/print-labels/views/PrintLabelManagementView.vue'),
    'print-dockets': () => import('@/features/print-dockets/views/PrintDocketManagementView.vue'),
    terminals: () => import('@/features/terminals/views/TerminalsView.vue'),
    infoscreens: () => import('@/features/infoscreens/views/InfoscreensView.vue'),
  },
  'customers',
)

export type ResourcesTab = keyof typeof RESOURCES_TABS.loaders
