import { describe, expect, it } from 'vitest'

import { isProductionPlanningResourcesPath } from '../productionPlanningPaths'

describe('isProductionPlanningResourcesPath', () => {
  it('gates every planning tab of the resources section, the pools included', () => {
    for (const tab of ['machines', 'machine-pools', 'crews']) {
      expect(isProductionPlanningResourcesPath(`/resources/${tab}`)).toBe(true)
    }
  })

  it('leaves the other tabs and look-alike paths alone', () => {
    expect(isProductionPlanningResourcesPath('/resources/printers')).toBe(false)
    expect(isProductionPlanningResourcesPath('/resources')).toBe(false)
    expect(isProductionPlanningResourcesPath('/resources/crewsx')).toBe(false)
  })
})
