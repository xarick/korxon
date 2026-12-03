import type { ApprovalStatus, RequestStatus, RequestType } from '@/types/api'
import type { Tone } from '@/components/ui'

export const REQUEST_TYPES: RequestType[] = [
  'vacation',
  'unpaid_leave',
  'sick_leave',
  'business_trip',
  'remote',
  'expense',
  'advance',
  'other',
]

/** Sanasi bor arizalar (kalendarda ko'rinadi) — backend'dagi `DATE_TYPES` bilan bir xil */
export const DATE_TYPES = new Set<RequestType>(['vacation', 'unpaid_leave', 'sick_leave', 'business_trip', 'remote'])
export const MONEY_TYPES = new Set<RequestType>(['expense', 'advance'])

export const STATUS_TONE: Record<RequestStatus, Tone> = {
  pending: 'amber',
  approved: 'green',
  rejected: 'red',
  cancelled: 'gray',
}

export const APPROVAL_TONE: Record<ApprovalStatus, Tone> = {
  waiting: 'gray',
  pending: 'amber',
  approved: 'green',
  rejected: 'red',
  skipped: 'gray',
}

/** Kalendardagi chiziq ranglari */
export const TYPE_COLOR: Record<RequestType | 'absent', string> = {
  vacation: 'bg-emerald-500',
  unpaid_leave: 'bg-teal-400',
  sick_leave: 'bg-red-400',
  business_trip: 'bg-blue-500',
  remote: 'bg-violet-400',
  expense: 'bg-slate-400',
  advance: 'bg-slate-400',
  other: 'bg-slate-400',
  absent: 'bg-slate-400',
}

/** Kalendar kunlari (ikkala sana ham kiradi) */
export function daysBetween(start: string, end: string): number {
  const ms = new Date(`${end}T00:00:00`).getTime() - new Date(`${start}T00:00:00`).getTime()
  return Math.round(ms / 86_400_000) + 1
}
