import { Pencil } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { useMovements, useProduct } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Button, InfoItem, Modal } from '@/components/ui'
import { formatQuantity, MOVEMENT_KINDS } from '@/features/warehouse/meta'
import { formatMoney } from '@/lib/utils'
import type { MovementKind, Product } from '@/types/modules'

import { MovementList } from './MovementsTab'

export function ProductModal({ id, onClose, onEdit, onMove }: { id: number; onClose: () => void; onEdit: (p: Product) => void; onMove: (kind: MovementKind, p: Product) => void }) {
  const { t } = useTranslation()
  const query = useProduct(id)
  const { data: movements } = useMovements({ product_id: id, page_size: 10 })
  const p = query.data
  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={p?.name ?? '…'}
      description={p?.sku}
      footer={p && <Button variant="secondary" icon={<Pencil className="size-4" />} onClick={() => onEdit(p)}>{t('common.edit')}</Button>}
    >
      <QueryState query={query}>
        {p && (
          <div className="space-y-5">
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <InfoItem label={t('warehouse.quantity')} value={<span className={p.is_low ? 'font-semibold text-red-600' : 'font-semibold'}>{formatQuantity(p.quantity)} {p.unit}</span>} />
              <InfoItem label={t('warehouse.min_quantity')} value={p.min_quantity ? formatQuantity(p.min_quantity) : '—'} />
              <InfoItem label={t('warehouse.unit_price')} value={p.price ? formatMoney(p.price) : '—'} />
              <InfoItem label={t('warehouse.category')} value={p.category ?? '—'} />
            </dl>
            {p.balances.length > 0 && (
              <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 text-sm">
                {p.balances.map((b) => <li key={b.warehouse.id} className="flex justify-between px-4 py-2"><span>{b.warehouse.name}</span><span className="tabular-nums">{formatQuantity(b.quantity)} {p.unit}</span></li>)}
              </ul>
            )}
            {p.notes && <p className="text-sm whitespace-pre-line text-slate-600">{p.notes}</p>}
            <div className="flex flex-wrap gap-2">
              {MOVEMENT_KINDS.filter((k) => p.is_active || k !== 'in').map((k) => <Button key={k} size="sm" variant="outline" onClick={() => onMove(k, p)}>{t(`warehouse.kinds.${k}`)}</Button>)}
            </div>
            {!!movements?.items.length && <div className="rounded-lg border border-slate-200"><MovementList items={movements.items} hideProduct /></div>}
          </div>
        )}
      </QueryState>
    </Modal>
  )
}
