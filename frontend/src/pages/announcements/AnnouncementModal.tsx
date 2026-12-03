import { AlertTriangle, Pencil, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useAnnouncement, useAnnouncementStats, useDeleteAnnouncement, useMarkAnnouncementRead } from '@/api/resources'
import { Avatar, Badge, Button, confirm, ErrorState, Modal, Spinner } from '@/components/ui'
import { useAudienceSummary } from '@/features/audience/audience'
import { errorMessage } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Announcement } from '@/types/api'
import { Attachments } from '@/features/attachments/Attachments'

/** E'lonni to'liq ko'rsatadi va o'qilgan deb belgilaydi. Boshqaruvchi — kim o'qimaganini ko'radi. */
export function AnnouncementModal({ id, onClose, onEdit }: { id: number; onClose: () => void; onEdit: (a: Announcement) => void }) {
  const { t } = useTranslation()
  const can = useCan()
  const manager = can('announcements.manage')
  const { data: a, isLoading, error } = useAnnouncement(id)
  const markRead = useMarkAnnouncementRead()
  const remove = useDeleteAnnouncement()
  const summary = useAudienceSummary()
  const [showStats, setShowStats] = useState(false)
  const { data: stats } = useAnnouncementStats(manager && showStats ? id : null)
  const marked = useRef(false)

  useEffect(() => {
    if (a && !a.is_read && !marked.current) {
      marked.current = true
      markRead.mutate(a.id)
    }
  }, [a, markRead])

  const del = async () => {
    if (!a || !(await confirm({ title: t('announcements.delete'), message: t('common.confirm_delete'), danger: true }))) return
    try {
      await remove.mutateAsync(a.id)
      toast.success(t('common.deleted'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={a?.title ?? ''}
      footer={
        manager && a ? (
          <>
            <Button variant="ghost" className="mr-auto text-red-600" icon={<Trash2 className="size-4" />} onClick={del}>{t('common.delete')}</Button>
            <Button variant="secondary" icon={<Pencil className="size-4" />} onClick={() => onEdit(a)}>{t('common.edit')}</Button>
          </>
        ) : undefined
      }
    >
      {isLoading ? (
        <div className="flex justify-center py-10"><Spinner /></div>
      ) : error || !a ? (
        <ErrorState message={errorMessage(error)} />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3 text-sm text-slate-500">
            {a.author && (
              <span className="inline-flex items-center gap-2"><Avatar name={a.author.full_name} size="sm" />{a.author.full_name}</span>
            )}
            <span>{formatDateTime(a.created_at)}</span>
            {a.is_important && (
              <Badge tone="red"><AlertTriangle className="mr-1 inline size-3" />{t('announcements.important')}</Badge>
            )}
            {a.expires_at && <span>{t('announcements.until', { date: formatDateTime(a.expires_at) })}</span>}
          </div>
          <div className="text-[15px] leading-relaxed break-words whitespace-pre-wrap text-slate-800">{a.body}</div>
          <Attachments owner="announcement" ownerId={a.id} />

          {manager && a.audience && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm">
              <p className="text-slate-600">
                <span className="font-medium text-slate-800">{t('audience.title')}:</span> {summary(a.audience)}
              </p>
              <p className="mt-1 text-slate-600">
                {t('announcements.read_count', { count: a.read_count ?? 0 })}
                {stats && ` / ${stats.audience_count}`}
                {!showStats && (
                  <button type="button" className="ml-2 font-medium text-brand-700 hover:underline" onClick={() => setShowStats(true)}>
                    {t('announcements.who_not_read')}
                  </button>
                )}
              </p>
              {showStats && stats && (
                stats.not_read.length ? (
                  <ul className="mt-3 flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
                    {stats.not_read.map((u) => (
                      <li key={u.id} className="rounded-full bg-white px-2.5 py-0.5 text-xs text-slate-700 ring-1 ring-slate-200">{u.full_name}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-2 text-emerald-700">{t('announcements.everyone_read')}</p>
                )
              )}
            </div>
          )}
        </div>
      )}
    </Modal>
  )
}
