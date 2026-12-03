import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useLeaveCalendar } from '@/api/resources'
import { Button, Card, EmptyState, ErrorState, Spinner } from '@/components/ui'
import { DepartmentSelect } from '@/features/employees/selects'
import { errorMessage } from '@/lib/api'
import { cn, deptName, formatDate, formatMonthYear } from '@/lib/utils'
import type { CalendarEntry, UserMini } from '@/types/api'

import { TYPE_COLOR } from './meta'

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

/** Oy bo'yicha jadval: kim qaysi kunlari ishda emas (tasdiqlangan arizalar). */
export function LeaveCalendar({ onOpen }: { onOpen: (id: number) => void }) {
  const { t } = useTranslation()
  const [month, setMonth] = useState(() => {
    const now = new Date()
    return new Date(now.getFullYear(), now.getMonth(), 1)
  })
  const [department, setDepartment] = useState<number | ''>('')
  const first = iso(month)
  const lastDay = useMemo(() => new Date(month.getFullYear(), month.getMonth() + 1, 0), [month])
  const { data = [], isLoading, error, refetch } = useLeaveCalendar({ start: first, end: iso(lastDay), department_id: department })

  const days = useMemo(
    () => Array.from({ length: lastDay.getDate() }, (_, i) => new Date(month.getFullYear(), month.getMonth(), i + 1)),
    [month, lastDay],
  )
  const rows = useMemo(() => {
    const byUser = new Map<number, { user: UserMini; department: CalendarEntry['department']; entries: CalendarEntry[] }>()
    for (const entry of data) {
      const row = byUser.get(entry.user.id) ?? { user: entry.user, department: entry.department, entries: [] }
      row.entries.push(entry)
      byUser.set(entry.user.id, row)
    }
    return [...byUser.values()].sort((a, b) => a.user.full_name.localeCompare(b.user.full_name))
  }, [data])
  const today = iso(new Date())
  const shift = (delta: number) => setMonth((m) => new Date(m.getFullYear(), m.getMonth() + delta, 1))

  return (
    <Card>
      <div className="flex flex-col gap-3 border-b border-slate-100 p-4 sm:flex-row sm:items-center">
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" onClick={() => shift(-1)} aria-label={t('common.prev')}><ChevronLeft className="size-5" /></Button>
          <span className="min-w-40 text-center font-semibold text-slate-900">{formatMonthYear(month)}</span>
          <Button variant="ghost" size="icon" onClick={() => shift(1)} aria-label={t('common.next')}><ChevronRight className="size-5" /></Button>
        </div>
        <div className="flex flex-wrap gap-3 text-xs text-slate-600 sm:ml-4">
          {(['vacation', 'sick_leave', 'business_trip', 'remote', 'absent'] as const).map((key) => (
            <span key={key} className="inline-flex items-center gap-1.5">
              <span className={cn('size-2.5 rounded-sm', TYPE_COLOR[key])} />
              {key === 'absent' ? t('requests.absent') : t(`requests.types.${key}`)}
            </span>
          ))}
        </div>
        <DepartmentSelect className="sm:ml-auto sm:w-60" value={department} onChange={(e) => setDepartment(e.target.value ? Number(e.target.value) : '')} placeholder={t('requests.all_departments')} />
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !rows.length ? (
        <EmptyState icon={<CalendarDays className="size-6" />} title={t('requests.calendar_empty')} />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-xs">
            <thead>
              <tr>
                <th className="sticky left-0 z-10 min-w-48 bg-white px-4 py-2 text-left font-medium text-slate-500">{t('requests.employee')}</th>
                {days.map((d) => {
                  const weekend = d.getDay() === 0 || d.getDay() === 6
                  return (
                    <th key={d.getDate()} className={cn('w-7 min-w-7 py-2 text-center font-medium', weekend ? 'text-slate-400' : 'text-slate-600', iso(d) === today && 'text-brand-700')}>
                      {d.getDate()}
                    </th>
                  )
                })}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.user.id} className="border-t border-slate-100">
                  <td className="sticky left-0 z-10 bg-white px-4 py-2">
                    <div className="font-medium text-slate-900">{row.user.full_name}</div>
                    {row.department && <div className="text-slate-500">{deptName(row.department)}</div>}
                  </td>
                  {days.map((d) => {
                    const day = iso(d)
                    const entry = row.entries.find((e) => e.start_date <= day && day <= e.end_date)
                    const weekend = d.getDay() === 0 || d.getDay() === 6
                    return (
                      <td key={day} className={cn('h-10 p-0.5', weekend && 'bg-slate-50', day === today && 'bg-brand-50')}>
                        {entry && (
                          <button
                            type="button"
                            // Sababi yashirilgan (hamkasbning) arizasini ochib bo'lmaydi
                            disabled={!entry.type}
                            onClick={() => onOpen(entry.id)}
                            title={`${entry.type ? t(`requests.types.${entry.type}`) : t('requests.absent')}: ${formatDate(entry.start_date)} – ${formatDate(entry.end_date)}`}
                            className={cn(
                              'block h-6 w-full opacity-90 enabled:hover:opacity-100 disabled:cursor-default',
                              TYPE_COLOR[entry.type ?? 'absent'],
                              day === entry.start_date && 'rounded-l-md',
                              day === entry.end_date && 'rounded-r-md',
                            )}
                          />
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}
