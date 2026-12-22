import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'

import { useCreateTicket, useHelpdeskCategories } from '@/api/modules'
import { useMyAssets } from '@/api/resources'
import { Button, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { TICKET_PRIORITIES } from '@/features/helpdesk/meta'
import { useModules } from '@/features/modules/modules'
import { api, errorMessage } from '@/lib/api'
import { attempt } from '@/lib/attempt'
import { localized } from '@/lib/utils'
import type { Asset } from '@/types/api'
import type { TicketPriority } from '@/types/modules'

export function CreateTicketModal({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const enabled = useModules()
  const { data: categories = [], isLoading } = useHelpdeskCategories()
  const create = useCreateTicket()
  const files = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [form, setForm] = useState({ category: '', title: '', description: '', location: '', priority: 'normal' as TicketPriority, asset: '' })
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }))

  const submit = async () => {
    setBusy(true)
    const done = await attempt(
      () =>
        create.mutateAsync({
          category_id: Number(form.category),
          title: form.title,
          description: form.description || null,
          location: form.location || null,
          priority: form.priority,
          asset_id: Number(form.asset) || null,
        }),
      t('helpdesk.created'),
    )
    if (done) {
      // Murojaat yaratildi: fayl yuklanmasa ham sahifasi ochiladi, u yerda qayta yuklash mumkin
      for (const file of Array.from(files.current?.files ?? [])) {
        const body = new FormData()
        body.append('owner_type', 'ticket')
        body.append('owner_id', String(done.data.id))
        body.append('file', file)
        try {
          await api.post('/attachments', body)
        } catch (e) {
          toast.error(`${file.name}: ${errorMessage(e)}`)
        }
      }
      navigate(`/helpdesk/${done.data.id}`)
    }
    setBusy(false)
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t('helpdesk.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={busy} disabled={!form.category || !form.title.trim()} onClick={submit}>{t('helpdesk.send')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('helpdesk.category')} hint={!isLoading && !categories.length ? t('helpdesk.no_categories') : undefined} required>
            <Select value={form.category} onChange={(e) => set({ category: e.target.value })}>
              <option value="">{t('common.not_selected')}</option>
              {categories.map((c) => <option key={c.id} value={c.id}>{localized(c.name_uz, c.name_ru)}</option>)}
            </Select>
          </Field>
          <Field label={t('helpdesk.priority_label')}>
            <Select value={form.priority} onChange={(e) => set({ priority: e.target.value as TicketPriority })}>
              {TICKET_PRIORITIES.map((p) => <option key={p} value={p}>{t(`helpdesk.priority.${p}`)}</option>)}
            </Select>
          </Field>
        </div>
        <Field label={t('helpdesk.field_title')} required><Input value={form.title} onChange={(e) => set({ title: e.target.value })} maxLength={255} placeholder={t('helpdesk.title_placeholder')} /></Field>
        <Field label={t('common.description')}><Textarea rows={5} value={form.description} onChange={(e) => set({ description: e.target.value })} maxLength={10000} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('helpdesk.location')}><Input value={form.location} onChange={(e) => set({ location: e.target.value })} maxLength={255} placeholder={t('helpdesk.location_placeholder')} /></Field>
          {enabled('assets') && <AssetField value={form.asset} onChange={(asset) => set({ asset })} />}
        </div>
        <Field label={t('helpdesk.files')}>
          <input ref={files} type="file" multiple className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-medium" />
        </Field>
      </div>
    </Modal>
  )
}

/** Menga berilgan jihozlardan biri haqida bo'lsa. */
function AssetField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const { t } = useTranslation()
  const { data = [] } = useMyAssets()
  if (!data.length) return null
  return (
    <Field label={t('helpdesk.asset')}>
      <Select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{t('common.not_selected')}</option>
        {data.map((a: Asset) => <option key={a.id} value={a.id}>{a.name} ({a.inventory_number})</option>)}
      </Select>
    </Field>
  )
}
