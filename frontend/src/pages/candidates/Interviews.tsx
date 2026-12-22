import { CalendarPlus, Star, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDeleteInterview, useScheduleInterview, useUpdateInterview } from '@/api/resources'
import { Badge, Button, confirm, Field, Input, Modal } from '@/components/ui'
import { UserPicker } from '@/features/users/UserPicker'
import { errorMessage } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import type { CandidateDetail, Interview } from '@/types/api'

import { FeedbackModal } from './FeedbackModal'
import { INTERVIEW_TONE } from './meta'

/** ISO vaqtni `datetime-local` uchun mahalliy ko'rinishga o'tkazadi. */
function toLocalInput(iso: string) {
  const date = new Date(iso)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export function Interviews({ candidate, closed }: { candidate: CandidateDetail; closed: boolean }) {
  const { t } = useTranslation()
  const update = useUpdateInterview()
  const remove = useDeleteInterview()
  const [planning, setPlanning] = useState<{ interview?: Interview } | null>(null)
  const [feedback, setFeedback] = useState<Interview | null>(null)
  const fail = (e: unknown) => toast.error(errorMessage(e))

  const onDelete = async (i: Interview) => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('interviews.delete_confirm'), danger: true }))) return
    remove.mutate(i.id, { onError: fail })
  }

  return (
    <section>
      <div className="mb-2 flex items-center gap-2">
        <h4 className="flex-1 text-sm font-semibold text-slate-800">{t('interviews.title')}</h4>
        {!closed && <Button size="sm" variant="secondary" icon={<CalendarPlus className="size-4" />} onClick={() => setPlanning({})}>{t('interviews.schedule')}</Button>}
      </div>
      {candidate.interviews.length ? (
        <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {candidate.interviews.map((i) => (
            <li key={i.id} className="px-4 py-2.5 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-slate-900">{formatDateTime(i.scheduled_at)}</span>
                <span className="text-slate-600">{i.interviewer?.full_name}</span>
                {i.location && <span className="text-slate-500">· {i.location}</span>}
                <Badge tone={INTERVIEW_TONE[i.result]}>{t(`interviews.results.${i.result}`)}</Badge>
                {i.rating && <Rating value={i.rating} />}
                <span className="ml-auto flex items-center">
                  {i.result === 'planned' && (
                    <>
                      <Button size="sm" variant="ghost" onClick={() => setPlanning({ interview: i })}>{t('interviews.move')}</Button>
                      <Button size="sm" variant="ghost" onClick={() => update.mutate({ id: i.id, data: { result: 'cancelled' } }, { onError: fail })}>{t('common.cancel')}</Button>
                      <Button size="sm" variant="ghost" onClick={() => setFeedback(i)}>{t('interviews.give_result')}</Button>
                    </>
                  )}
                  <Button size="icon" variant="ghost" className="hover:text-red-600" aria-label={t('common.delete')} onClick={() => onDelete(i)}><Trash2 className="size-4" /></Button>
                </span>
              </div>
              {i.feedback && <p className="mt-1 whitespace-pre-wrap text-slate-600">{i.feedback}</p>}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-slate-500">{t('interviews.none')}</p>
      )}
      {planning && <ScheduleModal candidateId={candidate.id} interview={planning.interview} onClose={() => setPlanning(null)} />}
      {feedback && (
        <FeedbackModal
          title={candidate.full_name}
          onClose={() => setFeedback(null)}
          onSubmit={(data) => update.mutateAsync({ id: feedback.id, data })}
        />
      )}
    </section>
  )
}

export function Rating({ value }: { value: number }) {
  return (
    <span className="inline-flex items-center gap-0.5 text-xs font-medium text-amber-600">
      <Star className="size-3.5 fill-current" />
      {value}/5
    </span>
  )
}

function ScheduleModal({ candidateId, interview, onClose }: { candidateId: number; interview?: Interview; onClose: () => void }) {
  const { t } = useTranslation()
  const create = useScheduleInterview(candidateId)
  const update = useUpdateInterview()
  const [when, setWhen] = useState(interview ? toLocalInput(interview.scheduled_at) : '')
  const [location, setLocation] = useState(interview?.location ?? '')
  const [person, setPerson] = useState<{ id: number | null; name: string | null }>({ id: null, name: null })

  const submit = async () => {
    const data = { scheduled_at: new Date(when).toISOString(), location: location.trim() || null }
    try {
      if (interview) await update.mutateAsync({ id: interview.id, data })
      else await create.mutateAsync({ ...data, interviewer_id: person.id })
      toast.success(t('interviews.scheduled'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={t(interview ? 'interviews.move' : 'interviews.schedule')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={create.isPending || update.isPending} disabled={!when || (!interview && !person.id)} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="min-h-72 space-y-4">
        <Field label={t('interviews.when')} required><Input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} /></Field>
        <Field label={t('interviews.location')}><Input maxLength={500} value={location} placeholder={t('interviews.location_hint')} onChange={(e) => setLocation(e.target.value)} /></Field>
        {!interview && (
          <Field label={t('interviews.interviewer')} required hint={t('interviews.interviewer_hint')}>
            <UserPicker value={person.id} label={person.name} onChange={(id, name) => setPerson({ id, name })} />
          </Field>
        )}
      </div>
    </Modal>
  )
}
