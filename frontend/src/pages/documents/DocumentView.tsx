import { AlertTriangle, Ban, CheckCircle2, Download, Pencil, Send, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'

import { useDeleteDocument, useDocument, useDocumentAction, useUpdateDocument } from '@/api/modules'
import { BackLink } from '@/components/content/BackLink'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, CardHeader, Checkbox, confirm, Field, InfoItem, Input, Modal, PageHeader, Textarea } from '@/components/ui'
import { Attachments } from '@/features/attachments/Attachments'
import { audienceFrom, audiencePayload, useAudienceSummary } from '@/features/audience/audience'
import { AudiencePicker } from '@/features/audience/AudiencePicker'
import { DocumentText } from '@/features/documents/DocumentText'
import { DOCUMENT_TONE } from '@/features/documents/meta'
import { downloadFile } from '@/lib/api'
import { attempt } from '@/lib/attempt'
import { formatDate, formatDateTime } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { DocumentDetail } from '@/types/modules'

export function DocumentView({ id, back }: { id: number; back: string }) {
  const { t } = useTranslation()
  const query = useDocument(id)
  return (
    <>
      <BackLink to={back} label={t('documents.title')} />
      <QueryState query={query}>{query.data && <Body key={query.data.id} doc={query.data} back={back} />}</QueryState>
    </>
  )
}

function Body({ doc, back }: { doc: DocumentDetail; back: string }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const manager = useCan()('documents.manage')
  const summary = useAudienceSummary()
  const action = useDocumentAction()
  const remove = useDeleteDocument()
  const [modal, setModal] = useState<'edit' | 'issue' | 'cancel' | null>(null)
  const draft = doc.status === 'draft'
  const needsAck = doc.is_recipient && doc.requires_ack && doc.status === 'issued' && !doc.acknowledged_at
  const download = (format: 'docx' | 'pdf') => attempt(() => downloadFile(`/documents/${doc.id}/file`, { format }))

  const onDelete = async () => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name: doc.title }), confirmText: t('common.delete'), danger: true }))) return
    if (await attempt(() => remove.mutateAsync(doc.id), t('common.deleted'))) navigate(back, { replace: true })
  }

  return (
    <>
      <PageHeader
        title={doc.title}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <Badge tone={DOCUMENT_TONE[doc.status]}>{t(`documents.status.${doc.status}`)}</Badge>
            {t(`documents.kinds.${doc.kind}`)}{doc.number && ` № ${doc.number}`} · {formatDate(doc.doc_date)}
          </span>
        }
        actions={
          <>
            <Button variant="secondary" size="sm" icon={<Download className="size-4" />} onClick={() => download('docx')}>Word</Button>
            {doc.has_pdf && <Button variant="secondary" size="sm" icon={<Download className="size-4" />} onClick={() => download('pdf')}>PDF</Button>}
            {manager && draft && (
              <>
                <Button variant="secondary" size="sm" icon={<Pencil className="size-4" />} onClick={() => setModal('edit')}>{t('common.edit')}</Button>
                <Button variant="ghost" size="sm" className="hover:text-red-600" icon={<Trash2 className="size-4" />} onClick={onDelete}>{t('common.delete')}</Button>
                <Button size="sm" icon={<Send className="size-4" />} onClick={() => setModal('issue')}>{t('documents.issue')}</Button>
              </>
            )}
            {manager && doc.status === 'issued' && (
              <Button variant="ghost" size="sm" className="hover:text-red-600" icon={<Ban className="size-4" />} onClick={() => setModal('cancel')}>{t('documents.cancel')}</Button>
            )}
          </>
        }
      />

      {doc.status === 'cancelled' && (
        <div className="mb-4 rounded-lg bg-slate-100 px-4 py-3 text-sm text-slate-700">{t('documents.cancelled_note', { reason: doc.cancel_reason })}</div>
      )}
      {manager && draft && doc.unfilled.length > 0 && (
        <div className="mb-4 flex gap-2 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
          {t('documents.unfilled', { names: doc.unfilled.join(', ') })}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-4 lg:col-span-2">
          <Card className="px-6 py-8 sm:px-12">
            {!doc.has_pdf && <p className="mb-4 text-xs text-slate-500">{t('documents.word_note')}</p>}
            <DocumentText text={doc.text} />
          </Card>
          {needsAck && (
            <Card className="flex flex-wrap items-center justify-between gap-3 border-brand-200 bg-brand-50/50 p-5">
              <p className="text-sm text-slate-700">{t('documents.ack_prompt')}</p>
              <Button icon={<CheckCircle2 className="size-4" />} loading={action.isPending} onClick={() => attempt(() => action.mutateAsync({ id: doc.id, action: 'acknowledge' }), t('documents.ack_done'))}>
                {t('documents.acknowledge')}
              </Button>
            </Card>
          )}
          {doc.acknowledged_at && (
            <p className="flex items-center gap-2 text-sm text-emerald-700">
              <CheckCircle2 className="size-4" /> {t('documents.acked_at', { date: formatDateTime(doc.acknowledged_at) })}
            </p>
          )}
        </div>

        <div className="space-y-6">
          <Card>
            <dl className="space-y-4 px-5 py-4">
              {doc.employee && (
                <InfoItem label={t('documents.employee')} value={<Link className="text-brand-700 hover:underline" to={`/employees/${doc.employee.id}`}>{doc.employee.full_name}</Link>} />
              )}
              {doc.created_by && <InfoItem label={t('documents.created_by')} value={doc.created_by.full_name} />}
              {doc.issued_at && <InfoItem label={t('documents.issued_at')} value={formatDateTime(doc.issued_at)} />}
              {manager && doc.audience && (doc.audience.all || summary(doc.audience)) && <InfoItem label={t('audience.title')} value={summary(doc.audience)} />}
              <InfoItem label={t('documents.requires_ack')} value={doc.requires_ack ? t('common.yes') : t('common.no')} />
            </dl>
            <Attachments owner="document" ownerId={doc.id} className="border-t border-slate-100 px-5 py-4" />
          </Card>
          {manager && doc.recipients.length > 0 && (
            <Card>
              <CardHeader
                title={doc.requires_ack ? t('documents.ack_count', { done: doc.acknowledged_count, total: doc.recipients_count }) : t('documents.recipients')}
                actions={
                  doc.requires_ack && (
                    <Button variant="ghost" size="sm" icon={<Download className="size-4" />} onClick={() => attempt(() => downloadFile(`/documents/${doc.id}/ack-sheet`))}>
                      {t('documents.ack_sheet')}
                    </Button>
                  )
                }
              />
              <ul className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
                {doc.recipients.map((r) => (
                  <li key={r.user.id} className="flex items-center justify-between gap-3 px-5 py-2.5 text-sm">
                    <span className="min-w-0 truncate text-slate-800">{r.user.full_name}</span>
                    {doc.requires_ack && (
                      <span className={r.acknowledged_at ? 'shrink-0 text-xs text-emerald-700' : 'shrink-0 text-xs text-slate-400'}>
                        {r.acknowledged_at ? formatDateTime(r.acknowledged_at) : t('documents.not_acked')}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </div>

      {modal === 'edit' && <EditModal doc={doc} onClose={() => setModal(null)} />}
      {modal === 'issue' && (
        <PromptModal
          title={t('documents.issue')}
          label={t('documents.number')}
          hint={t('documents.number_hint')}
          confirmText={t('documents.issue')}
          loading={action.isPending}
          onClose={() => setModal(null)}
          onSubmit={async (number) => {
            if (await attempt(() => action.mutateAsync({ id: doc.id, action: 'issue', data: { number: number || null } }), t('documents.issued_done'))) setModal(null)
          }}
        />
      )}
      {modal === 'cancel' && (
        <PromptModal
          title={t('documents.cancel')}
          label={t('documents.cancel_reason')}
          confirmText={t('documents.cancel')}
          required
          loading={action.isPending}
          onClose={() => setModal(null)}
          onSubmit={async (reason) => {
            if (await attempt(() => action.mutateAsync({ id: doc.id, action: 'cancel', data: { reason } }), t('common.saved'))) setModal(null)
          }}
        />
      )}
    </>
  )
}

function PromptModal({ title, label, hint, confirmText, required, loading, onClose, onSubmit }: { title: string; label: string; hint?: string; confirmText: string; required?: boolean; loading: boolean; onClose: () => void; onSubmit: (value: string) => void }) {
  const { t } = useTranslation()
  const [value, setValue] = useState('')
  return (
    <Modal
      open
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>
          <Button variant={required ? 'danger' : 'primary'} loading={loading} disabled={required && !value.trim()} onClick={() => onSubmit(value.trim())}>{confirmText}</Button>
        </>
      }
    >
      <Field label={label} hint={hint} required={required}>
        {required ? <Textarea value={value} onChange={(e) => setValue(e.target.value)} autoFocus /> : <Input value={value} onChange={(e) => setValue(e.target.value)} maxLength={64} autoFocus />}
      </Field>
    </Modal>
  )
}

function EditModal({ doc, onClose }: { doc: DocumentDetail; onClose: () => void }) {
  const { t } = useTranslation()
  const update = useUpdateDocument()
  const [title, setTitle] = useState(doc.title)
  const [date, setDate] = useState(doc.doc_date)
  const [body, setBody] = useState(doc.body ?? '')
  const [requiresAck, setRequiresAck] = useState(doc.requires_ack)
  const [audience, setAudience] = useState(audienceFrom(doc.audience))

  const submit = async () => {
    const data = { title, doc_date: date, requires_ack: requiresAck, audience: audiencePayload(audience), ...(doc.body !== null && { body }) }
    if (await attempt(() => update.mutateAsync({ id: doc.id, data }), t('common.saved'))) onClose()
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={t('documents.edit')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={update.isPending} disabled={!title.trim() || !date || (doc.body !== null && !body.trim())} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-[1fr_12rem]">
          <Field label={t('documents.name')} required><Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} /></Field>
          <Field label={t('documents.date')} required><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
        </div>
        {doc.body !== null && (
          <Field label={t('documents.text')} hint={t('documents.markup_hint')} required>
            <Textarea rows={16} value={body} onChange={(e) => setBody(e.target.value)} className="font-mono text-[13px]" />
          </Field>
        )}
        <Checkbox label={t('documents.requires_ack')} checked={requiresAck} onChange={(e) => setRequiresAck(e.target.checked)} />
        <Field label={t('documents.share')}><AudiencePicker value={audience} onChange={setAudience} /></Field>
      </div>
    </Modal>
  )
}
