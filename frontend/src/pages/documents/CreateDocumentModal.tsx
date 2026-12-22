import { X } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useCreateDocuments, useDocumentTemplates, useDocumentVariables } from '@/api/modules'
import { Button, Checkbox, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { audiencePayload, EMPTY_AUDIENCE } from '@/features/audience/audience'
import { AudiencePicker } from '@/features/audience/AudiencePicker'
import { DOCUMENT_KINDS } from '@/features/documents/meta'
import { EmployeePicker } from '@/features/employees/selects'
import { attempt } from '@/lib/attempt'
import { formatDate, localDay } from '@/lib/utils'
import type { DocumentKind } from '@/types/modules'

/** «sana» so'zi bor maydon (masalan, `sana_dan`) — kalendar bilan tanlanadi, hujjatga 31.12.2026 ko'rinishida tushadi. */
const isDate = (field: string) => field.split('_').some((part) => part.startsWith('sana'))

export function CreateDocumentModal({ onClose, onCreated }: { onClose: () => void; onCreated: (ids: number[]) => void }) {
  const { t } = useTranslation()
  const { data: templates = [] } = useDocumentTemplates()
  const { data: variables = [] } = useDocumentVariables()
  const create = useCreateDocuments()
  const [templateId, setTemplateId] = useState('')
  const [kind, setKind] = useState<DocumentKind>('policy')
  const [title, setTitle] = useState('')
  const [date, setDate] = useState(localDay())
  const [body, setBody] = useState('')
  const [employees, setEmployees] = useState<{ id: number; name: string }[]>([])
  const [values, setValues] = useState<Record<string, string>>({})
  const [requiresAck, setRequiresAck] = useState(true)
  const [share, setShare] = useState(false)
  const [audience, setAudience] = useState(EMPTY_AUDIENCE)

  const template = templates.find((x) => x.id === Number(templateId))
  const needsEmployee =
    !!template && !template.file_name && variables.some((v) => v.employee && new RegExp(`\\{\\{\\s*${v.key}\\s*\\}\\}`, 'i').test(template.body ?? ''))

  const choose = (id: string) => {
    setTemplateId(id)
    const next = templates.find((x) => x.id === Number(id))
    if (!next) return
    setRequiresAck(next.requires_ack)
    // Bir nechta xodim tanlansa ham sarlavhalar farqlansin
    setTitle(`${next.name}${next.kind === 'policy' || next.kind === 'other' ? '' : ' — {{xodim}}'}`)
  }

  const submit = async () => {
    const done = await attempt(
      () =>
        create.mutateAsync({
          template_id: template?.id ?? null,
          kind,
          title,
          doc_date: date,
          body: template ? null : body,
          employee_ids: employees.map((e) => e.id),
          values: Object.fromEntries(Object.entries(values).map(([k, v]) => [k, isDate(k) ? formatDate(v) : v])),
          requires_ack: requiresAck,
          audience: share ? audiencePayload(audience) : { all: false, departments: [], roles: [], groups: [], users: [] },
        }),
      t('documents.created'),
    )
    if (done) onCreated(done.data)
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={t('documents.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={create.isPending} disabled={!title.trim() || (!template && !body.trim()) || (needsEmployee && !employees.length)} onClick={submit}>
            {employees.length > 1 ? t('documents.create_bulk', { count: employees.length }) : t('documents.create_draft')}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('documents.template')}>
            <Select value={templateId} onChange={(e) => choose(e.target.value)}>
              <option value="">{t('documents.no_template')}</option>
              {templates.filter((x) => x.is_active).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
            </Select>
          </Field>
          {template ? (
            <Field label={t('documents.date')} required><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
          ) : (
            <Field label={t('documents.kind')}>
              <Select value={kind} onChange={(e) => setKind(e.target.value as DocumentKind)}>
                {DOCUMENT_KINDS.map((k) => <option key={k} value={k}>{t(`documents.kinds.${k}`)}</option>)}
              </Select>
            </Field>
          )}
        </div>
        <Field label={t('documents.name')} required>
          <Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} />
        </Field>
        {!template && (
          <>
            <Field label={t('documents.date')} required className="sm:w-1/2"><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
            <Field label={t('documents.text')} hint={t('documents.markup_hint')} required>
              <Textarea rows={9} value={body} onChange={(e) => setBody(e.target.value)} className="font-mono text-[13px]" />
            </Field>
          </>
        )}
        <Field label={t('documents.employees')} hint={t('documents.employees_hint')} required={needsEmployee}>
          <div className="space-y-2">
            {employees.length > 0 && (
              <ul className="flex flex-wrap gap-1.5">
                {employees.map((e) => (
                  <li key={e.id} className="inline-flex items-center gap-1 rounded-full bg-slate-100 py-1 pr-1.5 pl-3 text-sm text-slate-700">
                    {e.name}
                    <button type="button" aria-label={t('common.delete')} onClick={() => setEmployees(employees.filter((x) => x.id !== e.id))} className="rounded-full p-0.5 hover:bg-slate-200">
                      <X className="size-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <EmployeePicker
              key={employees.length}
              value={null}
              onChange={(id, name) => {
                if (id && !employees.some((e) => e.id === id)) setEmployees([...employees, { id, name: name ?? '' }])
              }}
            />
          </div>
        </Field>
        {!!template?.fields.length && (
          <div className="grid gap-4 rounded-lg border border-slate-200 bg-slate-50/50 p-4 sm:grid-cols-2">
            {template.fields.map((field) => (
              <Field key={field} label={field.replaceAll('_', ' ')}>
                <Input type={isDate(field) ? 'date' : 'text'} value={values[field] ?? ''} onChange={(e) => setValues({ ...values, [field]: e.target.value })} />
              </Field>
            ))}
          </div>
        )}
        <Checkbox label={t('documents.requires_ack')} checked={requiresAck} onChange={(e) => setRequiresAck(e.target.checked)} />
        <div className="space-y-3">
          <Checkbox label={t('documents.share')} checked={share} onChange={(e) => setShare(e.target.checked)} />
          {share && <AudiencePicker value={audience} onChange={setAudience} />}
        </div>
        <p className="text-xs text-slate-500">{t('documents.draft_hint')}</p>
      </div>
    </Modal>
  )
}
