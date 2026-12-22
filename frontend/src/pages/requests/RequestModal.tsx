import { Check, CircleDot, Clock, Undo2, X } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useCancelRequest, useDecideRequest, useRequest } from '@/api/resources'
import { Avatar, Badge, Button, confirm, ErrorState, Field, InfoItem, Modal, Spinner, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, deptName, formatDate, formatDateTime, formatMoney } from '@/lib/utils'
import { useAuth } from '@/stores/auth'
import type { RequestApproval, RequestDetail } from '@/types/api'
import { Attachments } from '@/features/attachments/Attachments'

import { APPROVAL_TONE, STATUS_TONE } from './meta'

export function RequestModal({ id, onClose }: { id: number; onClose: () => void }) {
  const { t } = useTranslation()
  const { data: r, isLoading, error } = useRequest(id)

  return (
    <Modal open onClose={onClose} size="lg" title={r ? `${t(`requests.types.${r.type}`)} · №${r.id}` : t('requests.title')} footer={r && <Actions r={r} />}>
      {isLoading ? (
        <div className="flex justify-center py-10"><Spinner /></div>
      ) : error || !r ? (
        <ErrorState message={errorMessage(error)} />
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-2 text-sm font-medium text-slate-900">
              <Avatar name={r.requester.full_name} size="sm" />
              {r.requester.full_name}
            </span>
            {r.department && <span className="text-sm text-slate-500">{deptName(r.department)}</span>}
            <Badge tone={STATUS_TONE[r.status]} className="ml-auto">{t(`requests.status.${r.status}`)}</Badge>
          </div>

          <div className="grid gap-4 rounded-lg bg-slate-50 p-4 sm:grid-cols-3">
            {r.start_date && r.end_date && (
              <>
                <InfoItem label={t('requests.period')} value={`${formatDate(r.start_date)} – ${formatDate(r.end_date)}`} />
                <InfoItem label={t('requests.days')} value={t('requests.days_count', { count: r.days ?? 0 })} />
              </>
            )}
            {r.amount && <InfoItem label={t('requests.amount')} value={formatMoney(r.amount, r.currency ?? 'UZS')} />}
            <InfoItem label={t('requests.sent_at')} value={formatDateTime(r.created_at)} />
          </div>

          {r.reason && (
            <div>
              <div className="mb-1 text-xs font-medium tracking-wide text-slate-500 uppercase">{t('requests.reason')}</div>
              <p className="text-sm whitespace-pre-line text-slate-800">{r.reason}</p>
            </div>
          )}

          {r.status === 'cancelled' && r.cancelled_by && (
            <div className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-900">
              {t('requests.cancelled_by', { name: r.cancelled_by.full_name })}
              {r.cancel_reason && <p className="mt-1 whitespace-pre-line">{r.cancel_reason}</p>}
            </div>
          )}

          <Attachments owner="request" ownerId={r.id} />

          <div>
            <div className="mb-2 text-xs font-medium tracking-wide text-slate-500 uppercase">{t('requests.route')}</div>
            <ol className="space-y-3">
              {r.approvals.map((a) => <Step key={a.id} a={a} />)}
            </ol>
          </div>
        </div>
      )}
    </Modal>
  )
}

function Step({ a }: { a: RequestApproval }) {
  const { t } = useTranslation()
  const Icon = a.status === 'approved' ? Check : a.status === 'rejected' ? X : a.status === 'pending' ? CircleDot : Clock
  return (
    <li className="flex gap-3">
      <span
        className={cn(
          'mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full',
          a.status === 'approved' && 'bg-emerald-100 text-emerald-700',
          a.status === 'rejected' && 'bg-red-100 text-red-700',
          a.status === 'pending' && 'bg-amber-100 text-amber-700',
          (a.status === 'waiting' || a.status === 'skipped') && 'bg-slate-100 text-slate-400',
        )}
      >
        <Icon className="size-4" />
      </span>
      <div className="min-w-0 flex-1 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium text-slate-900">{t(`requests.stages.${a.stage}`)}</span>
          {a.approver && <span className="text-slate-500">· {a.approver.full_name}</span>}
          <Badge tone={APPROVAL_TONE[a.status]}>{t(`requests.approval_status.${a.status}`)}</Badge>
        </div>
        {a.decided_by && (
          <div className="mt-0.5 text-xs text-slate-500">
            {a.decided_by.full_name} · {formatDateTime(a.decided_at)}
          </div>
        )}
        {a.comment && <p className="mt-1 rounded-md bg-slate-50 px-3 py-2 whitespace-pre-line text-slate-700">{a.comment}</p>}
      </div>
    </li>
  )
}

function Actions({ r }: { r: RequestDetail }) {
  const { t } = useTranslation()
  const decide = useDecideRequest(r.id)
  const cancel = useCancelRequest(r.id)
  const myId = useAuth((s) => s.me?.user.id)
  const [asking, setAsking] = useState<'reject' | 'cancel' | null>(null)
  const [comment, setComment] = useState('')

  const run = async (approve: boolean) => {
    try {
      await decide.mutateAsync({ approve, comment: comment.trim() || null })
      toast.success(t(approve ? 'requests.approved_toast' : 'requests.rejected_toast'))
      setAsking(null)
      setComment('')
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  // Kutilayotgan o'z arizasi shunchaki qaytarib olinadi; tasdiqlanganini bekor qilishda sabab so'raladi
  const own = r.requester.id === myId
  const simple = own && r.status === 'pending'

  const withdraw = async () => {
    if (simple && !(await confirm({ title: t('requests.cancel'), message: t('requests.cancel_confirm'), danger: true }))) return
    try {
      await cancel.mutateAsync(comment.trim() || null)
      setAsking(null)
      setComment('')
      toast.success(t('requests.cancelled_toast'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  if (!r.can_decide && !r.can_cancel) return null
  if (asking) {
    const rejecting = asking === 'reject'
    return (
      <div className="flex w-full flex-col gap-3">
        <Field label={t(rejecting ? 'requests.reject_reason' : 'requests.cancel_reason')} required={rejecting || !own} hint={rejecting ? undefined : t('requests.cancel_approved_hint')}>
          <Textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} autoFocus maxLength={2000} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setAsking(null)}>{t('common.back')}</Button>
          <Button variant="danger" loading={decide.isPending || cancel.isPending} disabled={(rejecting || !own) && !comment.trim()} onClick={() => (rejecting ? run(false) : withdraw())}>
            {t(rejecting ? 'requests.reject' : 'requests.cancel_approved')}
          </Button>
        </div>
      </div>
    )
  }
  return (
    <>
      {r.can_cancel && (
        <Button variant="ghost" className="mr-auto text-red-600" icon={<Undo2 className="size-4" />} loading={cancel.isPending} onClick={simple ? withdraw : () => setAsking('cancel')}>
          {t(simple ? 'requests.cancel' : 'requests.cancel_approved')}
        </Button>
      )}
      {r.can_decide && (
        <>
          <Button variant="secondary" icon={<X className="size-4" />} onClick={() => setAsking('reject')}>{t('requests.reject')}</Button>
          <Button icon={<Check className="size-4" />} loading={decide.isPending} onClick={() => run(true)}>{t('requests.approve')}</Button>
        </>
      )}
    </>
  )
}
