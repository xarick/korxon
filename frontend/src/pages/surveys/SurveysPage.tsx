import { BarChart3, CheckCircle2, Clock, EyeOff, Plus, Users } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { useSurveys } from '@/api/resources'
import { Badge, Button, Card, EmptyState, ErrorState, PageHeader, Spinner, Tabs } from '@/components/ui'
import { useAudienceSummary } from '@/features/audience/audience'
import { errorMessage } from '@/lib/api'
import { formatDate } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Survey } from '@/types/api'

import { SurveyEditor } from './SurveyEditor'
import { SurveyStatusBadge } from './status'

export default function SurveysPage() {
  const { t } = useTranslation()
  const can = useCan()
  const manager = can('surveys.manage')
  const [manage, setManage] = useState(false)
  const [creating, setCreating] = useState(false)
  const { data, isLoading, error, refetch } = useSurveys(manager && manage)

  const open = data?.filter((s) => s.is_open && !s.has_responded) ?? []
  const rest = data?.filter((s) => !(s.is_open && !s.has_responded)) ?? []

  return (
    <>
      <PageHeader
        title={t('surveys.title')}
        description={t('surveys.subtitle')}
        actions={manager && <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('surveys.add')}</Button>}
      />
      {manager && (
        <div className="mb-4">
          <Tabs
            value={manage ? 'all' : 'mine'}
            onChange={(v) => setManage(v === 'all')}
            tabs={[
              { value: 'mine', label: t('surveys.for_me') },
              { value: 'all', label: t('surveys.manage') },
            ]}
          />
        </div>
      )}
      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error || !data ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data.length ? (
        <Card><EmptyState icon={<BarChart3 className="size-6" />} title={t('surveys.empty')} /></Card>
      ) : manage ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{data.map((s) => <SurveyCard key={s.id} s={s} manage />)}</div>
      ) : (
        <div className="space-y-8">
          {open.length > 0 && (
            <section>
              <h2 className="mb-3 text-sm font-semibold tracking-wide text-slate-500 uppercase">{t('surveys.waiting')}</h2>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{open.map((s) => <SurveyCard key={s.id} s={s} />)}</div>
            </section>
          )}
          {rest.length > 0 && (
            <section>
              <h2 className="mb-3 text-sm font-semibold tracking-wide text-slate-500 uppercase">{t('surveys.others')}</h2>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{rest.map((s) => <SurveyCard key={s.id} s={s} />)}</div>
            </section>
          )}
        </div>
      )}
      {creating && <SurveyEditor onClose={() => setCreating(false)} />}
    </>
  )
}

function SurveyCard({ s, manage }: { s: Survey; manage?: boolean }) {
  const { t } = useTranslation()
  const summary = useAudienceSummary()
  return (
    <Link to={`/surveys/${s.id}`}>
      <Card className="flex h-full flex-col p-5 transition-shadow hover:shadow-md">
        <div className="mb-2 flex items-start justify-between gap-2">
          <h3 className="font-semibold text-slate-900">{s.title}</h3>
          {manage ? <SurveyStatusBadge s={s} /> : s.has_responded ? <Badge tone="green"><CheckCircle2 className="mr-1 inline size-3.5" />{t('surveys.answered')}</Badge> : !s.is_open ? <Badge tone="gray">{t('surveys.closed')}</Badge> : null}
        </div>
        {s.description && <p className="line-clamp-2 text-sm text-slate-600">{s.description}</p>}
        <div className="mt-auto flex flex-wrap gap-x-4 gap-y-1 pt-4 text-sm text-slate-500">
          <span>{t('surveys.questions_count', { count: s.questions_count })}</span>
          {s.is_anonymous && <span className="inline-flex items-center gap-1"><EyeOff className="size-3.5" />{t('surveys.anonymous')}</span>}
          {s.ends_at && <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{t('surveys.until', { date: formatDate(s.ends_at) })}</span>}
          {s.responses_count !== null && <span>{t('surveys.responses_count', { count: s.responses_count })}</span>}
          {manage && s.audience && <span className="inline-flex items-center gap-1"><Users className="size-3.5" />{summary(s.audience)}</span>}
        </div>
      </Card>
    </Link>
  )
}
