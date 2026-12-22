import { Pencil, Plus, Trash2, Warehouse as WarehouseIcon } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useDeleteWarehouse, useSaveWarehouse, useWarehouses } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, Checkbox, confirm, Field, Input, Modal } from '@/components/ui'
import { attempt } from '@/lib/attempt'
import type { Warehouse } from '@/types/modules'

export function WarehousesTab() {
  const { t } = useTranslation()
  const query = useWarehouses()
  const remove = useDeleteWarehouse()
  const [editing, setEditing] = useState<{ item?: Warehouse } | null>(null)
  const onDelete = async (w: Warehouse) => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name: w.name }), confirmText: t('common.delete'), danger: true }))) return
    await attempt(() => remove.mutateAsync(w.id), t('common.deleted'))
  }
  return (
    <>
      <Button className="mb-4" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('warehouse.add_warehouse')}</Button>
      <QueryState query={query} empty={!query.data?.length && t('warehouse.warehouses_empty')} icon={<WarehouseIcon className="size-6" />}>
        <Card>
          <ul className="divide-y divide-slate-100">
            {query.data?.map((w) => (
              <li key={w.id} className="flex items-center gap-3 px-5 py-3">
                <div className="min-w-0 flex-1"><p className="text-sm font-medium text-slate-900">{w.name}</p><p className="text-xs text-slate-500">{w.address}</p></div>
                {!w.is_active && <Badge>{t('common.inactive')}</Badge>}
                <Button variant="ghost" size="icon" aria-label={t('common.edit')} onClick={() => setEditing({ item: w })}><Pencil className="size-4" /></Button>
                <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('common.delete')} onClick={() => onDelete(w)}><Trash2 className="size-4" /></Button>
              </li>
            ))}
          </ul>
        </Card>
      </QueryState>
      {editing && <Editor item={editing.item} onClose={() => setEditing(null)} />}
    </>
  )
}

function Editor({ item, onClose }: { item?: Warehouse; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveWarehouse()
  const [name, setName] = useState(item?.name ?? '')
  const [address, setAddress] = useState(item?.address ?? '')
  const [active, setActive] = useState(item?.is_active ?? true)
  const submit = async () => {
    if (await attempt(() => save.mutateAsync({ id: item?.id, data: { name, address: address || null, is_active: active } }), t('common.saved'))) onClose()
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={item ? t('warehouse.edit_warehouse') : t('warehouse.add_warehouse')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!name.trim()} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('common.name')} required><Input value={name} onChange={(e) => setName(e.target.value)} maxLength={255} autoFocus /></Field>
        <Field label={t('common.address')}><Input value={address} onChange={(e) => setAddress(e.target.value)} maxLength={255} /></Field>
        <Checkbox label={t('common.active')} checked={active} onChange={(e) => setActive(e.target.checked)} />
      </div>
    </Modal>
  )
}
