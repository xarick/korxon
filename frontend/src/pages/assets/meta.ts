import type { Tone } from '@/components/ui'
import type { AssetCategory, AssetStatus } from '@/types/api'

export const ASSET_CATEGORIES: AssetCategory[] = [
  'computer',
  'laptop',
  'monitor',
  'peripheral',
  'phone',
  'printer',
  'network',
  'furniture',
  'vehicle',
  'tool',
  'other',
]

export const ASSET_STATUSES: AssetStatus[] = ['in_stock', 'in_use', 'repair', 'lost', 'written_off']

export const ASSET_STATUS_TONE: Record<AssetStatus, Tone> = {
  in_stock: 'blue',
  in_use: 'green',
  repair: 'amber',
  lost: 'red',
  written_off: 'gray',
}

/** «Holatni o'zgartirish» da qaysi holatlarga o'tish mumkin (backend'dagi `TRANSITIONS`) */
export const TRANSITIONS: Record<AssetStatus, AssetStatus[]> = {
  in_stock: ['repair', 'lost', 'written_off'],
  in_use: ['in_stock', 'repair', 'lost', 'written_off'],
  repair: ['in_stock', 'written_off'],
  lost: ['in_stock', 'written_off'],
  written_off: [],
}
