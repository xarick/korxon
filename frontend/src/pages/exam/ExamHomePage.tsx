import { useQuery } from '@tanstack/react-query'
import { ClipboardCheck } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useOutletContext } from 'react-router'
import { toast } from 'sonner'

import { Card, confirm, EmptyState, ErrorState, PageLoader } from '@/components/ui'
import { MyTestCard } from '@/features/assessments/MyTestCard'
import { errorMessage } from '@/lib/api'
import { examApi } from '@/lib/examApi'
import { formatDateTime } from '@/lib/utils'
import type { AttemptView, MyAssessment } from '@/types/api'

import type { CandidateMe } from './ExamLayout'

export default function ExamHomePage() {
  const { t } = useTranslation()
  const me = useOutletContext<CandidateMe>()
  const navigate = useNavigate()
  const [starting, setStarting] = useState<number | null>(null)
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['exam', 'assessments'],
    queryFn: async () => (await examApi.get<MyAssessment[]>('/exam/assessments')).data,
  })

  const start = async (item: MyAssessment) => {
    if (item.in_progress_attempt_id) return navigate(`/exam/attempt/${item.in_progress_attempt_id}`)
    const ok = await confirm({
      title: item.title,
      message: item.time_limit_minutes ? t('tests.start_confirm_timed', { count: item.time_limit_minutes }) : t('tests.start_confirm'),
      confirmText: t('tests.start'),
    })
    if (!ok) return
    setStarting(item.assessment_id)
    try {
      const { data: attempt } = await examApi.post<AttemptView>(`/exam/assessments/${item.assessment_id}/start`)
      navigate(`/exam/attempt/${attempt.id}`)
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setStarting(null)
    }
  }

  return (
    <>
      <h1 className="text-2xl font-semibold text-slate-900">{t('exam.welcome', { name: me.full_name })}</h1>
      <p className="mt-1 text-slate-500">
        {me.position_title && `${me.position_title} · `}
        {me.access_expires_at && t('exam.until', { date: formatDateTime(me.access_expires_at) })}
      </p>
      <p className="mt-4 rounded-lg bg-brand-50 p-4 text-sm text-brand-900">{t('exam.rules')}</p>
      <div className="mt-6">
        {isLoading ? (
          <PageLoader />
        ) : error || !data ? (
          <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
        ) : !data.length ? (
          <Card><EmptyState icon={<ClipboardCheck className="size-6" />} title={t('exam.no_tests')} /></Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {data.map((a) => <MyTestCard key={a.assessment_id} item={a} loading={starting === a.assessment_id} onStart={() => void start(a)} />)}
          </div>
        )}
      </div>
    </>
  )
}
