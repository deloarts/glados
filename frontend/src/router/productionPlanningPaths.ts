// The resources tabs that belong to production planning: machines, machine
// pools and crews. They share the resources route, so the
// router's production-planning gate matches them by path.
const PRODUCTION_PLANNING_TABS = ['machines', 'machine-pools', 'crews']

/** Whether `path` opens one of the production-planning resources tabs. */
export function isProductionPlanningResourcesPath(path: string): boolean {
  return PRODUCTION_PLANNING_TABS.some(
    (tab) => path === `/resources/${tab}` || path.startsWith(`/resources/${tab}/`),
  )
}
