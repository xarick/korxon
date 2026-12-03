import { Clock, LogIn, LogOut } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { useAttendanceToday, useCheckIn, useCheckOut } from '@/api/resources'
import { Badge, Button, Card, CardHeader } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatDayMonth, formatTime } from '@/lib/utils'
import { formatLate } from '@/pages/attendance/meta'

/** Bosh sahifadagi «Keldim / Ketdim» kartasi. Xodim kartochkasiga bog'lanmagan hisobda ko'rinmaydi. */
export function TodayCard({ className }: { className?: string }) {
  const { t } = useTranslation()
  const { data } = useAttendanceToday()
  const checkIn = useCheckIn()
  const checkOut = useCheckOut()
  if (!data?.has_employee) return null
  const record = data.record

  const run = async (action: typeof checkIn, message: string) => {
    try {
      await action.mutateAsync(undefined)
      toast.success(message)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const onLeave = ['vacation', 'unpaid', 'sick', 'trip'].includes(data.status)
  return (
    <Card className={className}>
      <CardHeader
        title={<span className="flex items-center gap-2"><Clock className="size-4 text-brand-600" />{t('attendance.today')}</span>}
        actions={<Link to="/attendance?tab=my" className="text-sm font-medium text-brand-700 hover:underline">{t('attendance.my_month')}</Link>}
      />
      <div className="space-y-3 px-5 pb-5">
        <p className="text-sm text-slate-600">
          {data.is_workday
            ? t('attendance.work_hours', { start: data.work_start.slice(0, 5), end: data.work_end.slice(0, 5) })
            : t('attendance.day_off')}
          {onLeave && <Badge tone="blue" className="ml-2">{t(`attendance.status.${data.status}`)}</Badge>}
        </p>
        {record?.check_in_at && (
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div className="rounded-lg bg-slate-50 px-3 py-2">
              <dt className="text-xs text-slate-500">{t('attendance.came')}</dt>
              <dd className="font-semibold text-slate-900 tabular-nums">
                {formatTime(record.check_in_at)}
                {record.late_minutes > 0 && (
                  <span className="ml-1.5 text-xs font-medium text-amber-700">{formatLate(record.late_minutes, t)}</span>
                )}
              </dd>
            </div>
            <div className="rounded-lg bg-slate-50 px-3 py-2">
              <dt className="text-xs text-slate-500">{t('attendance.left')}</dt>
              <dd className="font-semibold text-slate-900 tabular-nums">
                {record.check_out_at ? formatTime(record.check_out_at) : '—'}
                {record.hours != null && <span className="ml-1.5 text-xs font-normal text-slate-500">{t('attendance.hours', { count: record.hours })}</span>}
              </dd>
            </div>
          </dl>
        )}
        {!data.web_allowed ? (
          <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">{t('attendance.network_hint')}</p>
        ) : record && record.date !== data.date ? (
          // Kechagi tungi smena hali yopilmagan
          <div className="space-y-2">
            <p className="text-xs text-slate-500">{t('attendance.open_shift', { date: formatDayMonth(record.date) })}</p>
            <Button className="w-full" icon={<LogOut className="size-4" />} loading={checkOut.isPending} onClick={() => run(checkOut, t('attendance.checked_out'))}>
              {t('attendance.check_out')}
            </Button>
            <Button className="w-full" variant="secondary" icon={<LogIn className="size-4" />} loading={checkIn.isPending} onClick={() => run(checkIn, t('attendance.checked_in'))}>
              {t('attendance.check_in')}
            </Button>
          </div>
        ) : data.can_check_in ? (
          <Button className="w-full" icon={<LogIn className="size-4" />} loading={checkIn.isPending} onClick={() => run(checkIn, t('attendance.checked_in'))}>
            {t('attendance.check_in')}
          </Button>
        ) : (
          <Button
            className="w-full"
            variant="secondary"
            icon={<LogOut className="size-4" />}
            loading={checkOut.isPending}
            onClick={() => run(checkOut, t('attendance.checked_out'))}
          >
            {record?.check_out_at ? t('attendance.check_out_again') : t('attendance.check_out')}
          </Button>
        )}
        <p className="text-xs text-slate-400">{t('attendance.telegram_hint')}</p>
      </div>
    </Card>
  )
}
