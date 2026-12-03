import { Car, DoorOpen, Projector, type LucideIcon } from 'lucide-react'

import type { ResourceKind } from '@/types/api'

export const RESOURCE_KINDS: ResourceKind[] = ['room', 'vehicle', 'equipment']

export const KIND_ICON: Record<ResourceKind, LucideIcon> = {
  room: DoorOpen,
  vehicle: Car,
  equipment: Projector,
}

/** Jadvalda ko'rinadigan ish soatlari */
export const DAY_START_HOUR = 7
export const DAY_END_HOUR = 21
export const HOUR_PX = 48

/** `<input type="datetime-local">` qiymati (mahalliy vaqt) */
export function toLocalInput(date: Date) {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function addMinutes(date: Date, minutes: number) {
  return new Date(date.getTime() + minutes * 60_000)
}

/** Keyingi to'liq yarim soat (yangi bron uchun boshlang'ich vaqt) */
export function nextHalfHour(from = new Date()) {
  const d = new Date(from)
  d.setSeconds(0, 0)
  d.setMinutes(d.getMinutes() < 30 ? 30 : 60)
  return d
}
