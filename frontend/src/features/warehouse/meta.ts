import type { Tone } from '@/components/ui'
import type { MovementKind } from '@/types/modules'

export const MOVEMENT_KINDS: MovementKind[] = ['in', 'out', 'transfer', 'adjust']
export const MOVEMENT_TONE: Record<MovementKind, Tone> = { in: 'green', out: 'red', transfer: 'blue', adjust: 'amber' }

/** "12.500" → "12,5" (ortiqcha nollarsiz, guruhlab). */
export function formatQuantity(value: string | number) {
  return new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 3 }).format(Number(value))
}

/** Kiritilgan sonni API uchun: vergul ham qabul qilinadi. Noto'g'ri bo'lsa — null. */
export function parseQuantity(value: string) {
  const text = value.trim().replace(/\s/g, '').replace(',', '.')
  return /^\d+(\.\d{1,3})?$/.test(text) ? text : null
}
