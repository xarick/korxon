import { AlertTriangle, Ban } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { useCancelProcess, useProcess } from '@/api/modules'
import { BackLink } from '@/components/content/BackLink'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, confirm, PageHeader } from '@/components/ui'
import { attempt } from '@/lib/attempt'
import { formatDate } from '@/lib/utils'
import { useCan } from '@/stores/auth'

import { StepItem } from './StepItem'

export function ProcessView({ id, back }: { id: number; back: string }) {
  const { t } = useTranslation()
  const manager = useCan()('onboarding.manage')
  const query = useProcess(id)
  const cancel = useCancelProcess()
  const process = query.data

  const onCancel = async () => {
    if (await confirm({ title: t('onboarding.cancel'), message: t('onboarding.cancel_confirm'), confirmText: t('onboarding.cancel'), danger: true })) {
      await attempt(() => cancel.mutateAsync(id), t('common.saved'))
    }
  }

  return (
    <>
      <BackLink to={back} label={t('onboarding.title')} />
      <QueryState query={query}>
        {process && (
          <>
            <PageHeader
              title={<Link to={`/employees/${process.employee.id}`} className="hover:underline">{process.employee.full_name}</Link>}
              description={
                <span className="flex flex-wrap items-center gap-2">
                  <Badge tone={process.status === 'active' ? 'blue' : process.status === 'completed' ? 'green' : 'gray'}>{t(`onboarding.status.${process.status}`)}</Badge>
                  {process.name} · {formatDate(process.start_date)} · {process.steps_done}/{process.steps_total}
                </span>
              }
              actions={manager && process.status === 'active' && <Button variant="secondary" size="sm" icon={<Ban className="size-4" />} onClick={onCancel}>{t('onboarding.cancel')}</Button>}
            />
            {process.assets_left > 0 && (
              <Link to={`/employees/${process.employee.id}`} className="mb-4 flex gap-2 rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800 hover:underline">
                <AlertTriangle className="mt-0.5 size-4 shrink-0" /> {t('onboarding.assets_left', { count: process.assets_left })}
              </Link>
            )}
            <Card>
              <ul className="divide-y divide-slate-100">
                {process.steps.map((s) => <StepItem key={s.id} step={s} editable={manager && process.status !== 'cancelled'} />)}
              </ul>
            </Card>
          </>
        )}
      </QueryState>
    </>
  )
}
