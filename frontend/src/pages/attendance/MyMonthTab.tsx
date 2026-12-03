import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useMyAttendance } from '@/api/resources'
import { Card, ErrorState, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, formatTime, localDay } from '@/lib/utils'

import { cellTitle, formatLate, STATUS_CELL } from './meta'
import { Legend, MonthSwitcher } from './TimesheetTab'

const WEEK_UZ = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']
const WEEK_RU = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

/** Xodimning o'z oyi: kalendar ko'rinishida. */
export function MyMonthTab() {
  const { t, i18n } = useTranslation()
  const now = new Date()
  const [year, setYear] = useState(now.getFullYear())
  const [month, setMonth] = useState(now.getMonth() + 1)
  const { data = [], isLoading, error, refetch } = useMyAttendance(year, month)
  const today = localDay()

  const offset = (new Date(year, month - 1, 1).getDay() + 6) % 7 // dushanbadan
  const worked = data.filter((c) => c.status === 'present' || c.status === 'remote').length
  const hours = data.reduce((sum, c) => sum + (c.hours ?? 0), 0)
  const late = data.filter((c) => c.late_minutes > 0).length

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-4">
        <MonthSwitcher year={year} month={month} onChange={(y, m) => { setYear(y); setMonth(m) }} />
        <div className="flex gap-4 text-sm text-slate-600">
          <span>{t('attendance.total.worked_days')}: <b className="text-slate-900">{worked}</b></span>
          <span>{t('attendance.total.hours')}: <b className="text-slate-900">{Math.round(hours * 10) / 10}</b></span>
          <span>{t('attendance.total.late')}: <b className={late ? 'text-amber-700' : 'text-slate-900'}>{late}</b></span>
        </div>
      </div>
      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data.length ? (
        <Card><p className="px-5 py-8 text-center text-sm text-slate-500">{t('attendance.no_card')}</p></Card>
      ) : (
        <Card className="p-3 sm:p-4">
          <div className="grid grid-cols-7 gap-1.5 text-center text-xs font-medium text-slate-500">
            {(i18n.language === 'ru' ? WEEK_RU : WEEK_UZ).map((d) => <div key={d}>{d}</div>)}
          </div>
          <div className="mt-1.5 grid grid-cols-7 gap-1.5">
            {Array.from({ length: offset }, (_, i) => <div key={`e${i}`} />)}
            {data.map((cell) => (
              <div
                key={cell.date}
                title={cellTitle(cell, t)}
                className={cn(
                  'min-h-16 rounded-lg p-1.5 text-left text-xs sm:min-h-20 sm:p-2',
                  STATUS_CELL[cell.status],
                  cell.status === 'none' && 'bg-slate-50',
                  cell.date === today && 'ring-2 ring-brand-500',
                )}
              >
                <p className="font-semibold">{Number(cell.date.slice(8))}</p>
                {cell.check_in_at ? (
                  <p className="mt-1 hidden tabular-nums sm:block">
                    {formatTime(cell.check_in_at)}–{cell.check_out_at ? formatTime(cell.check_out_at) : '…'}
                  </p>
                ) : (
                  cell.status !== 'none' && <p className="mt-1 hidden truncate sm:block">{t(`attendance.status.${cell.status}`)}</p>
                )}
                {cell.late_minutes > 0 && <p className="hidden text-amber-700 sm:block">{formatLate(cell.late_minutes, t)}</p>}
              </div>
            ))}
          </div>
        </Card>
      )}
      <Legend />
    </div>
  )
}
