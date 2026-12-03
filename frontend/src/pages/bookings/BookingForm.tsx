import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useCreateBooking } from '@/api/resources'
import { Button, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import type { BookingResource } from '@/types/api'

import { addMinutes, toLocalInput } from './meta'

export interface BookingDraft {
  resourceId: number
  start: Date
}

/** Yangi bron. Vaqt band bo'lsa server 409 qaytaradi — kim band qilgani xabarda ko'rinadi. */
export function BookingForm({ resources, draft, onClose }: { resources: BookingResource[]; draft: BookingDraft; onClose: () => void }) {
  const { t } = useTranslation()
  const create = useCreateBooking()
  const [resourceId, setResourceId] = useState(String(draft.resourceId))
  const [title, setTitle] = useState('')
  const [note, setNote] = useState('')
  const [start, setStart] = useState(toLocalInput(draft.start))
  const [end, setEnd] = useState(toLocalInput(addMinutes(draft.start, 60)))

  const invalid = !title.trim() || !start || !end || new Date(end) <= new Date(start)

  const changeStart = (value: string) => {
    // Davomiylik saqlanadi: boshlanishi surilsa, tugashi ham suriladi
    const duration = new Date(end).getTime() - new Date(start).getTime()
    setStart(value)
    if (value && duration > 0) setEnd(toLocalInput(new Date(new Date(value).getTime() + duration)))
  }

  const submit = async () => {
    try {
      await create.mutateAsync({
        resource_id: Number(resourceId),
        title: title.trim(),
        note: note.trim() || null,
        start_at: new Date(start).toISOString(),
        end_at: new Date(end).toISOString(),
      })
      toast.success(t('bookings.created'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={t('bookings.new')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={create.isPending} disabled={invalid} onClick={submit}>{t('bookings.book')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('bookings.resource')} required>
          <Select value={resourceId} onChange={(e) => setResourceId(e.target.value)}>
            {resources.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </Select>
        </Field>
        <Field label={t('bookings.purpose')} required>
          <Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} autoFocus placeholder={t('bookings.purpose_placeholder')} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('bookings.start')} required>
            <Input type="datetime-local" step={900} value={start} onChange={(e) => changeStart(e.target.value)} />
          </Field>
          <Field label={t('bookings.end')} required error={start && end && new Date(end) <= new Date(start) ? t('bookings.end_before_start') : undefined}>
            <Input type="datetime-local" step={900} value={end} min={start} onChange={(e) => setEnd(e.target.value)} />
          </Field>
        </div>
        <Field label={t('bookings.note')}>
          <Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
        </Field>
      </div>
    </Modal>
  )
}
