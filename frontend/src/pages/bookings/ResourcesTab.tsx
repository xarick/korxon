import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useBookingResources, useDeleteBookingResource, useSaveBookingResource } from '@/api/resources'
import { Badge, Button, Card, Checkbox, confirm, Field, Input, Modal, Select, Spinner, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import type { BookingResource, ResourceKind } from '@/types/api'

import { KIND_ICON, RESOURCE_KINDS } from './meta'

/** Bron qilinadigan resurslar ro'yxati (`bookings.manage`). */
export function ResourcesTab() {
  const { t } = useTranslation()
  const { data = [], isLoading } = useBookingResources(true)
  const remove = useDeleteBookingResource()
  const [editing, setEditing] = useState<BookingResource | 'new' | null>(null)

  const del = async (r: BookingResource) => {
    if (!(await confirm({ title: t('bookings.delete_resource'), message: r.name, danger: true }))) return
    try {
      await remove.mutateAsync(r.id)
      toast.success(t('common.deleted'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Card>
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
        <p className="text-sm text-slate-500">{t('bookings.resources_hint')}</p>
        <Button size="sm" icon={<Plus className="size-4" />} onClick={() => setEditing('new')}>{t('bookings.add_resource')}</Button>
      </div>
      {isLoading ? (
        <div className="flex justify-center py-10"><Spinner /></div>
      ) : (
        <ul className="divide-y divide-slate-100">
          {data.map((r) => {
            const Icon = KIND_ICON[r.kind]
            return (
              <li key={r.id} className="flex items-center gap-4 px-5 py-3">
                <Icon className="size-5 shrink-0 text-slate-400" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 font-medium text-slate-900">
                    {r.name}
                    {!r.is_active && <Badge>{t('bookings.inactive')}</Badge>}
                  </div>
                  <div className="truncate text-sm text-slate-500">
                    {[t(`bookings.kinds.${r.kind}`), r.location, r.capacity && t('bookings.seats', { count: r.capacity })].filter(Boolean).join(' · ')}
                  </div>
                </div>
                <Button variant="ghost" size="sm" icon={<Pencil className="size-4" />} onClick={() => setEditing(r)} aria-label={t('common.edit')} />
                <Button variant="ghost" size="sm" className="text-red-600" icon={<Trash2 className="size-4" />} onClick={() => del(r)} aria-label={t('common.delete')} />
              </li>
            )
          })}
          {!data.length && <li className="px-5 py-8 text-center text-sm text-slate-500">{t('bookings.no_resources')}</li>}
        </ul>
      )}
      {editing && <ResourceForm item={editing === 'new' ? undefined : editing} onClose={() => setEditing(null)} />}
    </Card>
  )
}

function ResourceForm({ item, onClose }: { item?: BookingResource; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveBookingResource()
  const [name, setName] = useState(item?.name ?? '')
  const [kind, setKind] = useState<ResourceKind>(item?.kind ?? 'room')
  const [location, setLocation] = useState(item?.location ?? '')
  const [capacity, setCapacity] = useState(item?.capacity ? String(item.capacity) : '')
  const [description, setDescription] = useState(item?.description ?? '')
  const [active, setActive] = useState(item?.is_active ?? true)

  const submit = async () => {
    try {
      await save.mutateAsync({
        id: item?.id,
        data: {
          name: name.trim(),
          kind,
          location: location.trim() || null,
          capacity: capacity ? Number(capacity) : null,
          description: description.trim() || null,
          is_active: active,
        },
      })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={item ? t('bookings.edit_resource') : t('bookings.add_resource')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!name.trim()} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('bookings.resource_name')} required>
          <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={255} autoFocus placeholder={t('bookings.resource_placeholder')} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('bookings.kind')}>
            <Select value={kind} onChange={(e) => setKind(e.target.value as ResourceKind)}>
              {RESOURCE_KINDS.map((k) => <option key={k} value={k}>{t(`bookings.kinds.${k}`)}</option>)}
            </Select>
          </Field>
          <Field label={t('bookings.capacity')}>
            <Input type="number" min="1" value={capacity} onChange={(e) => setCapacity(e.target.value)} />
          </Field>
        </div>
        <Field label={t('bookings.location')}>
          <Input value={location} onChange={(e) => setLocation(e.target.value)} maxLength={255} />
        </Field>
        <Field label={t('bookings.description')}>
          <Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
        </Field>
        <Checkbox label={t('bookings.active_hint')} checked={active} onChange={(e) => setActive(e.target.checked)} />
      </div>
    </Modal>
  )
}
