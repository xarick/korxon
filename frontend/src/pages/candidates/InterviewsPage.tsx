import { Handshake } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useInterviewFeedback, useMyInterviews } from '@/api/resources'
import { Avatar, Badge, Button, Card, EmptyState, ErrorState, PageHeader, PageLoader } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import type { MyInterview } from '@/types/api'

import { FeedbackModal } from './FeedbackModal'
import { Rating } from './Interviews'
import { INTERVIEW_TONE } from './meta'

/** Suhbat o'tkazuvchi uchun: menga belgilangan suhbatlar va ularning xulosasi. */
export default function InterviewsPage() {
  const { t } = useTranslation()
  const { data, isLoading, error, refetch } = useMyInterviews()
  const send = useInterviewFeedback()
  const [active, setActive] = useState<MyInterview | null>(null)

  return (
    <>
      <PageHeader title={t('interviews.my')} description={t('interviews.my_hint')} />
      {isLoading ? (
        <PageLoader />
      ) : error ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : (
        <Card>
          {!data?.length ? (
            <EmptyState icon={<Handshake className="size-6" />} title={t('interviews.empty')} />
          ) : (
            <ul className="divide-y divide-slate-100">
              {data.map((i) => (
                <li key={i.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <Avatar name={i.candidate.full_name} size="sm" />
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-slate-900">{i.candidate.full_name}</p>
                    <p className="text-sm text-slate-500">
                      {[i.candidate.vacancy?.title ?? i.candidate.position_title, formatDateTime(i.scheduled_at), i.location].filter(Boolean).join(' · ')}
                    </p>
                    {i.feedback && <p className="mt-1 text-sm whitespace-pre-wrap text-slate-600">{i.feedback}</p>}
                  </div>
                  {i.rating && <Rating value={i.rating} />}
                  {i.result === 'planned' ? (
                    <Button size="sm" onClick={() => setActive(i)}>{t('interviews.give_result')}</Button>
                  ) : (
                    <Badge tone={INTERVIEW_TONE[i.result]}>{t(`interviews.results.${i.result}`)}</Badge>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
      {active && <FeedbackModal title={active.candidate.full_name} onClose={() => setActive(null)} onSubmit={(data) => send.mutateAsync({ id: active.id, data })} />}
    </>
  )
}
