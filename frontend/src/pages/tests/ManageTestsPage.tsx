import { ArrowLeft, ClipboardList, Clock, Hourglass, Plus, Search, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'

import { useAssessments, useAttempts, useSaveAssessment } from '@/api/resources'
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, Input, Modal, PageHeader, Spinner, Tabs } from '@/components/ui'
import { AttemptsTable } from '@/features/assessments/AttemptsTable'
import { ReviewModal } from '@/features/assessments/ReviewModal'
import { AssessmentStatusBadge } from '@/features/assessments/status'
import { errorMessage } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { AssessmentStatus } from '@/types/api'

export default function ManageTestsPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [status, setStatus] = useState<AssessmentStatus | ''>('')
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [creating, setCreating] = useState(false)
  const [reviewing, setReviewing] = useState<number | null>(null)
  const { data, isLoading, isFetching, error, refetch } = useAssessments({ status, q })
  const { data: pending = [] } = useAttempts({ status: 'pending_review' })

  useEffect(() => {
    const timer = setTimeout(() => setQ(search), 300)
    return () => clearTimeout(timer)
  }, [search])

  return (
    <>
      <Link to="/tests" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
        <ArrowLeft className="size-4" /> {t('tests.title')}
      </Link>
      <PageHeader
        title={t('tests.manage')}
        description={t('tests.manage_subtitle')}
        actions={<Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('tests.add')}</Button>}
      />

      {pending.length > 0 && (
        <Card className="mb-6 border-amber-200">
          <CardHeader title={<span className="flex items-center gap-2"><Hourglass className="size-4 text-amber-500" />{t('tests.review_queue', { count: pending.length })}</span>} />
          <AttemptsTable rows={pending} onOpen={setReviewing} showTest />
        </Card>
      )}

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <Tabs
          value={status || 'all'}
          onChange={(v) => setStatus(v === 'all' ? '' : v)}
          tabs={[
            { value: 'all', label: t('common.all') },
            { value: 'draft', label: t('tests.status.draft') },
            { value: 'published', label: t('tests.status.published') },
            { value: 'archived', label: t('tests.status.archived') },
          ]}
        />
        <div className="relative sm:ml-auto sm:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('common.search')} className="pl-9" />
        </div>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error || !data ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data.length ? (
        <Card>
          <EmptyState
            icon={<ClipboardList className="size-6" />}
            title={t('tests.manage_empty')}
            action={<Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('tests.add')}</Button>}
          />
        </Card>
      ) : (
        <div className={cn('grid gap-4 md:grid-cols-2 xl:grid-cols-3', isFetching && 'opacity-60')}>
          {data.map((a) => (
            <Link key={a.id} to={`/tests/manage/${a.id}`}>
              <Card className="flex h-full flex-col p-5 transition-shadow hover:shadow-md">
                <div className="mb-2 flex items-start justify-between gap-2">
                  <h3 className="font-semibold text-slate-900">{a.title}</h3>
                  <AssessmentStatusBadge status={a.status} />
                </div>
                {a.description && <p className="line-clamp-2 text-sm text-slate-600">{a.description}</p>}
                <div className="mt-auto flex flex-wrap gap-x-4 gap-y-1 pt-4 text-sm text-slate-500">
                  <span>{t('tests.questions_count', { count: a.questions_count })}</span>
                  <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{a.time_limit_minutes ? t('tests.minutes', { count: a.time_limit_minutes }) : '∞'}</span>
                  <span className="inline-flex items-center gap-1"><Users className="size-3.5" />{a.assigned_count}</span>
                  <span>{t('tests.attempts_count', { count: a.attempts_count })}</span>
                  {a.pending_review > 0 && <span className="font-medium text-amber-600">{t('tests.to_review', { count: a.pending_review })}</span>}
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}

      {creating && <CreateModal onClose={() => setCreating(false)} onCreated={(id) => navigate(`/tests/manage/${id}`)} />}
      {reviewing && <ReviewModal attemptId={reviewing} onClose={() => setReviewing(null)} />}
    </>
  )
}

function CreateModal({ onClose, onCreated }: { onClose: () => void; onCreated: (id: number) => void }) {
  const { t } = useTranslation()
  const save = useSaveAssessment()
  const [title, setTitle] = useState('')
  const submit = async () => {
    try {
      const created = await save.mutateAsync({ data: { title } })
      onCreated(created.id)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={t('tests.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!title.trim()} onClick={submit}>{t('common.create')}</Button>
        </>
      }
    >
      <form onSubmit={(e) => { e.preventDefault(); void submit() }}>
        <Field label={t('tests.field_title')} required>
          <Input autoFocus value={title} onChange={(e) => setTitle(e.target.value)} placeholder={t('tests.title_placeholder')} />
        </Field>
      </form>
    </Modal>
  )
}
