import { CalendarPlus, ChevronLeft, ChevronRight, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDeleteCalendarDay, useFillHolidays, useSaveCalendarDay, useWorkCalendar } from '@/api/resources'
import { Badge, Button, Card, confirm, ErrorState, Field, Input, Modal, Select, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, formatDayMonth, formatMonthYear, formatWeekdayDate, localDay, localized } from '@/lib/utils'
import type { CalendarDay, CalendarKind, DayKind } from '@/types/api'

const KIND_STYLE: Record<CalendarKind, string> = {
  work: 'text-slate-700 hover:bg-slate-100',
  weekend: 'bg-slate-100 text-slate-400',
  holiday: 'bg-red-100 font-semibold text-red-700',
  dayoff: 'bg-amber-100 text-amber-800',
  workday: 'bg-emerald-100 font-semibold text-emerald-800',
}
const KIND_TONE = { holiday: 'red', dayoff: 'amber', workday: 'green' } as const
const KINDS: DayKind[] = ['holiday', 'dayoff', 'workday']
const WEEK_UZ = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']
const WEEK_RU = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

function iso(year: number, month: number, day: number) {
  return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`
}

/** Ishlab chiqarish kalendari: bayramlar, ko'chirilgan dam olish va ish kunlari. */
export function CalendarTab({ canManage }: { canManage: boolean }) {
  const { t, i18n } = useTranslation()
  const weekdays = i18n.language === 'ru' ? WEEK_RU : WEEK_UZ
  const [year, setYear] = useState(new Date().getFullYear())
  const [editing, setEditing] = useState<{ date: string; existing?: CalendarDay } | null>(null)
  const { data, isLoading, error, refetch } = useWorkCalendar(year)
  const fill = useFillHolidays()
  const today = localDay()

  const overrides = useMemo(() => new Map((data?.days ?? []).map((d) => [d.date, d])), [data])
  const kindOf = (date: string, weekday: number): CalendarKind => {
    const o = overrides.get(date)
    if (o) return o.kind
    return data?.weekend.includes((weekday + 6) % 7) ? 'weekend' : 'work'
  }

  const fillHolidays = async () => {
    try {
      const result = await fill.mutateAsync(year)
      toast.success(t('attendance.calendar.filled', { count: result.added }))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  if (isLoading) return <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
  if (error || !data) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const totalWorkdays = data.months.reduce((s, m) => s + m.workdays, 0)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-1">
          <Button variant="secondary" size="sm" onClick={() => setYear(year - 1)} aria-label="prev"><ChevronLeft className="size-4" /></Button>
          <span className="w-16 text-center text-sm font-semibold text-slate-900">{year}</span>
          <Button variant="secondary" size="sm" onClick={() => setYear(year + 1)} aria-label="next"><ChevronRight className="size-4" /></Button>
        </div>
        <span className="text-sm text-slate-500">
          {t('attendance.calendar.summary', { week: data.work_week, count: totalWorkdays })}
        </span>
        {canManage && (
          <Button className="ml-auto" variant="secondary" icon={<CalendarPlus className="size-4" />} loading={fill.isPending} onClick={fillHolidays}>
            {t('attendance.calendar.fill')}
          </Button>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {data.months.map((m) => {
          const first = new Date(year, m.month - 1, 1)
          const offset = (first.getDay() + 6) % 7
          const length = new Date(year, m.month, 0).getDate()
          return (
            <Card key={m.month} className="p-4">
              <div className="mb-2 flex items-baseline justify-between">
                <h3 className="text-sm font-semibold text-slate-900">{formatMonthYear(first)}</h3>
                <span className="text-xs text-slate-500">{t('attendance.workdays', { count: m.workdays })}</span>
              </div>
              <div className="grid grid-cols-7 gap-1 text-center text-xs">
                {weekdays.map((d) => <span key={d} className="pb-0.5 text-[10px] font-medium text-slate-400">{d}</span>)}
                {Array.from({ length: offset }, (_, i) => <span key={`e${i}`} />)}
                {Array.from({ length }, (_, i) => {
                  const day = i + 1
                  const date = iso(year, m.month, day)
                  const kind = kindOf(date, new Date(year, m.month - 1, day).getDay())
                  const o = overrides.get(date)
                  return (
                    <button
                      key={day}
                      type="button"
                      disabled={!canManage}
                      title={o ? localized(o.name_uz, o.name_ru) || t(`attendance.calendar.kind.${o.kind}`) : undefined}
                      onClick={() => setEditing({ date, existing: o })}
                      className={cn(
                        'flex h-7 items-center justify-center rounded-md tabular-nums disabled:cursor-default',
                        KIND_STYLE[kind],
                        date === today && 'ring-2 ring-brand-500',
                      )}
                    >
                      {day}
                    </button>
                  )
                })}
              </div>
            </Card>
          )
        })}
      </div>

      <Card>
        <ul className="divide-y divide-slate-100">
          {data.days.map((d) => (
            <li key={d.id} className="flex items-center gap-3 px-5 py-2.5 text-sm">
              <span className="w-44 shrink-0 text-slate-600">{formatWeekdayDate(d.date)}</span>
              <Badge tone={KIND_TONE[d.kind]}>{t(`attendance.calendar.kind.${d.kind}`)}</Badge>
              <span className="min-w-0 flex-1 truncate text-slate-900">{localized(d.name_uz, d.name_ru)}</span>
              {canManage && (
                <Button variant="ghost" size="sm" onClick={() => setEditing({ date: d.date, existing: d })}>{t('common.edit')}</Button>
              )}
            </li>
          ))}
          {!data.days.length && <li className="px-5 py-8 text-center text-sm text-slate-500">{t('attendance.calendar.empty')}</li>}
        </ul>
      </Card>
      <p className="text-xs text-slate-500">{t('attendance.calendar.hint')}</p>

      {editing && <DayModal date={editing.date} existing={editing.existing} onClose={() => setEditing(null)} />}
    </div>
  )
}

function DayModal({ date, existing, onClose }: { date: string; existing?: CalendarDay; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveCalendarDay()
  const remove = useDeleteCalendarDay()
  const [kind, setKind] = useState<DayKind>(existing?.kind ?? 'holiday')
  const [nameUz, setNameUz] = useState(existing?.name_uz ?? '')
  const [nameRu, setNameRu] = useState(existing?.name_ru ?? '')

  const submit = async () => {
    try {
      await save.mutateAsync({ date, kind, name_uz: nameUz || null, name_ru: nameRu || null })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  const reset = async () => {
    if (!(await confirm({ title: t('attendance.calendar.reset_confirm'), message: t('attendance.calendar.reset_message', { date: formatDayMonth(date) }), danger: true }))) return
    try {
      await remove.mutateAsync(date)
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={formatWeekdayDate(date)}
      footer={
        <>
          {existing && (
            <Button variant="ghost" className="mr-auto text-red-600" icon={<Trash2 className="size-4" />} loading={remove.isPending} onClick={reset}>
              {t('attendance.calendar.reset')}
            </Button>
          )}
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('attendance.calendar.kind_label')}>
          <Select value={kind} onChange={(e) => setKind(e.target.value as DayKind)}>
            {KINDS.map((k) => <option key={k} value={k}>{t(`attendance.calendar.kind.${k}`)}</option>)}
          </Select>
        </Field>
        <p className="text-xs text-slate-500">{t(`attendance.calendar.kind_hint.${kind}`)}</p>
        <Field label={t('attendance.calendar.name_uz')}>
          <Input value={nameUz} maxLength={255} onChange={(e) => setNameUz(e.target.value)} />
        </Field>
        <Field label={t('attendance.calendar.name_ru')}>
          <Input value={nameRu} maxLength={255} onChange={(e) => setNameRu(e.target.value)} />
        </Field>
      </div>
    </Modal>
  )
}
