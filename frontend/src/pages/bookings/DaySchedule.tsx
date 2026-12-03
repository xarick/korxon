import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { cn, formatTime } from '@/lib/utils'
import { useAuth } from '@/stores/auth'
import type { Booking, BookingResource } from '@/types/api'

import { DAY_END_HOUR, DAY_START_HOUR, HOUR_PX, KIND_ICON } from './meta'

const HOURS = Array.from({ length: DAY_END_HOUR - DAY_START_HOUR }, (_, i) => DAY_START_HOUR + i)
const HEIGHT = HOURS.length * HOUR_PX

/** Hozir boshlangan katak uchun: o'tgan vaqtga bron qilib bo'lmaydi */
function roundUp5(date: Date) {
  const d = new Date(date)
  d.setSeconds(0, 0)
  d.setMinutes(Math.ceil(d.getMinutes() / 5) * 5)
  return d
}

function useNow() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 60_000)
    return () => clearInterval(timer)
  }, [])
  return now
}

/** Kunlik jadval: ustunlar — resurslar, qatorlar — soatlar. Bo'sh joyni bosish — shu vaqtga bron. */
export function DaySchedule({
  day,
  resources,
  bookings,
  onSlot,
  onOpen,
}: {
  day: string
  resources: BookingResource[]
  bookings: Booking[]
  onSlot: (resourceId: number, start: Date) => void
  onOpen: (booking: Booking) => void
}) {
  const { t } = useTranslation()
  const now = useNow()
  const meId = useAuth((s) => s.me?.user.id)
  const origin = new Date(`${day}T${String(DAY_START_HOUR).padStart(2, '0')}:00:00`).getTime()
  const toPx = (time: number) => ((time - origin) / 3_600_000) * HOUR_PX
  const nowPx = toPx(now.getTime())

  return (
    <div className="overflow-x-auto">
      <div className="flex min-w-max">
        {/* Soatlar */}
        <div className="sticky left-0 z-20 w-14 shrink-0 border-r border-slate-100 bg-white">
          <div className="h-14 border-b border-slate-100" />
          <div className="relative" style={{ height: HEIGHT }}>
            {HOURS.map((h, i) => (
              <div key={h} className="absolute right-2 -translate-y-1/2 text-xs text-slate-400" style={{ top: i * HOUR_PX }}>
                {i > 0 && `${String(h).padStart(2, '0')}:00`}
              </div>
            ))}
          </div>
        </div>

        {resources.map((r) => {
          const Icon = KIND_ICON[r.kind]
          const items = bookings.filter((b) => b.resource_id === r.id)
          return (
            <div key={r.id} className="w-48 shrink-0 border-r border-slate-100 last:border-r-0 lg:w-auto lg:min-w-48 lg:flex-1">
              <div className="flex h-14 flex-col justify-center border-b border-slate-100 px-3" title={r.description ?? undefined}>
                <div className="flex items-center gap-1.5 truncate text-sm font-medium text-slate-900">
                  <Icon className="size-4 shrink-0 text-slate-400" />
                  <span className="truncate">{r.name}</span>
                </div>
                <div className="truncate text-xs text-slate-500">
                  {[r.location, r.capacity && t('bookings.seats', { count: r.capacity })].filter(Boolean).join(' · ') || ' '}
                </div>
              </div>
              <div className="relative" style={{ height: HEIGHT }}>
                {/* Yarim soatlik bo'sh kataklar */}
                {HOURS.flatMap((h) =>
                  [0, 30].map((m) => {
                    const start = new Date(origin + ((h - DAY_START_HOUR) * 60 + m) * 60_000)
                    const past = start.getTime() + 30 * 60_000 <= now.getTime()
                    return (
                      <button
                        key={`${h}:${m}`}
                        type="button"
                        disabled={past}
                        aria-label={`${r.name} ${formatTime(start)}`}
                        onClick={() => onSlot(r.id, start.getTime() < now.getTime() ? roundUp5(now) : start)}
                        className={cn(
                          'absolute inset-x-0 border-slate-100',
                          m === 0 ? 'border-t' : 'border-t border-dashed border-t-slate-50',
                          past ? 'cursor-default bg-slate-50/60' : 'hover:bg-brand-50',
                        )}
                        style={{ top: ((h - DAY_START_HOUR) * 2 + m / 30) * (HOUR_PX / 2), height: HOUR_PX / 2 }}
                      />
                    )
                  }),
                )}
                {items.map((b) => {
                  const top = Math.max(0, toPx(new Date(b.start_at).getTime()))
                  const bottom = Math.min(HEIGHT, toPx(new Date(b.end_at).getTime()))
                  if (bottom <= 0 || top >= HEIGHT) return null
                  const mine = b.user?.id === meId
                  return (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => onOpen(b)}
                      className={cn(
                        'absolute inset-x-1 z-10 overflow-hidden rounded-md border px-2 py-1 text-left text-xs shadow-sm transition-shadow hover:shadow-md',
                        mine ? 'border-brand-200 bg-brand-50 text-brand-900' : 'border-slate-200 bg-slate-100 text-slate-700',
                      )}
                      style={{ top: top + 1, height: Math.max(bottom - top - 2, 18) }}
                    >
                      <div className="truncate font-medium">{b.title}</div>
                      <div className="truncate opacity-75">
                        {formatTime(b.start_at)}–{formatTime(b.end_at)}
                        {b.user && ` · ${b.user.full_name}`}
                      </div>
                    </button>
                  )
                })}
                {nowPx > 0 && nowPx < HEIGHT && (
                  <div className="pointer-events-none absolute inset-x-0 z-10 border-t-2 border-red-400" style={{ top: nowPx }} />
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
