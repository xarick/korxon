import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useAttendanceBoard } from '@/api/resources'
import { Avatar, Card, EmptyState, ErrorState, Input, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, formatTime } from '@/lib/utils'
import type { DayStatus } from '@/types/api'

import { formatLate, STATUS_DOT } from './meta'

type Filter = 'all' | 'present' | 'late' | 'absent' | 'away'
const AWAY: DayStatus[] = ['vacation', 'unpaid', 'sick', 'trip', 'remote']

/** Bugun: kim keldi, kim kechikdi, kim hali yo'q. */
export function BoardTab() {
  const { t } = useTranslation()
  const { data = [], isLoading, error, refetch } = useAttendanceBoard()
  const [filter, setFilter] = useState<Filter>('all')
  const [q, setQ] = useState('')

  const counts = useMemo(
    () => ({
      all: data.length,
      present: data.filter((r) => r.status === 'present').length,
      late: data.filter((r) => r.late_minutes > 0).length,
      absent: data.filter((r) => r.status === 'none' || r.status === 'absent').length,
      away: data.filter((r) => AWAY.includes(r.status)).length,
    }),
    [data],
  )
  const rows = data.filter((r) => {
    if (q && !r.employee.full_name.toLowerCase().includes(q.toLowerCase())) return false
    if (filter === 'present') return r.status === 'present'
    if (filter === 'late') return r.late_minutes > 0
    if (filter === 'absent') return r.status === 'none' || r.status === 'absent'
    if (filter === 'away') return AWAY.includes(r.status)
    return true
  })

  if (isLoading) return <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
  if (error) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {(['all', 'present', 'late', 'absent', 'away'] as Filter[]).map((key) => (
          <button
            key={key}
            type="button"
            onClick={() => setFilter(key)}
            className={cn(
              'rounded-xl border bg-white p-3 text-left transition-shadow hover:shadow-sm',
              filter === key ? 'border-brand-500 ring-1 ring-brand-500' : 'border-slate-200',
            )}
          >
            <p className="text-2xl font-semibold text-slate-900 tabular-nums">{counts[key]}</p>
            <p className="text-sm text-slate-500">{t(`attendance.board.${key}`)}</p>
          </button>
        ))}
      </div>
      <Input className="max-w-xs" placeholder={t('common.search')} value={q} onChange={(e) => setQ(e.target.value)} />
      <Card>
        {rows.length ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((r) => (
              <li key={r.employee.id} className="flex items-center gap-3 px-5 py-3">
                <Avatar name={r.employee.full_name} size="sm" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-slate-900">{r.employee.full_name}</p>
                  <p className="truncate text-xs text-slate-500">{[r.employee.position, r.employee.department].filter(Boolean).join(' · ')}</p>
                </div>
                <div className="shrink-0 text-right text-sm">
                  <p className="flex items-center justify-end gap-1.5">
                    <span className={cn('size-2 rounded-full', STATUS_DOT[r.status])} />
                    {r.status === 'none' ? t('attendance.not_yet') : t(`attendance.status.${r.status}`)}
                  </p>
                  {r.check_in_at && (
                    <p className="text-xs text-slate-500 tabular-nums">
                      {formatTime(r.check_in_at)} – {r.check_out_at ? formatTime(r.check_out_at) : '…'}
                      {r.late_minutes > 0 && <span className="ml-1 text-amber-700">{formatLate(r.late_minutes, t)}</span>}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title={t('attendance.no_employees')} />
        )}
      </Card>
    </div>
  )
}
