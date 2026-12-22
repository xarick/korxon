import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useCreateDelegation, useDelegations, useDeleteDelegation } from '@/api/resources'
import { Button, Field, Input, Modal } from '@/components/ui'
import { UserPicker } from '@/features/users/UserPicker'
import { errorMessage } from '@/lib/api'
import { formatDate, localDay } from '@/lib/utils'
import { useAuth } from '@/stores/auth'

/** Rahbar yo'qligida arizalarni kim tasdiqlashini belgilash. */
export function DeputyModal({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation()
  const myId = useAuth((s) => s.me?.user.id)
  const { data = [] } = useDelegations()
  const create = useCreateDelegation()
  const remove = useDeleteDelegation()
  const [deputy, setDeputy] = useState<{ id: number | null; name: string | null }>({ id: null, name: null })
  const [start, setStart] = useState(localDay())
  const [end, setEnd] = useState('')

  const submit = async () => {
    if (!deputy.id) return
    try {
      await create.mutateAsync({ deputy_id: deputy.id, start_date: start, end_date: end })
      toast.success(t('common.saved'))
      setDeputy({ id: null, name: null })
      setEnd('')
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal open onClose={onClose} title={t('requests.deputy')} description={t('requests.deputy_hint')} footer={<Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>}>
      <div className="min-h-72 space-y-5">
        {data.length > 0 && (
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {data.map((d) => (
              <li key={d.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-slate-900">
                    {d.user.id === myId ? d.deputy.full_name : t('requests.deputy_for', { name: d.user.full_name })}
                  </p>
                  <p className="text-xs text-slate-500">{formatDate(d.start_date)} – {formatDate(d.end_date)}</p>
                </div>
                {d.user.id === myId && (
                  <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('common.delete')} disabled={remove.isPending} onClick={() => remove.mutate(d.id, { onError: (e) => toast.error(errorMessage(e)) })}>
                    <Trash2 className="size-4" />
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
        <div className="space-y-4">
          <Field label={t('requests.deputy_new')}>
            <UserPicker value={deputy.id} label={deputy.name} onChange={(id, name) => setDeputy({ id, name })} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('requests.start_date')}><Input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></Field>
            <Field label={t('requests.end_date')}><Input type="date" min={start} value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
          </div>
          <Button loading={create.isPending} disabled={!deputy.id || !start || !end || end < start} onClick={submit}>{t('requests.deputy_assign')}</Button>
        </div>
      </div>
    </Modal>
  )
}
