import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useDeleteProduct, useSaveProduct } from '@/api/modules'
import { Button, Checkbox, confirm, Field, Input, Modal, Textarea } from '@/components/ui'
import { parseQuantity } from '@/features/warehouse/meta'
import { attempt } from '@/lib/attempt'
import type { Product, WarehouseSummary } from '@/types/modules'

export function ProductEditor({ item, summary, onClose, onDeleted }: { item?: Product; summary?: WarehouseSummary; onClose: () => void; onDeleted: () => void }) {
  const { t } = useTranslation()
  const save = useSaveProduct()
  const remove = useDeleteProduct()
  const [form, setForm] = useState({
    name: item?.name ?? '',
    sku: item?.sku ?? '',
    category: item?.category ?? '',
    unit: item?.unit ?? 'dona',
    price: item?.price ? String(Number(item.price)) : '',
    min: item?.min_quantity ? String(Number(item.min_quantity)) : '',
    notes: item?.notes ?? '',
    active: item?.is_active ?? true,
  })
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }))
  const badPrice = !!form.price.trim() && parseQuantity(form.price) === null
  const badMin = !!form.min.trim() && parseQuantity(form.min) === null

  const submit = async () => {
    const data = {
      name: form.name,
      sku: form.sku || null,
      category: form.category || null,
      unit: form.unit,
      price: parseQuantity(form.price),
      min_quantity: parseQuantity(form.min),
      notes: form.notes || null,
      is_active: form.active,
    }
    if (await attempt(() => save.mutateAsync({ id: item?.id, data }), t('common.saved'))) onClose()
  }
  const onDelete = async () => {
    if (!item || !(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name: item.name }), confirmText: t('common.delete'), danger: true }))) return
    if (await attempt(() => remove.mutateAsync(item.id), t('common.deleted'))) {
      onDeleted()
      onClose()
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={item ? t('warehouse.edit') : t('warehouse.add')}
      footer={
        <>
          {item && <Button variant="ghost" className="mr-auto hover:text-red-600" icon={<Trash2 className="size-4" />} onClick={onDelete}>{t('common.delete')}</Button>}
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!form.name.trim() || !form.unit.trim() || badPrice || badMin} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Field className="sm:col-span-2" label={t('common.name')} required><Input value={form.name} onChange={(e) => set({ name: e.target.value })} maxLength={255} autoFocus /></Field>
        <Field label={t('warehouse.sku')} hint={t('warehouse.sku_hint')}><Input value={form.sku} onChange={(e) => set({ sku: e.target.value })} maxLength={64} /></Field>
        <Field label={t('warehouse.category')}>
          <Input value={form.category} onChange={(e) => set({ category: e.target.value })} maxLength={100} list="wh-categories" />
          <datalist id="wh-categories">{summary?.categories.map((c) => <option key={c} value={c} />)}</datalist>
        </Field>
        <Field label={t('warehouse.unit')} required>
          <Input value={form.unit} onChange={(e) => set({ unit: e.target.value })} maxLength={16} list="wh-units" />
          <datalist id="wh-units">{summary?.units.map((u) => <option key={u} value={u} />)}</datalist>
        </Field>
        <Field label={t('warehouse.unit_price')} error={badPrice ? t('warehouse.bad_number') : undefined}><Input inputMode="decimal" value={form.price} onChange={(e) => set({ price: e.target.value })} /></Field>
        <Field label={t('warehouse.min_quantity')} hint={t('warehouse.min_hint')} error={badMin ? t('warehouse.bad_number') : undefined}><Input inputMode="decimal" value={form.min} onChange={(e) => set({ min: e.target.value })} /></Field>
        <div className="flex items-center"><Checkbox label={t('common.active')} checked={form.active} onChange={(e) => set({ active: e.target.checked })} /></div>
        <Field className="sm:col-span-2" label={t('warehouse.note')}><Textarea rows={2} value={form.notes} onChange={(e) => set({ notes: e.target.value })} maxLength={5000} /></Field>
      </div>
    </Modal>
  )
}
