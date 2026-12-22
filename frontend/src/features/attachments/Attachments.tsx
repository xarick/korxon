import { Download, FileText, Image as ImageIcon, Paperclip, Trash2, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useAttachments, useDeleteAttachment, useUploadAttachment } from '@/api/resources'
import { Button, confirm, Spinner } from '@/components/ui'
import { downloadFile, errorMessage } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { Attachment, AttachmentOwner } from '@/types/api'

const MAX_MB = 15

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** Obyektga (vazifa, ariza, hujjat, maqola, murojaat, dars...) biriktirilgan fayllar. Kim yuklashi/o'chirishi — server aytadi. */
export function Attachments({ owner, ownerId, className }: { owner: AttachmentOwner; ownerId: number; className?: string }) {
  const { t } = useTranslation()
  const { data, isLoading } = useAttachments(owner, ownerId)
  const upload = useUploadAttachment(owner, ownerId)
  const remove = useDeleteAttachment(owner, ownerId)
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const items = data?.items ?? []
  if (isLoading) return null
  if (!items.length && !data?.can_upload) return null

  const send = async (files: FileList | null) => {
    for (const file of Array.from(files ?? [])) {
      if (file.size > MAX_MB * 1024 * 1024) {
        toast.error(t('attachments.too_large', { name: file.name, max: MAX_MB }))
        continue
      }
      try {
        await upload.mutateAsync(file)
      } catch (e) {
        toast.error(`${file.name}: ${errorMessage(e)}`)
      }
    }
    if (input.current) input.current.value = ''
  }

  const del = async (a: Attachment) => {
    if (!(await confirm({ title: t('attachments.delete'), message: a.filename, danger: true }))) return
    try {
      await remove.mutateAsync(a.id)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const download = (a: Attachment) => downloadFile(`/attachments/${a.id}/download`, undefined, a.filename).catch((e) => toast.error(errorMessage(e)))

  return (
    <section className={className}>
      <div className="mb-2 flex items-center justify-between">
        <h4 className="flex items-center gap-1.5 text-xs font-medium tracking-wide text-slate-500 uppercase">
          <Paperclip className="size-3.5" />
          {t('attachments.title')} {items.length > 0 && <span className="text-slate-400">{items.length}</span>}
        </h4>
        {upload.isPending && <Spinner className="size-4" />}
      </div>
      {items.length > 0 && (
        <ul className="mb-2 divide-y divide-slate-100 rounded-lg border border-slate-200">
          {items.map((a) => {
            const Icon = a.content_type.startsWith('image/') ? ImageIcon : FileText
            return (
              <li key={a.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                <Icon className="size-4 shrink-0 text-slate-400" />
                <button type="button" onClick={() => download(a)} className="group min-w-0 flex-1 text-left" title={a.filename}>
                  <span className="block truncate text-slate-800 group-hover:text-brand-700 group-hover:underline">{a.filename}</span>
                  <span className="block truncate text-xs text-slate-400">
                    {formatSize(a.size)}
                    {a.uploaded_by && ` · ${a.uploaded_by.full_name}`}
                  </span>
                </button>
                <Button variant="ghost" size="sm" icon={<Download className="size-4" />} onClick={() => download(a)} aria-label={t('attachments.download')} />
                {a.can_delete && (
                  <Button variant="ghost" size="sm" className="text-red-600" icon={<Trash2 className="size-4" />} onClick={() => del(a)} aria-label={t('attachments.delete')} />
                )}
              </li>
            )
          })}
        </ul>
      )}
      {data?.can_upload && (
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            send(e.dataTransfer.files)
          }}
          className={cn(
            'flex items-center justify-center gap-2 rounded-lg border border-dashed px-3 py-3 text-sm text-slate-500 transition-colors',
            dragging ? 'border-brand-400 bg-brand-50' : 'border-slate-300',
          )}
        >
          <Upload className="size-4" />
          <span>{t('attachments.drop')}</span>
          <button type="button" className="font-medium text-brand-700 hover:underline" onClick={() => input.current?.click()}>
            {t('attachments.choose')}
          </button>
          <input ref={input} type="file" multiple className="hidden" onChange={(e) => send(e.target.files)} />
        </div>
      )}
    </section>
  )
}
