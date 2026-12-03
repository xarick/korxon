import { Archive, ArrowLeft, Copy, Rocket, Trash2, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { useAssessment, useAttempts, useDeleteAssessment, useDuplicateAssessment, useSaveAssessment } from '@/api/resources'
import { Button, Card, confirm, EmptyState, ErrorState, PageHeader, PageLoader, Tabs } from '@/components/ui'
import { AttemptsTable } from '@/features/assessments/AttemptsTable'
import { ReviewModal } from '@/features/assessments/ReviewModal'
import { AssessmentStatusBadge } from '@/features/assessments/status'
import { errorMessage } from '@/lib/api'
import type { AssessmentDetail, AssessmentStatus } from '@/types/api'

import { AssignTab } from './AssignTab'
import { QuestionBuilder } from './QuestionBuilder'
import { SettingsTab } from './SettingsTab'

type Tab = 'questions' | 'settings' | 'assign' | 'results'

export default function AssessmentPage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') as Tab) || 'questions'
  const { data, isLoading, error, refetch } = useAssessment(Number(id))
  const save = useSaveAssessment()
  const duplicate = useDuplicateAssessment()
  const remove = useDeleteAssessment()

  if (isLoading) return <PageLoader />
  if (error || !data) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const setStatus = async (status: AssessmentStatus) => {
    if (status === 'published' && !(await confirm({ title: t('tests.publish'), message: t('tests.publish_confirm'), confirmText: t('tests.publish') }))) return
    try {
      await save.mutateAsync({ id: data.id, data: { status } })
      toast.success(t(`tests.status_changed.${status}`))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const copy = async () => {
    try {
      const created = await duplicate.mutateAsync(data.id)
      toast.success(t('tests.duplicated'))
      navigate(`/tests/manage/${created.id}`)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const del = async () => {
    if (!(await confirm({ title: t('tests.delete'), message: t('common.confirm_delete'), danger: true }))) return
    try {
      await remove.mutateAsync(data.id)
      toast.success(t('common.deleted'))
      navigate('/tests/manage')
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <>
      <Link to="/tests/manage" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
        <ArrowLeft className="size-4" /> {t('tests.manage')}
      </Link>
      <PageHeader
        title={<span className="flex flex-wrap items-center gap-3">{data.title}<AssessmentStatusBadge status={data.status} /></span>}
        description={t('tests.summary', { questions: data.questions_count, points: data.total_points, assigned: data.assigned_count })}
        actions={
          <>
            <Button variant="ghost" size="icon" onClick={copy} title={t('tests.duplicate')} aria-label={t('tests.duplicate')}><Copy className="size-4" /></Button>
            {data.attempts_count === 0 && (
              <Button variant="ghost" size="icon" className="hover:text-red-600" onClick={del} title={t('common.delete')} aria-label={t('common.delete')}><Trash2 className="size-4" /></Button>
            )}
            {data.status === 'draft' && <Button icon={<Rocket className="size-4" />} loading={save.isPending} onClick={() => setStatus('published')}>{t('tests.publish')}</Button>}
            {data.status === 'published' && <Button variant="secondary" icon={<Archive className="size-4" />} loading={save.isPending} onClick={() => setStatus('archived')}>{t('tests.archive')}</Button>}
            {data.status === 'archived' && <Button variant="secondary" icon={<Undo2 className="size-4" />} loading={save.isPending} onClick={() => setStatus('published')}>{t('tests.restore')}</Button>}
          </>
        }
      />
      <div className="mb-5">
        <Tabs
          value={tab}
          onChange={(v) => setParams({ tab: v }, { replace: true })}
          tabs={[
            { value: 'questions', label: t('tests.tab.questions') },
            { value: 'settings', label: t('tests.tab.settings') },
            { value: 'assign', label: t('tests.tab.assign') },
            { value: 'results', label: data.pending_review ? `${t('tests.tab.results')} (${data.pending_review})` : t('tests.tab.results') },
          ]}
        />
      </div>
      {tab === 'questions' && <QuestionBuilder key={data.updated_at} assessment={data} onDuplicate={copy} />}
      {tab === 'settings' && <SettingsTab key={data.updated_at} assessment={data} />}
      {tab === 'assign' && <AssignTab assessment={data} />}
      {tab === 'results' && <ResultsTab assessment={data} />}
    </>
  )
}

function ResultsTab({ assessment }: { assessment: AssessmentDetail }) {
  const { t } = useTranslation()
  const { data = [] } = useAttempts({ assessment_id: assessment.id })
  const [open, setOpen] = useState<number | null>(null)
  const finished = data.filter((a) => a.percent !== null)
  const avg = finished.length ? finished.reduce((s, a) => s + (a.percent ?? 0), 0) / finished.length : null
  const passed = finished.filter((a) => a.passed).length

  return (
    <>
      <div className="mb-4 grid gap-4 sm:grid-cols-3">
        <Card className="p-4"><p className="text-2xl font-semibold tabular-nums">{data.length}</p><p className="text-sm text-slate-500">{t('tests.attempts_total')}</p></Card>
        <Card className="p-4"><p className="text-2xl font-semibold tabular-nums">{avg === null ? '—' : `${Math.round(avg)}%`}</p><p className="text-sm text-slate-500">{t('tests.avg_score')}</p></Card>
        <Card className="p-4"><p className="text-2xl font-semibold tabular-nums">{finished.length ? `${passed}/${finished.length}` : '—'}</p><p className="text-sm text-slate-500">{t('tests.passed_count')}</p></Card>
      </div>
      <Card>
        {data.length ? <AttemptsTable rows={data} onOpen={setOpen} /> : <EmptyState title={t('tests.no_attempts')} />}
      </Card>
      {open && <ReviewModal attemptId={open} onClose={() => setOpen(null)} />}
    </>
  )
}
