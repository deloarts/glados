// What production cost, aliased from the generated OpenAPI schema. Amounts
// are net cents.
import type { Schemas } from '@/core/api/generated'

export type MadeItemCostResponse = Schemas['MadeItemCostResult']
export type MadeItemLotCostResponse = Schemas['MadeItemLotCostResult']
export type ExpectedMadeItemCostResponse = Schemas['ExpectedMadeItemCostResult']
export type ExpectedRunResponse = Schemas['ExpectedRunResult']
export type LotCostResponse = Schemas['LotCostWithOpenOrdersResult']
export type LotPurchaseResponse = Schemas['LotPurchaseResult']
export type ProductionOrderCostResponse = Schemas['ProductionOrderCostResult']
export type MachineCostsResponse = Schemas['MachineCostsResult']
export type MachineCostResponse = Schemas['MachineCostResult']
