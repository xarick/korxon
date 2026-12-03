import { ClipboardCheck, Settings2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'

import { useCounters, useMyAssessments } from '@/api/resources'
import { Button, Card, confirm, EmptyState, ErrorState, PageHeader, PageLoader } from '@/components/ui'
import { MyTestCard } from '@/features/assessments/MyTestCard'
import { api, errorMessage } from '@/lib/api'
import { useCan } from '@/stores/auth'
import type { AttemptView, MyAssessment } from '@/types/api'

export default function MyTestsPage() {
  const { t } = useTranslation()
  const can = useCan()
  const navigate = useNavigate()
  const { data, isLoading, error, refetch } = useMyAssessments()
  const { data: counters } = useCounters()
  const [starting, setStarting] = useState<number | null>(null)

  const start = async (item: MyAssessment) => {
    if (item.in_progress_attempt_id) return navigate(`/tests/take/${item.in_progress_attempt_id}`)
    const ok = await confirm({
      title: item.title,
      message: item.time_limit_minutes ? t('tests.start_confirm_timed', { count: item.time_limit_minutes }) : t('tests.start_confirm'),
      confirmText: t('tests.start'),
    })
    if (!ok) return
    setStarting(item.assessment_id)
    try {
      const { data: attempt } = await api.post<AttemptView>(`/testing/assessments/${item.assessment_id}/start`)
      navigate(`/tests/take/${attempt.id}`)
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setStarting(null)
    }
  }

  const active = data?.filter((a) => a.can_start || a.in_progress_attempt_id) ?? []
  const done = data?.filter((a) => !(a.can_start || a.in_progress_attempt_id)) ?? []

  return (
    <>
      <PageHeader
        title={t('tests.title')}
        description={t('tests.subtitle')}
        actions={
          can('assessments.manage') && (
            <Link to="/tests/manage">
              <Button variant="secondary" icon={<Settings2 className="size-4" />}>
                {t('tests.manage')}
                {!!counters?.review && <span className="ml-1 rounded-full bg-amber-500 px-1.5 text-xs text-white">{counters.review}</span>}
              </Button>
            </Link>
          )
        }
      />
      {isLoading ? (
        <PageLoader />
      ) : error || !data ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data.length ? (
        <Card><EmptyState icon={<ClipboardCheck className="size-6" />} title={t('tests.empty')} description={t('tests.empty_hint')} /></Card>
      ) : (
        <div className="space-y-8">
          {active.length > 0 && (
            <section>
              <h2 className="mb-3 text-sm font-semibold tracking-wide text-slate-500 uppercase">{t('tests.to_do')}</h2>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {active.map((a) => <MyTestCard key={a.assessment_id} item={a} loading={starting === a.assessment_id} onStart={() => void start(a)} />)}
              </div>
            </section>
          )}
          {done.length > 0 && (
            <section>
              <h2 className="mb-3 text-sm font-semibold tracking-wide text-slate-500 uppercase">{t('tests.done')}</h2>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {done.map((a) => <MyTestCard key={a.assessment_id} item={a} onStart={() => void start(a)} />)}
              </div>
            </section>
          )}
        </div>
      )}
    </>
  )
}
