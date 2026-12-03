import { ChevronLeft, ChevronRight, Download } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useEditAttendance, useTimesheet } from '@/api/resources'
import { Button, Card, EmptyState, ErrorState, Field, Input, Modal, Spinner, Textarea } from '@/components/ui'
import { DepartmentSelect } from '@/features/employees/selects'
import { downloadFile, errorMessage } from '@/lib/api'
import { cn, formatMonthYear, formatWeekdayDate, localDay } from '@/lib/utils'
import type { AttendanceEmployee, DayCell } from '@/types/api'

import { cellText, cellTitle, isOffDay, LEGEND, shiftMonth, STATUS_CELL, toTimeInput } from './meta'

export function MonthSwitcher({ year, month, onChange }: { year: number; month: number; onChange: (y: number, m: number) => void }) {
  const go = (delta: number) => {
    const next = shiftMonth(year, month, delta)
    onChange(next.year, next.month)
  }
  return (
    <div className="flex items-center gap-1">
      <Button variant="secondary" size="sm" onClick={() => go(-1)} aria-label="prev"><ChevronLeft className="size-4" /></Button>
      <span className="min-w-36 text-center text-sm font-semibold text-slate-900">{formatMonthYear(new Date(year, month - 1, 1))}</span>
      <Button variant="secondary" size="sm" onClick={() => go(1)} aria-label="next"><ChevronRight className="size-4" /></Button>
    </div>
  )
}

export function Legend() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-slate-600">
      {LEGEND.map((status) => (
        <span key={status} className="inline-flex items-center gap-1.5">
          <span className={cn('inline-flex h-5 min-w-5 items-center justify-center rounded px-1 text-[10px]', STATUS_CELL[status])}>
            {t(`attendance.code.${status}`)}
          </span>
          {t(`attendance.status.${status}`)}
        </span>
      ))}
    </div>
  )
}

export function TimesheetTab() {
  const { t } = useTranslation()
  const now = new Date()
  const [year, setYear] = useState(now.getFullYear())
  const [month, setMonth] = useState(now.getMonth() + 1)
  const [department, setDepartment] = useState<number | null>(null)
  const [editing, setEditing] = useState<{ employee: AttendanceEmployee; cell: DayCell } | null>(null)
  const [exporting, setExporting] = useState(false)
  const { data, isLoading, error, refetch } = useTimesheet(year, month, department)

  const exportXlsx = async () => {
    setExporting(true)
    try {
      await downloadFile('/attendance/timesheet/export', { year, month, department_id: department ?? undefined }, `tabel-${year}-${month}.xlsx`)
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <MonthSwitcher year={year} month={month} onChange={(y, m) => { setYear(y); setMonth(m) }} />
        <DepartmentSelect
          className="w-full sm:w-64"
          placeholder={t('attendance.all_departments')}
          value={department ?? ''}
          onChange={(e) => setDepartment(e.target.value ? Number(e.target.value) : null)}
        />
        <div className="ml-auto flex items-center gap-3">
          {data && <span className="text-sm text-slate-500">{t('attendance.workdays', { count: data.workdays })}</span>}
          <Button variant="secondary" icon={<Download className="size-4" />} loading={exporting} onClick={exportXlsx}>
            {t('attendance.export')}
          </Button>
        </div>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error || !data ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data.rows.length ? (
        <Card><EmptyState title={t('attendance.no_employees')} /></Card>
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-max min-w-full border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50 text-slate-500">
                  <th className="sticky left-0 z-10 w-36 min-w-36 border-b sm:w-auto sm:min-w-56 border-slate-200 bg-slate-50 px-3 py-2 text-left font-medium">
                    {t('attendance.employee')}
                  </th>
                  {data.days.map((day, i) => (
                    <th
                      key={day}
                      className={cn(
                        'w-8 border-b border-l border-slate-200 py-2 text-center font-medium tabular-nums',
                        isOffDay(data.day_kinds[i]) && 'bg-slate-100 text-slate-400',
                        data.day_kinds[i] === 'holiday' && 'text-red-500',
                      )}
                    >
                      {Number(day.slice(8))}
                    </th>
                  ))}
                  <th className="border-b border-l border-slate-200 px-2 py-2 font-medium">{t('attendance.total.worked_days')}</th>
                  <th className="border-b border-l border-slate-200 px-2 py-2 font-medium">{t('attendance.total.hours')}</th>
                  <th className="border-b border-l border-slate-200 px-2 py-2 font-medium">{t('attendance.total.late')}</th>
                  <th className="border-b border-l border-slate-200 px-2 py-2 font-medium">{t('attendance.total.absent')}</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={row.employee.id} className="group">
                    <td className="sticky left-0 z-10 max-w-36 border-b border-slate-100 bg-white px-3 py-1.5 group-hover:bg-slate-50 sm:max-w-none">
                      <p className="truncate text-sm font-medium text-slate-900">{row.employee.full_name}</p>
                      <p className="truncate text-slate-500">{row.employee.position || row.employee.department}</p>
                    </td>
                    {row.cells.map((cell) => (
                      <td key={cell.date} className="border-b border-l border-slate-100 p-0">
                        <button
                          type="button"
                          disabled={!data.can_edit}
                          title={cellTitle(cell, t)}
                          onClick={() => setEditing({ employee: row.employee, cell })}
                          className={cn(
                            'relative flex h-9 w-8 items-center justify-center tabular-nums',
                            (cell.edited || cell.note) &&
                              "after:absolute after:top-0.5 after:right-0.5 after:size-1.5 after:rounded-full after:bg-brand-500 after:content-['']",
                            STATUS_CELL[cell.status],
                            cell.late_minutes > 0 && 'ring-1 ring-inset ring-amber-400',
                            data.can_edit && 'hover:brightness-95',
                          )}
                        >
                          {cellText(cell, t)}
                        </button>
                      </td>
                    ))}
                    <td className="border-b border-l border-slate-100 px-2 text-center font-semibold tabular-nums">{row.totals.worked_days}</td>
                    <td className="border-b border-l border-slate-100 px-2 text-center tabular-nums">{row.totals.hours}</td>
                    <td className={cn('border-b border-l border-slate-100 px-2 text-center tabular-nums', row.totals.late && 'text-amber-700')}>{row.totals.late}</td>
                    <td className={cn('border-b border-l border-slate-100 px-2 text-center tabular-nums', row.totals.absent && 'font-semibold text-red-600')}>{row.totals.absent}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      <Legend />
      <p className="flex items-center gap-1.5 text-xs text-slate-500">
        <span className="size-1.5 shrink-0 rounded-full bg-brand-500" />
        {t('attendance.edited_hint')}
      </p>
      <p className="text-xs text-slate-500">{t(data?.can_edit ? 'attendance.edit_hint' : 'attendance.hours_hint')}</p>

      {editing && <EditModal employee={editing.employee} cell={editing.cell} onClose={() => setEditing(null)} />}
    </div>
  )
}

function EditModal({ employee, cell, onClose }: { employee: AttendanceEmployee; cell: DayCell; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useEditAttendance()
  const [checkIn, setCheckIn] = useState(toTimeInput(cell.check_in_at))
  const [checkOut, setCheckOut] = useState(toTimeInput(cell.check_out_at))
  const [note, setNote] = useState(cell.note ?? '')
  const future = cell.date > localDay()

  const submit = async () => {
    try {
      await save.mutateAsync({ employee_id: employee.id, date: cell.date, check_in: checkIn || null, check_out: checkOut || null, note: note || null })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={employee.full_name}
      description={`${formatWeekdayDate(cell.date)} · ${t(`attendance.status.${cell.status}`)}`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={future} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <Field label={t('attendance.came')}>
            <Input type="time" value={checkIn} onChange={(e) => setCheckIn(e.target.value)} />
          </Field>
          <Field label={t('attendance.left')} hint={t('attendance.night_hint')}>
            <Input type="time" value={checkOut} disabled={!checkIn} onChange={(e) => setCheckOut(e.target.value)} />
          </Field>
        </div>
        <Field label={t('attendance.note')}>
          <Textarea rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <p className="text-xs text-slate-500">{future ? t('attendance.future_hint') : t('attendance.manual_hint')}</p>
      </div>
    </Modal>
  )
}
