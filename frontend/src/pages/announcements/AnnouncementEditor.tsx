import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useSaveAnnouncement } from '@/api/resources'
import { Button, Checkbox, Field, Input, Modal, Textarea } from '@/components/ui'
import { audienceFrom, audiencePayload } from '@/features/audience/audience'
import { AudiencePicker } from '@/features/audience/AudiencePicker'
import { errorMessage } from '@/lib/api'
import { fromLocalInput, toLocalInput } from '@/lib/dates'
import type { Announcement } from '@/types/api'

export function AnnouncementEditor({ item, onClose }: { item?: Announcement; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveAnnouncement()
  const [title, setTitle] = useState(item?.title ?? '')
  const [body, setBody] = useState(item?.body ?? '')
  const [pinned, setPinned] = useState(item?.is_pinned ?? false)
  const [important, setImportant] = useState(item?.is_important ?? false)
  const [expires, setExpires] = useState(toLocalInput(item?.expires_at))
  const [audience, setAudience] = useState(audienceFrom(item?.audience))

  const submit = async () => {
    try {
      await save.mutateAsync({
        id: item?.id,
        data: {
          title,
          body,
          is_pinned: pinned,
          is_important: important,
          expires_at: fromLocalInput(expires),
          audience: audiencePayload(audience),
        },
      })
      toast.success(item ? t('common.saved') : t('announcements.published'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={item ? t('announcements.edit') : t('announcements.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!title.trim() || !body.trim()} onClick={submit}>
            {item ? t('common.save') : t('announcements.publish')}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('announcements.field_title')} required>
          <Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} autoFocus />
        </Field>
        <Field label={t('announcements.body')} required>
          <Textarea rows={7} value={body} onChange={(e) => setBody(e.target.value)} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="flex items-center"><Checkbox label={t('announcements.pinned')} checked={pinned} onChange={(e) => setPinned(e.target.checked)} /></div>
          <div className="flex items-center"><Checkbox label={t('announcements.important_hint')} checked={important} onChange={(e) => setImportant(e.target.checked)} /></div>
          <Field label={t('announcements.expires_at')}>
            <Input type="datetime-local" value={expires} onChange={(e) => setExpires(e.target.value)} />
          </Field>
        </div>
        <Field label={t('audience.title')}>
          <AudiencePicker value={audience} onChange={setAudience} />
        </Field>
        {!item && <p className="text-xs text-slate-500">{t('announcements.notify_hint')}</p>}
      </div>
    </Modal>
  )
}
