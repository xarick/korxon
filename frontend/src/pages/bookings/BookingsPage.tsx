import { CalendarClock, ChevronLeft, ChevronRight, Plus, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useBookingResources, useBookings, useCancelBooking, useMyBookings } from '@/api/resources'
import { Button, Card, confirm, EmptyState, ErrorState, InfoItem, Input, Modal, PageHeader, Select, Spinner, Tabs } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatDate, formatDateTime, formatTime, formatWeekdayDate, localDay } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Booking, BookingResource, ResourceKind } from '@/types/api'

import { BookingForm, type BookingDraft } from './BookingForm'
import { DaySchedule } from './DaySchedule'
import { KIND_ICON, nextHalfHour, RESOURCE_KINDS } from './meta'
import { ResourcesTab } from './ResourcesTab'

type Tab = 'schedule' | 'my' | 'resources'

function shiftDay(day: string, delta: number) {
  const d = new Date(`${day}T00:00:00`)
  d.setDate(d.getDate() + delta)
  return localDay(d)
}

export default function BookingsPage() {
  const { t } = useTranslation()
  const can = useCan()
  const [tab, setTab] = useState<Tab>('schedule')
  const [draft, setDraft] = useState<BookingDraft | null>(null)
  const [opened, setOpened] = useState<Booking | null>(null)
  const { data: resources = [], isLoading, error, refetch } = useBookingResources()

  const tabs: { value: Tab; label: string }[] = [
    { value: 'schedule', label: t('bookings.tabs.schedule') },
    { value: 'my', label: t('bookings.tabs.my') },
  ]
  if (can('bookings.manage')) tabs.push({ value: 'resources', label: t('bookings.tabs.resources') })

  return (
    <>
      <PageHeader
        title={t('bookings.title')}
        description={t('bookings.subtitle')}
        actions={
          resources.length > 0 && (
            <Button icon={<Plus className="size-4" />} onClick={() => setDraft({ resourceId: resources[0].id, start: nextHalfHour() })}>
              {t('bookings.new')}
            </Button>
          )
        }
      />
      <div className="mb-4">
        <Tabs tabs={tabs} value={tab} onChange={setTab} />
      </div>

      {tab === 'resources' ? (
        <ResourcesTab />
      ) : isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !resources.length ? (
        <Card>
          <EmptyState
            icon={<CalendarClock className="size-6" />}
            title={t('bookings.no_resources')}
            description={can('bookings.manage') ? t('bookings.no_resources_admin') : t('bookings.no_resources_hint')}
            action={can('bookings.manage') && <Button onClick={() => setTab('resources')}>{t('bookings.tabs.resources')}</Button>}
          />
        </Card>
      ) : tab === 'schedule' ? (
        <Schedule resources={resources} onSlot={(resourceId, start) => setDraft({ resourceId, start })} onOpen={setOpened} />
      ) : (
        <MyBookings onOpen={setOpened} />
      )}

      {draft && <BookingForm resources={resources} draft={draft} onClose={() => setDraft(null)} />}
      {opened && <BookingModal booking={opened} resource={resources.find((r) => r.id === opened.resource_id)} onClose={() => setOpened(null)} />}
    </>
  )
}

function Schedule({
  resources,
  onSlot,
  onOpen,
}: {
  resources: BookingResource[]
  onSlot: (resourceId: number, start: Date) => void
  onOpen: (b: Booking) => void
}) {
  const { t } = useTranslation()
  const [day, setDay] = useState(() => localDay())
  const [kind, setKind] = useState<ResourceKind | ''>('')
  const range = useMemo(() => {
    const start = new Date(`${day}T00:00:00`)
    const end = new Date(`${shiftDay(day, 1)}T00:00:00`)
    return [start.toISOString(), end.toISOString()] as const
  }, [day])
  const { data: bookings = [], isFetching } = useBookings(range[0], range[1])
  const shown = kind ? resources.filter((r) => r.kind === kind) : resources
  const kinds = RESOURCE_KINDS.filter((k) => resources.some((r) => r.kind === k))
  const today = localDay()

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3">
        <Button variant="secondary" size="sm" onClick={() => setDay(shiftDay(day, -1))} aria-label={t('bookings.prev_day')} icon={<ChevronLeft className="size-4" />} />
        <Button variant="secondary" size="sm" onClick={() => setDay(shiftDay(day, 1))} aria-label={t('bookings.next_day')} icon={<ChevronRight className="size-4" />} />
        <Button variant="secondary" size="sm" disabled={day === today} onClick={() => setDay(today)}>{t('bookings.today')}</Button>
        <h2 className="ml-1 text-base font-semibold text-slate-900">{formatWeekdayDate(day)}</h2>
        {isFetching && <Spinner className="size-4" />}
        <div className="ml-auto flex gap-2">
          {kinds.length > 1 && (
            <Select value={kind} onChange={(e) => setKind(e.target.value as ResourceKind | '')} className="w-40">
              <option value="">{t('bookings.all_kinds')}</option>
              {kinds.map((k) => <option key={k} value={k}>{t(`bookings.kinds.${k}`)}</option>)}
            </Select>
          )}
          <Input type="date" value={day} onChange={(e) => e.target.value && setDay(e.target.value)} className="w-40" />
        </div>
      </div>
      <DaySchedule day={day} resources={shown} bookings={bookings} onSlot={onSlot} onOpen={onOpen} />
    </Card>
  )
}

function MyBookings({ onOpen }: { onOpen: (b: Booking) => void }) {
  const { t } = useTranslation()
  const { data = [], isLoading } = useMyBookings()
  if (isLoading) return <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
  if (!data.length) {
    return (
      <Card>
        <EmptyState icon={<CalendarClock className="size-6" />} title={t('bookings.my_empty')} />
      </Card>
    )
  }
  return (
    <Card>
      <ul className="divide-y divide-slate-100">
        {data.map((b) => {
          const Icon = KIND_ICON[b.resource.kind]
          return (
            <li key={b.id}>
              <button type="button" onClick={() => onOpen(b)} className="flex w-full items-center gap-4 px-5 py-3 text-left hover:bg-slate-50">
                <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600"><Icon className="size-5" /></div>
                <div className="min-w-0 flex-1">
                  <div className="truncate font-medium text-slate-900">{b.title}</div>
                  <div className="truncate text-sm text-slate-500">{b.resource.name}</div>
                </div>
                <div className="text-right text-sm">
                  <div className="font-medium text-slate-900">{formatWeekdayDate(localDay(new Date(b.start_at)))}</div>
                  <div className="text-slate-500">{formatTime(b.start_at)}–{formatPeriodEnd(b)}</div>
                </div>
              </button>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

/** Bir kunda tugasa — faqat soat, aks holda sana bilan */
function formatPeriodEnd(b: Booking) {
  return localDay(new Date(b.start_at)) === localDay(new Date(b.end_at)) ? formatTime(b.end_at) : formatDateTime(b.end_at)
}

function BookingModal({ booking, resource, onClose }: { booking: Booking; resource?: BookingResource; onClose: () => void }) {
  const { t } = useTranslation()
  const cancel = useCancelBooking()
  const doCancel = async () => {
    const ok = await confirm({ title: t('bookings.cancel'), message: t('bookings.cancel_confirm'), confirmText: t('bookings.cancel'), danger: true })
    if (!ok) return
    try {
      await cancel.mutateAsync(booking.id)
      toast.success(t('bookings.cancelled'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={booking.title}
      description={resource?.name}
      footer={
        <>
          {booking.can_cancel && (
            <Button variant="ghost" className="mr-auto text-red-600" icon={<Trash2 className="size-4" />} loading={cancel.isPending} onClick={doCancel}>
              {t('bookings.cancel')}
            </Button>
          )}
          <Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>
        </>
      }
    >
      <dl className="grid gap-4 sm:grid-cols-2">
        <InfoItem label={t('bookings.when')} value={`${formatDate(booking.start_at)} ${formatTime(booking.start_at)}–${formatPeriodEnd(booking)}`} />
        <InfoItem label={t('bookings.who')} value={booking.user?.full_name} />
        {resource?.location && <InfoItem label={t('bookings.location')} value={resource.location} />}
        {booking.note && (
          <div className="sm:col-span-2">
            <InfoItem label={t('bookings.note')} value={<span className="whitespace-pre-line">{booking.note}</span>} />
          </div>
        )}
      </dl>
    </Modal>
  )
}
