import { AlertTriangle, ArrowRightLeft, Boxes, Download, PackageMinus, PackagePlus, Plus, Printer, Warehouse as WarehouseIcon } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { useProducts, useWarehouses, useWarehouseSummary } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { SearchBox } from '@/components/content/SearchBox'
import { Badge, Button, Card, Checkbox, PageHeader, Pagination, Select, Tabs } from '@/components/ui'
import { formatQuantity } from '@/features/warehouse/meta'
import { downloadFile } from '@/lib/api'
import { attempt } from '@/lib/attempt'
import { cn, formatMoney } from '@/lib/utils'
import type { MovementKind, Product } from '@/types/modules'

import { MovementsTab } from './MovementsTab'
import { MoveModal } from './MoveModal'
import { ProductEditor } from './ProductEditor'
import { ProductModal } from './ProductModal'
import { WarehousesTab } from './WarehousesTab'

type Tab = 'products' | 'movements' | 'warehouses'

export default function WarehousePage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const { data: summary } = useWarehouseSummary()
  const [move, setMove] = useState<{ kind: MovementKind; product?: Product } | null>(null)
  const [editing, setEditing] = useState<{ item?: Product } | null>(null)
  const requested = params.get('tab')
  const tab: Tab = requested === 'movements' || requested === 'warehouses' ? requested : 'products'
  const productId = Number(params.get('product')) || null
  const openProduct = (id: number | null) =>
    setParams((p) => {
      if (id) p.set('product', String(id))
      else p.delete('product')
      return p
    })

  return (
    <>
      <PageHeader
        title={t('warehouse.title')}
        description={t('warehouse.subtitle')}
        actions={
          <>
            <Button variant="secondary" icon={<Download className="size-4" />} onClick={() => attempt(() => downloadFile('/warehouse/export'))}>Excel</Button>
            <Button variant="secondary" icon={<PackageMinus className="size-4" />} onClick={() => setMove({ kind: 'out' })}>{t('warehouse.kinds.out')}</Button>
            <Button variant="secondary" icon={<ArrowRightLeft className="size-4" />} onClick={() => setMove({ kind: 'transfer' })}>{t('warehouse.kinds.transfer')}</Button>
            <Button icon={<PackagePlus className="size-4" />} onClick={() => setMove({ kind: 'in' })}>{t('warehouse.kinds.in')}</Button>
          </>
        }
      />
      {summary && (
        <div className="mb-6 grid grid-cols-1 gap-3 sm:grid-cols-3 sm:gap-4">
          <Card className="p-4"><p className="text-2xl font-semibold tabular-nums">{summary.products}</p><p className="text-sm text-slate-500">{t('warehouse.products_total')}</p></Card>
          <button type="button" className="text-left" onClick={() => setParams({ low: '1' })}>
            <Card className={cn('h-full p-4 hover:shadow-md', summary.low > 0 && 'border-red-200 bg-red-50/40')}><p className="text-2xl font-semibold tabular-nums">{summary.low}</p><p className="text-sm text-slate-500">{t('warehouse.low_total')}</p></Card>
          </button>
          <Card className="p-4"><p className="text-2xl font-semibold tabular-nums">{formatMoney(summary.value)}</p><p className="text-sm text-slate-500">{t('warehouse.value_total')}</p></Card>
        </div>
      )}
      <div className="mb-4">
        <Tabs<Tab>
          value={tab}
          onChange={(v) => setParams(v === 'products' ? {} : { tab: v }, { replace: true })}
          tabs={[
            { value: 'products', label: t('warehouse.tabs.products') },
            { value: 'movements', label: t('warehouse.tabs.movements') },
            { value: 'warehouses', label: t('warehouse.tabs.warehouses') },
          ]}
        />
      </div>
      {tab === 'products' && <Products categories={summary?.categories ?? []} onOpen={openProduct} onAdd={() => setEditing({})} />}
      {tab === 'movements' && <MovementsTab />}
      {tab === 'warehouses' && <WarehousesTab />}
      {productId && !editing && !move && (
        <ProductModal id={productId} onClose={() => openProduct(null)} onEdit={(item) => setEditing({ item })} onMove={(kind, product) => setMove({ kind, product })} />
      )}
      {editing && <ProductEditor item={editing.item} summary={summary} onClose={() => setEditing(null)} onDeleted={() => openProduct(null)} />}
      {move && <MoveModal kind={move.kind} product={move.product} onClose={() => setMove(null)} />}
    </>
  )
}

function Products({ categories, onOpen, onAdd }: { categories: string[]; onOpen: (id: number) => void; onAdd: () => void }) {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const { data: warehouses = [] } = useWarehouses()
  const [filters, setFilters] = useState({ q: '', category: '', warehouse_id: '', include_inactive: false, page: 1 })
  const [selected, setSelected] = useState<number[]>([])
  const low = params.get('low') === '1'
  const query = useProducts({ ...filters, low })
  const { data } = query
  const set = (patch: Partial<typeof filters>) => setFilters((f) => ({ ...f, page: 1, ...patch }))
  const toggle = (id: number) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))

  return (
    <>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <SearchBox className="sm:w-64" onChange={(q) => set({ q })} placeholder={t('warehouse.search')} />
        <Select className="sm:w-44" value={filters.category} onChange={(e) => set({ category: e.target.value })} aria-label={t('warehouse.category')}>
          <option value="">{t('warehouse.all_categories')}</option>
          {categories.map((c) => <option key={c}>{c}</option>)}
        </Select>
        <Select className="sm:w-44" value={filters.warehouse_id} onChange={(e) => set({ warehouse_id: e.target.value })} aria-label={t('warehouse.warehouse')}>
          <option value="">{t('warehouse.all_warehouses')}</option>
          {warehouses.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
        </Select>
        <Checkbox label={t('warehouse.only_low')} checked={low} onChange={(e) => { setParams(e.target.checked ? { low: '1' } : {}, { replace: true }); set({}) }} />
        <Checkbox label={t('warehouse.include_inactive')} checked={filters.include_inactive} onChange={(e) => set({ include_inactive: e.target.checked })} />
        <div className="flex gap-2 sm:ml-auto">
          {selected.length > 0 && (
            <Button variant="secondary" icon={<Printer className="size-4" />} onClick={() => window.open(`/warehouse/labels?ids=${selected.join(',')}`, '_blank', 'noopener')}>{t('warehouse.labels')} ({selected.length})</Button>
          )}
          <Button variant="outline" icon={<Plus className="size-4" />} onClick={onAdd}>{t('warehouse.add')}</Button>
        </div>
      </div>
      <QueryState query={query} empty={!data?.items.length && t('warehouse.empty')} icon={<Boxes className="size-6" />}>
        <Card className={cn('overflow-hidden', query.isFetching && 'opacity-60')}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-left text-xs text-slate-500">
                <tr>
                  <th className="w-10 px-4 py-3" />
                  <th className="px-2 py-3 font-medium">{t('common.name')}</th>
                  <th className="hidden px-4 py-3 font-medium md:table-cell">{t('warehouse.category')}</th>
                  <th className="px-4 py-3 text-right font-medium">{t('warehouse.quantity')}</th>
                  <th className="hidden px-4 py-3 text-right font-medium sm:table-cell">{t('warehouse.price')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data?.items.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <input type="checkbox" className="size-4 rounded border-slate-300 text-brand-600" checked={selected.includes(p.id)} onChange={() => toggle(p.id)} aria-label={p.name} />
                    </td>
                    <td className="px-2 py-3">
                      <button type="button" className="text-left" onClick={() => onOpen(p.id)}>
                        <span className="block font-medium text-slate-900 hover:underline">{p.name}</span>
                        <span className="font-mono text-xs text-slate-500">{p.sku}</span>
                        {!p.is_active && <Badge className="ml-2">{t('common.inactive')}</Badge>}
                      </button>
                    </td>
                    <td className="hidden px-4 py-3 text-slate-600 md:table-cell">{p.category ?? '—'}</td>
                    <td className={cn('px-4 py-3 text-right whitespace-nowrap tabular-nums', p.is_low && 'font-semibold text-red-600')}>
                      {p.is_low && <AlertTriangle className="mr-1 inline size-3.5" />}
                      {formatQuantity(p.quantity)} {p.unit}
                    </td>
                    <td className="hidden px-4 py-3 text-right whitespace-nowrap text-slate-600 tabular-nums sm:table-cell">{p.price ? formatMoney(p.price) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data && <Pagination page={data.page} pages={data.pages} total={data.total} onChange={(page) => set({ page })} />}
        </Card>
      </QueryState>
      {!warehouses.length && <p className="mt-3 flex items-center gap-2 text-sm text-slate-500"><WarehouseIcon className="size-4" />{t('warehouse.need_warehouse')}</p>}
    </>
  )
}
