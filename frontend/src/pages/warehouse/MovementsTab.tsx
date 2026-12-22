import { ArrowRightLeft } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useMovements, useWarehouses } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Card, Input, Pagination, Select } from '@/components/ui'
import { formatQuantity, MOVEMENT_KINDS, MOVEMENT_TONE } from '@/features/warehouse/meta'
import { cn, deptName, formatDateTime } from '@/lib/utils'
import type { Movement } from '@/types/modules'

export function MovementsTab() {
  const { t } = useTranslation()
  const { data: warehouses = [] } = useWarehouses()
  const [filters, setFilters] = useState({ kind: '', warehouse_id: '', start: '', end: '', page: 1 })
  const query = useMovements(filters)
  const { data } = query
  const set = (patch: Partial<typeof filters>) => setFilters((f) => ({ ...f, page: 1, ...patch }))
  return (
    <>
      <div className="mb-4 grid gap-3 sm:grid-cols-4">
        <Select value={filters.kind} onChange={(e) => set({ kind: e.target.value })} aria-label={t('warehouse.kind')}>
          <option value="">{t('warehouse.all_kinds')}</option>
          {MOVEMENT_KINDS.map((k) => <option key={k} value={k}>{t(`warehouse.kinds.${k}`)}</option>)}
        </Select>
        <Select value={filters.warehouse_id} onChange={(e) => set({ warehouse_id: e.target.value })} aria-label={t('warehouse.warehouse')}>
          <option value="">{t('warehouse.all_warehouses')}</option>
          {warehouses.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
        </Select>
        <Input type="date" value={filters.start} onChange={(e) => set({ start: e.target.value })} aria-label={t('audit.date_from')} title={t('audit.date_from')} />
        <Input type="date" value={filters.end} onChange={(e) => set({ end: e.target.value })} aria-label={t('audit.date_to')} title={t('audit.date_to')} />
      </div>
      <QueryState query={query} empty={!data?.items.length && t('warehouse.movements_empty')} icon={<ArrowRightLeft className="size-6" />}>
        <Card className={cn(query.isFetching && 'opacity-60')}>
          <MovementList items={data?.items ?? []} />
          {data && <Pagination page={data.page} pages={data.pages} total={data.total} onChange={(page) => set({ page })} />}
        </Card>
      </QueryState>
    </>
  )
}

export function MovementList({ items, hideProduct }: { items: Movement[]; hideProduct?: boolean }) {
  const { t } = useTranslation()
  return (
    <ul className="divide-y divide-slate-100">
      {items.map((m) => {
        const amount = Number(m.quantity)
        const sign = m.kind === 'out' ? '−' : m.kind === 'in' || (m.kind === 'adjust' && amount > 0) ? '+' : amount < 0 ? '−' : ''
        const details = [
          m.to_warehouse ? `${m.warehouse.name} → ${m.to_warehouse.name}` : m.warehouse.name,
          m.partner,
          m.employee?.full_name,
          m.department && deptName(m.department),
          m.document_no && `№ ${m.document_no}`,
          m.note,
        ].filter(Boolean)
        return (
          <li key={m.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-5 py-3 text-sm">
            <Badge tone={MOVEMENT_TONE[m.kind]}>{t(`warehouse.kinds.${m.kind}`)}</Badge>
            <span className="min-w-0 flex-1 basis-48">
              {!hideProduct && <span className="block truncate font-medium text-slate-900">{m.product.name}</span>}
              <span className="block truncate text-xs text-slate-500">{details.join(' · ')}</span>
            </span>
            <span className="text-right">
              <span className="block font-medium whitespace-nowrap tabular-nums">{sign}{formatQuantity(Math.abs(amount))} {m.product.unit}</span>
              <span className="block text-xs text-slate-500">{t('warehouse.balance_after', { quantity: formatQuantity(m.balance_after) })}</span>
            </span>
            <span className="w-full text-xs text-slate-400 sm:w-40 sm:text-right">{formatDateTime(m.created_at)}<span className="block truncate">{m.actor?.full_name}</span></span>
          </li>
        )
      })}
    </ul>
  )
}
