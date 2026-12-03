import type { TFunction } from 'i18next'

import { formatTime, formatWeekdayDate } from '@/lib/utils'
import type { CalendarKind, DayCell, DayStatus } from '@/types/api'

/** Tabel katagi ranglari (Excel bilan bir xil ma'noda) */
export const STATUS_CELL: Record<DayStatus, string> = {
  present: 'bg-emerald-50 text-emerald-800',
  remote: 'bg-cyan-50 text-cyan-800',
  weekend: 'bg-slate-100 text-slate-400',
  holiday: 'bg-red-50 text-red-600',
  vacation: 'bg-blue-50 text-blue-700',
  unpaid: 'bg-violet-50 text-violet-700',
  sick: 'bg-amber-50 text-amber-800',
  trip: 'bg-teal-50 text-teal-700',
  absent: 'bg-red-100 text-red-700 font-semibold',
  none: 'text-slate-300',
}

export const STATUS_DOT: Record<DayStatus, string> = {
  present: 'bg-emerald-500',
  remote: 'bg-cyan-500',
  weekend: 'bg-slate-300',
  holiday: 'bg-red-400',
  vacation: 'bg-blue-500',
  unpaid: 'bg-violet-500',
  sick: 'bg-amber-500',
  trip: 'bg-teal-500',
  absent: 'bg-red-600',
  none: 'bg-slate-200',
}

export const LEGEND: DayStatus[] = ['present', 'remote', 'vacation', 'unpaid', 'sick', 'trip', 'absent', 'holiday', 'weekend']

export function isOffDay(kind: CalendarKind) {
  return kind === 'weekend' || kind === 'holiday' || kind === 'dayoff'
}

/** "2026-12" → { year, month } va qo'shni oylar */
export function shiftMonth(year: number, month: number, delta: number) {
  const index = year * 12 + (month - 1) + delta
  return { year: Math.floor(index / 12), month: (index % 12) + 1 }
}

/** ISO vaqt → "HH:MM" (input type="time" uchun) */
export function toTimeInput(value: string | null) {
  if (!value) return ''
  const d = new Date(value)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

export function cellText(cell: DayCell, t: TFunction) {
  if (cell.status === 'present') return cell.hours != null ? String(cell.hours) : t('attendance.code.present')
  if (cell.status === 'none') return ''
  return t(`attendance.code.${cell.status}`)
}

export function cellTitle(cell: DayCell, t: TFunction) {
  const parts = [formatWeekdayDate(cell.date), t(`attendance.status.${cell.status}`)]
  if (cell.check_in_at) parts.push(`${formatTime(cell.check_in_at)} – ${cell.check_out_at ? formatTime(cell.check_out_at) : '…'}`)
  if (cell.late_minutes) parts.push(formatLate(cell.late_minutes, t))
  if (cell.note) parts.push(cell.note)
  return parts.join(' · ')
}

/** Kechikish: "+25 daq." yoki "+1 soat 10 daq." */
export function formatLate(minutes: number, t: TFunction) {
  if (minutes < 60) return t('attendance.late_short', { count: minutes })
  return t('attendance.late_long', { hours: Math.floor(minutes / 60), minutes: minutes % 60 })
}
