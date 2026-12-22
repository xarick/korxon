import { FileText, Pencil, Plus, Trash2, Upload, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

import {
  useAddDefaultDocumentTemplates,
  useDeleteDocumentTemplate,
  useDocumentTemplates,
  useDocumentVariables,
  useSaveDocumentTemplate,
  useTemplateFile,
} from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, Checkbox, confirm, Field, Input, Modal, Select, Tabs, Textarea } from '@/components/ui'
import { DOCUMENT_KINDS } from '@/features/documents/meta'
import { DocumentText } from '@/features/documents/DocumentText'
import { attempt } from '@/lib/attempt'
import type { DocumentKind, DocumentTemplate } from '@/types/modules'

export function TemplatesTab() {
  const { t } = useTranslation()
  const query = useDocumentTemplates()
  const remove = useDeleteDocumentTemplate()
  const defaults = useAddDefaultDocumentTemplates()
  const [editing, setEditing] = useState<{ item?: DocumentTemplate } | null>(null)

  const onDelete = async (item: DocumentTemplate) => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name: item.name }), confirmText: t('common.delete'), danger: true }))) return
    await attempt(() => remove.mutateAsync(item.id), t('common.deleted'))
  }

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('documents.add_template')}</Button>
        <Button variant="secondary" loading={defaults.isPending} onClick={() => attempt(() => defaults.mutateAsync(), t('documents.defaults_added'))}>{t('documents.add_defaults')}</Button>
      </div>
      <QueryState query={query} empty={!query.data?.length && t('documents.templates_empty')} icon={<FileText className="size-6" />}>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {query.data?.map((x) => (
            <Card key={x.id} className="flex flex-col p-5">
              <div className="flex items-start gap-2">
                <h3 className="min-w-0 flex-1 font-medium text-slate-900">{x.name}</h3>
                {!x.is_active && <Badge>{t('common.inactive')}</Badge>}
                <Badge tone="blue">{t(`documents.kinds.${x.kind}`)}</Badge>
              </div>
              <p className="mt-1 line-clamp-2 flex-1 text-sm text-slate-500">{x.description || (x.file_name ?? '')}</p>
              <div className="mt-4 flex gap-2">
                <Button size="sm" variant="secondary" icon={<Pencil className="size-4" />} onClick={() => setEditing({ item: x })}>{t('common.edit')}</Button>
                <Button size="sm" variant="ghost" className="hover:text-red-600" icon={<Trash2 className="size-4" />} onClick={() => onDelete(x)}>{t('common.delete')}</Button>
              </div>
            </Card>
          ))}
        </div>
      </QueryState>
      {editing && <TemplateEditor item={editing.item} onClose={() => setEditing(null)} />}
    </>
  )
}

function TemplateEditor({ item, onClose }: { item?: DocumentTemplate; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveDocumentTemplate()
  const fileAction = useTemplateFile()
  const { data: variables = [] } = useDocumentVariables()
  const [name, setName] = useState(item?.name ?? '')
  const [kind, setKind] = useState<DocumentKind>(item?.kind ?? 'order')
  const [prefix, setPrefix] = useState(item?.number_prefix ?? '')
  const [description, setDescription] = useState(item?.description ?? '')
  const [body, setBody] = useState(item?.body ?? '')
  const [requiresAck, setRequiresAck] = useState(item?.requires_ack ?? true)
  const [active, setActive] = useState(item?.is_active ?? true)
  const [source, setSource] = useState<'text' | 'file'>(item?.file_name ? 'file' : 'text')
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState(false)
  const area = useRef<HTMLTextAreaElement>(null)
  const input = useRef<HTMLInputElement>(null)

  const insert = (key: string) => {
    const el = area.current
    const at = el?.selectionStart ?? body.length
    const token = `{{${key}}}`
    setBody(body.slice(0, at) + token + body.slice(el?.selectionEnd ?? at))
    requestAnimationFrame(() => {
      el?.focus()
      el?.setSelectionRange(at + token.length, at + token.length)
    })
  }

  const submit = async () => {
    const done = await attempt(async () => {
      const saved = await save.mutateAsync({
        id: item?.id,
        data: { name, kind, description: description || null, body: body || null, number_prefix: prefix || null, requires_ack: requiresAck, is_active: active },
      })
      if (source === 'file' && file) await fileAction.mutateAsync({ id: saved.id, file })
      if (source === 'text' && item?.file_name) await fileAction.mutateAsync({ id: saved.id, file: null })
    }, t('common.saved'))
    if (done) onClose()
  }
  const ready = source === 'text' ? !!body.trim() : !!(file || item?.file_name)

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={item ? t('documents.edit_template') : t('documents.add_template')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending || fileAction.isPending} disabled={!name.trim() || !ready} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('common.name')} required><Input value={name} onChange={(e) => setName(e.target.value)} maxLength={255} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('documents.kind')}>
            <Select value={kind} onChange={(e) => setKind(e.target.value as DocumentKind)}>
              {DOCUMENT_KINDS.map((k) => <option key={k} value={k}>{t(`documents.kinds.${k}`)}</option>)}
            </Select>
          </Field>
          <Field label={t('documents.number_prefix')} hint={t('documents.number_prefix_hint')}>
            <Input value={prefix} onChange={(e) => setPrefix(e.target.value)} maxLength={16} placeholder="B-" />
          </Field>
        </div>
        <Field label={t('common.description')}><Input value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} /></Field>
        <Tabs value={source} onChange={setSource} tabs={[{ value: 'text', label: t('documents.source_text') }, { value: 'file', label: t('documents.source_file') }]} />
        {source === 'text' ? (
          <Field label={t('documents.text')} hint={t('documents.markup_hint')} required>
            <Textarea ref={area} rows={14} value={body} onChange={(e) => setBody(e.target.value)} className="font-mono text-[13px]" />
          </Field>
        ) : (
          <div className="rounded-lg border border-dashed border-slate-300 p-4 text-sm">
            <input ref={input} type="file" accept=".docx" hidden onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <div className="flex flex-wrap items-center gap-3">
              <Button variant="secondary" size="sm" icon={<Upload className="size-4" />} onClick={() => input.current?.click()}>{t('documents.choose_docx')}</Button>
              <span className="text-slate-600">{file?.name ?? item?.file_name}</span>
              {file && <button type="button" aria-label={t('common.reset')} onClick={() => setFile(null)}><X className="size-4 text-slate-400" /></button>}
            </div>
            <p className="mt-2 text-xs text-slate-500">{t('documents.docx_hint')}</p>
          </div>
        )}
        <div>
          <p className="mb-2 text-sm font-medium text-slate-700">{t('documents.variables')}</p>
          <div className="flex flex-wrap gap-1.5">
            {variables.map((v) => (
              <button key={v.key} type="button" disabled={source === 'file'} title={`{{${v.key}}}`} onClick={() => insert(v.key)} className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-700 hover:border-brand-500 disabled:hover:border-slate-200">
                {v.label}{source === 'file' && <code className="ml-1 text-slate-400">{`{{${v.key}}}`}</code>}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-500">{t('documents.variables_hint', { example: '{{muddat}}' })}</p>
        </div>
        {source === 'text' && body && (
          <div>
            <button type="button" className="text-sm font-medium text-brand-700 hover:underline" onClick={() => setPreview(!preview)}>{t('editor.preview')}</button>
            {preview && <div className="mt-2 rounded-lg border border-slate-200 px-8 py-6"><DocumentText text={body} /></div>}
          </div>
        )}
        <div className="flex flex-wrap gap-6">
          <Checkbox label={t('documents.requires_ack')} checked={requiresAck} onChange={(e) => setRequiresAck(e.target.checked)} />
          <Checkbox label={t('common.active')} checked={active} onChange={(e) => setActive(e.target.checked)} />
        </div>
      </div>
    </Modal>
  )
}
