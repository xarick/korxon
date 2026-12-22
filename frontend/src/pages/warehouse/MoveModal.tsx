import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useMove, useProduct, useProducts, useWarehouses } from '@/api/modules'
import { SearchBox } from '@/components/content/SearchBox'
import { Button, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { DepartmentSelect, EmployeePicker } from '@/features/employees/selects'
import { formatQuantity, parseQuantity } from '@/features/warehouse/meta'
import { attempt } from '@/lib/attempt'
import type { MovementKind } from '@/types/modules'

interface Chosen {
  id: number
  name: string
  sku: string
  unit: string
}

export function MoveModal({ kind, product, onClose }: { kind: MovementKind; product?: Chosen; onClose: () => void }) {
  const { t } = useTranslation()
  const { data: all = [] } = useWarehouses()
  const warehouses = all.filter((w) => w.is_active)
  const [chosen, setChosen] = useState<Chosen | null>(product ?? null)
  const { data: detail } = useProduct(chosen?.id ?? null)
  const move = useMove()
  const [from, setFrom] = useState('')
  const [form, setForm] = useState({ to: '', quantity: '', price: '', partner: '', document_no: '', department: '', note: '' })
  const [employee, setEmployee] = useState<{ id: number | null; name: string | null }>({ id: null, name: null })
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }))
  // Bitta ombor bo'lsa — tanlash shart emas
  const warehouse = from || (warehouses.length === 1 ? String(warehouses[0].id) : '')
  const quantity = parseQuantity(form.quantity)
  const price = form.price.trim() ? parseQuantity(form.price) : null
  const available = detail && detail.id === chosen?.id && warehouse ? (detail.balances.find((b) => b.warehouse.id === Number(warehouse))?.quantity ?? '0') : null
  const valid = chosen && warehouse && quantity !== null && (kind === 'adjust' || Number(quantity) > 0) && (kind !== 'transfer' || (form.to && form.to !== warehouse)) && (!form.price.trim() || price !== null)

  const submit = async () => {
    if (!chosen || quantity === null) return
    const done = await attempt(
      () =>
        move.mutateAsync({
          kind,
          product_id: chosen.id,
          warehouse_id: Number(warehouse),
          to_warehouse_id: kind === 'transfer' ? Number(form.to) : null,
          quantity,
          price: kind === 'in' ? price : null,
          partner: form.partner || null,
          document_no: form.document_no || null,
          employee_id: kind === 'out' ? employee.id : null,
          department_id: kind === 'out' ? Number(form.department) || null : null,
          note: form.note || null,
        }),
      t('warehouse.moved'),
    )
    if (done) onClose()
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t(`warehouse.kinds.${kind}`)}
      description={kind === 'adjust' ? t('warehouse.adjust_hint') : undefined}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={move.isPending} disabled={!valid} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('warehouse.product')} required>
          {chosen ? (
            <div className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-sm">
              <span className="min-w-0 truncate font-medium">{chosen.name} <span className="font-mono text-xs text-slate-500">{chosen.sku}</span></span>
              {!product && <button type="button" className="shrink-0 text-brand-700 hover:underline" onClick={() => setChosen(null)}>{t('warehouse.change')}</button>}
            </div>
          ) : (
            <ProductSearch onChoose={setChosen} />
          )}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={kind === 'transfer' ? t('warehouse.from') : t('warehouse.warehouse')} hint={available !== null ? t('warehouse.available', { quantity: formatQuantity(available), unit: chosen?.unit }) : undefined} required>
            <Select value={warehouse} onChange={(e) => setFrom(e.target.value)}>
              <option value="">{t('common.not_selected')}</option>
              {warehouses.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
            </Select>
          </Field>
          {kind === 'transfer' && (
            <Field label={t('warehouse.to')} required>
              <Select value={form.to} onChange={(e) => set({ to: e.target.value })}>
                <option value="">{t('common.not_selected')}</option>
                {warehouses.filter((w) => String(w.id) !== warehouse).map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
              </Select>
            </Field>
          )}
          <Field label={`${kind === 'adjust' ? t('warehouse.actual') : t('warehouse.quantity')}${chosen ? `, ${chosen.unit}` : ''}`} error={form.quantity && quantity === null ? t('warehouse.bad_number') : undefined} required>
            <Input inputMode="decimal" value={form.quantity} onChange={(e) => set({ quantity: e.target.value })} />
          </Field>
          {kind === 'in' && <Field label={t('warehouse.unit_price')} error={form.price.trim() && price === null ? t('warehouse.bad_number') : undefined}><Input inputMode="decimal" value={form.price} onChange={(e) => set({ price: e.target.value })} /></Field>}
        </div>
        {kind === 'out' && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('warehouse.employee')}><EmployeePicker value={employee.id} label={employee.name} onChange={(id, name) => setEmployee({ id, name })} /></Field>
            <Field label={t('warehouse.department')}><DepartmentSelect value={form.department} onChange={(e) => set({ department: e.target.value })} /></Field>
          </div>
        )}
        {kind !== 'adjust' && (
          <div className="grid gap-4 sm:grid-cols-2">
            {kind === 'in' && <Field label={t('warehouse.supplier')}><Input value={form.partner} onChange={(e) => set({ partner: e.target.value })} maxLength={255} /></Field>}
            <Field label={t('warehouse.document_no')}><Input value={form.document_no} onChange={(e) => set({ document_no: e.target.value })} maxLength={64} /></Field>
          </div>
        )}
        <Field label={t('warehouse.note')}><Textarea rows={2} value={form.note} onChange={(e) => set({ note: e.target.value })} maxLength={2000} /></Field>
      </div>
    </Modal>
  )
}

function ProductSearch({ onChoose }: { onChoose: (p: Chosen) => void }) {
  const { t } = useTranslation()
  const [q, setQ] = useState('')
  const { data } = useProducts({ q, page_size: 8 })
  return (
    <div className="space-y-2">
      <SearchBox onChange={setQ} placeholder={t('warehouse.search')} />
      <ul className="max-h-48 divide-y divide-slate-100 overflow-y-auto rounded-lg border border-slate-200">
        {data?.items.map((p) => (
          <li key={p.id}>
            <button type="button" onClick={() => onChoose(p)} className="flex w-full justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-slate-50">
              <span className="min-w-0 truncate">{p.name}</span>
              <span className="shrink-0 text-xs text-slate-500">{formatQuantity(p.quantity)} {p.unit}</span>
            </button>
          </li>
        ))}
        {data && !data.items.length && <li className="px-3 py-2 text-sm text-slate-500">{t('common.nothing_found')}</li>}
      </ul>
    </div>
  )
}
