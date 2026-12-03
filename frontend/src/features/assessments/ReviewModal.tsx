import { Check, CheckCircle2, X, XCircle } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useAttemptReview, useGrade } from '@/api/resources'
import { Badge, Button, Input, Modal, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, formatDateTime } from '@/lib/utils'
import type { AttemptReview } from '@/types/api'

import { AttemptStatusBadge } from './status'

/** Urinishni ko'rish va ochiq savollarni baholash. */
export function ReviewModal({ attemptId, onClose }: { attemptId: number; onClose: () => void }) {
  const { t } = useTranslation()
  const { data } = useAttemptReview(attemptId)
  return (
    <Modal open onClose={onClose} size="xl" title={data ? data.assessment_title : t('common.loading')}>
      {!data ? <div className="flex justify-center py-10"><Spinner /></div> : <Review review={data} onClose={onClose} />}
    </Modal>
  )
}

function Review({ review, onClose }: { review: AttemptReview; onClose: () => void }) {
  const { t } = useTranslation()
  const grade = useGrade(review.id)
  const [points, setPoints] = useState<Record<number, string>>(() =>
    Object.fromEntries(review.answers.filter((a) => a.question.kind === 'text').map((a) => [a.question.id, a.points === null ? '' : String(a.points)])),
  )
  const name = review.user?.full_name ?? review.candidate?.full_name ?? '—'
  const canGrade = review.status !== 'in_progress'
  const textAnswers = review.answers.filter((a) => a.question.kind === 'text')

  const save = async () => {
    const grades = Object.entries(points)
      .filter(([, v]) => v !== '')
      .map(([question_id, v]) => ({ question_id: Number(question_id), points: Number(v) }))
    try {
      await grade.mutateAsync(grades)
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-lg bg-slate-50 p-4 text-sm">
        <div>
          <p className="font-medium text-slate-900">{name}</p>
          <p className="text-slate-500">{review.candidate ? t('tests.candidate') : t('tests.employee')} · {formatDateTime(review.submitted_at ?? review.started_at)}</p>
        </div>
        <AttemptStatusBadge status={review.status} />
        {review.percent !== null && (
          <div className="ml-auto text-right">
            <p className="text-xl font-semibold text-slate-900 tabular-nums">{Math.round(review.percent)}%</p>
            <p className="text-slate-500">{review.score} / {review.max_score}</p>
          </div>
        )}
        {review.passed !== null && (
          <Badge tone={review.passed ? 'green' : 'red'}>{review.passed ? t('take.passed') : t('take.failed')}</Badge>
        )}
      </div>

      <ol className="space-y-4">
        {review.answers.map((a, i) => {
          const q = a.question
          const full = a.points !== null && a.points >= q.points && q.points > 0
          return (
            <li key={q.id} className="rounded-lg border border-slate-200 p-4">
              <div className="mb-2 flex items-start gap-3">
                <span className="text-sm font-medium text-slate-400 tabular-nums">{i + 1}.</span>
                <p className="flex-1 text-sm font-medium whitespace-pre-wrap text-slate-900">{q.text}</p>
                {q.kind !== 'text' && (
                  <span className={cn('inline-flex items-center gap-1 text-sm font-medium tabular-nums', full ? 'text-emerald-600' : 'text-red-600')}>
                    {full ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />}
                    {a.points ?? 0}/{q.points}
                  </span>
                )}
              </div>
              {q.kind === 'text' ? (
                <div className="ml-6 space-y-3">
                  <p className={cn('rounded-md bg-slate-50 p-3 text-sm whitespace-pre-wrap', a.text ? 'text-slate-800' : 'text-slate-400 italic')}>
                    {a.text || t('tests.no_answer')}
                  </p>
                  {canGrade && (
                    <label className="flex items-center gap-2 text-sm text-slate-600">
                      {t('tests.grade')}
                      <Input
                        type="number"
                        min={0}
                        max={q.points}
                        step="0.5"
                        className="h-8 w-20"
                        value={points[q.id] ?? ''}
                        onChange={(e) => setPoints({ ...points, [q.id]: e.target.value })}
                      />
                      / {q.points}
                    </label>
                  )}
                </div>
              ) : (
                <ul className="ml-6 space-y-1">
                  {q.options.map((o) => {
                    const chosen = a.option_ids.includes(o.id)
                    return (
                      <li
                        key={o.id}
                        className={cn(
                          'flex items-center gap-2 rounded px-2 py-1 text-sm',
                          o.is_correct && 'bg-emerald-50 text-emerald-800',
                          chosen && !o.is_correct && 'bg-red-50 text-red-800',
                          !o.is_correct && !chosen && 'text-slate-600',
                        )}
                      >
                        {chosen ? (o.is_correct ? <Check className="size-4" /> : <X className="size-4" />) : <span className="size-4" />}
                        {o.text}
                        {o.is_correct && <span className="ml-auto text-xs">{t('tests.correct')}</span>}
                      </li>
                    )
                  })}
                </ul>
              )}
            </li>
          )
        })}
      </ol>

      {canGrade && textAnswers.length > 0 && (
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={grade.isPending} onClick={save}>{t('tests.save_grades')}</Button>
        </div>
      )}
    </div>
  )
}
