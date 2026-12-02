// Production KPI response types, aliased from the generated OpenAPI schema.
import type { Schemas } from '@/core/api/generated'

export type RatioResult = Schemas['RatioResult']

export type ThroughputTimeResult = Schemas['ThroughputTimeResult']

export type ProductionKpiSummaryResult = Schemas['ProductionKpiSummaryResult']

export type WeeklyKpiPointResult = Schemas['WeeklyKpiPointResult']

export type ProductionKpiWeeklyResult = Schemas['ProductionKpiWeeklyResult']

export type UtilizationRowResult = Schemas['UtilizationRowResult']

export type ProductionKpiUtilizationResult = Schemas['ProductionKpiUtilizationResult']

export type EstimateAccuracyRowResult = Schemas['EstimateAccuracyRowResult']

export type ProductionKpiEstimateAccuracyResult = Schemas['ProductionKpiEstimateAccuracyResult']
// The capacity checks are optional here, though the backend always sends
// them, so fixtures written before they existed stay valid.
export type ProductionKpiBookingQualityResult = Omit<
  Schemas['ProductionKpiBookingQualityResult'],
  'outside_shift' | 'absent_day_bookings'
> &
  Partial<
    Pick<Schemas['ProductionKpiBookingQualityResult'], 'outside_shift' | 'absent_day_bookings'>
  >

export type WaitingTimeRowResult = Schemas['WaitingTimeRowResult']

export type ProductionKpiWaitingTimeResult = Schemas['ProductionKpiWaitingTimeResult']

export type LateLotResult = Schemas['LateLotResult']

export type ProductionKpiLateLotsResult = Schemas['ProductionKpiLateLotsResult']

export type QualityByItemRowResult = Schemas['QualityByItemRowResult']

export type ProductionKpiQualityByItemResult = Schemas['ProductionKpiQualityByItemResult']

export type ScrapByReasonRowResult = Schemas['ScrapByReasonRowResult']

export type ProductionKpiScrapByReasonResult = Schemas['ProductionKpiScrapByReasonResult']

export type RejectedPerSupplierRowResult = Schemas['RejectedPerSupplierRowResult']

export type ProductionKpiRejectedPerSupplierResult = Schemas['ProductionKpiRejectedPerSupplierResult']
