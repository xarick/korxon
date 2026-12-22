import { AlertTriangle, ListChecks, Play } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { useMySteps, useOnboardingTemplates, useProcesses, useStartProcess } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, Field, Input, Modal, PageHeader, Select, Tabs } from '@/components/ui'
import { EmployeePicker } from '@/features/employees/selects'
import { attempt } from '@/lib/attempt'
import { cn, formatDate, localDay } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { ProcessKind, ProcessStatus } from '@/types/modules'

import { ProcessView } from './ProcessView'
import { StepItem } from './StepItem'
import { TemplatesTab } from './TemplatesTab'

type Tab = 'my' | 'processes' | 'templates'
const STATUS_TONE = { active: 'blue', completed: 'green', cancelled: 'gray' } as const

export default function OnboardingPage() {
  const { t } = useTranslation()
  const manager = useCan()('onboarding.manage')
  const [params, setParams] = useSearchParams()
  const [starting, setStarting] = useState(false)
  const openId = Number(params.get('open')) || null
  const requested = params.get('tab')
  const tab: Tab = !manager ? 'my' : requested === 'my' || requested === 'templates' ? requested : 'processes'
  if (openId) return <ProcessView id={openId} back={`/onboarding?tab=${tab}`} />

  return (
    <>
      <PageHeader
        title={t('onboarding.title')}
        description={t('onboarding.subtitle')}
        actions={manager && <Button icon={<Play className="size-4" />} onClick={() => setStarting(true)}>{t('onboarding.start')}</Button>}
      />
      {manager && (
        <div className="mb-4">
          <Tabs<Tab>
            value={tab}
            onChange={(v) => setParams({ tab: v }, { replace: true })}
            tabs={[
              { value: 'processes', label: t('onboarding.tabs.processes') },
              { value: 'my', label: t('onboarding.tabs.my') },
              { value: 'templates', label: t('onboarding.tabs.templates') },
            ]}
          />
        </div>
      )}
      {tab === 'my' && <MySteps />}
      {tab === 'processes' && <Processes />}
      {tab === 'templates' && <TemplatesTab />}
      {starting && <StartModal onClose={() => setStarting(false)} onStarted={(id) => setParams({ open: String(id) })} />}
    </>
  )
}

function MySteps() {
  const { t } = useTranslation()
  const query = useMySteps()
  return (
    <QueryState query={query} empty={!query.data?.length && t('onboarding.my_empty')} icon={<ListChecks className="size-6" />}>
      <Card>
        <ul className="divide-y divide-slate-100">
          {query.data?.map((s) => <StepItem key={s.id} step={s} employee={s.employee.full_name} processId={s.process_id} />)}
        </ul>
      </Card>
    </QueryState>
  )
}

function Processes() {
  const { t } = useTranslation()
  const [, setParams] = useSearchParams()
  const [kind, setKind] = useState<ProcessKind | ''>('')
  const [status, setStatus] = useState<ProcessStatus | ''>('active')
  const query = useProcesses({ kind, status })
  return (
    <>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <Select className="sm:w-52" value={kind} onChange={(e) => setKind(e.target.value as ProcessKind | '')} aria-label={t('onboarding.kind')}>
          <option value="">{t('onboarding.all_kinds')}</option>
          {(['onboarding', 'offboarding'] as const).map((k) => <option key={k} value={k}>{t(`onboarding.kinds.${k}`)}</option>)}
        </Select>
        <Select className="sm:w-52" value={status} onChange={(e) => setStatus(e.target.value as ProcessStatus | '')} aria-label={t('common.status')}>
          <option value="">{t('common.all')}</option>
          {(['active', 'completed', 'cancelled'] as const).map((s) => <option key={s} value={s}>{t(`onboarding.status.${s}`)}</option>)}
        </Select>
      </div>
      <QueryState query={query} empty={!query.data?.length && t('onboarding.empty')} icon={<ListChecks className="size-6" />}>
        <Card className={cn(query.isFetching && 'opacity-60')}>
          <ul className="divide-y divide-slate-100">
            {query.data?.map((p) => (
              <li key={p.id}>
                <button type="button" onClick={() => setParams({ open: String(p.id) })} className="flex w-full flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3 text-left hover:bg-slate-50">
                  <span className="min-w-0 flex-1 basis-56">
                    <span className="block truncate text-sm font-medium text-slate-900">{p.employee.full_name}</span>
                    <span className="block truncate text-xs text-slate-500">{p.name} · {formatDate(p.start_date)}</span>
                  </span>
                  {p.overdue > 0 && p.status === 'active' && (
                    <span className="inline-flex items-center gap-1 text-xs text-red-600"><AlertTriangle className="size-3.5" />{t('onboarding.overdue', { count: p.overdue })}</span>
                  )}
                  <span className="flex w-36 items-center gap-2">
                    <span className="h-2 flex-1 rounded-full bg-slate-100">
                      <span className="block h-2 rounded-full bg-brand-600" style={{ width: `${p.steps_total ? (p.steps_done / p.steps_total) * 100 : 0}%` }} />
                    </span>
                    <span className="text-xs text-slate-500 tabular-nums">{p.steps_done}/{p.steps_total}</span>
                  </span>
                  <Badge tone={STATUS_TONE[p.status]}>{t(`onboarding.status.${p.status}`)}</Badge>
                </button>
              </li>
            ))}
          </ul>
        </Card>
      </QueryState>
    </>
  )
}

function StartModal({ onClose, onStarted }: { onClose: () => void; onStarted: (id: number) => void }) {
  const { t } = useTranslation()
  const { data: templates = [] } = useOnboardingTemplates()
  const start = useStartProcess()
  const active = templates.filter((x) => x.is_active)
  const [template, setTemplate] = useState('')
  const [employee, setEmployee] = useState<{ id: number | null; name: string | null }>({ id: null, name: null })
  const [date, setDate] = useState(localDay())

  const submit = async () => {
    if (!employee.id) return
    const done = await attempt(() => start.mutateAsync({ template_id: Number(template), employee_id: employee.id!, start_date: date }), t('onboarding.started'))
    if (done) onStarted(done.data.id)
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={t('onboarding.start')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={start.isPending} disabled={!template || !employee.id || !date} onClick={submit}>{t('onboarding.start')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('onboarding.template')} hint={active.length ? undefined : t('onboarding.need_template')} required>
          <Select value={template} onChange={(e) => setTemplate(e.target.value)}>
            <option value="">{t('common.not_selected')}</option>
            {active.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
          </Select>
        </Field>
        <Field label={t('onboarding.employee')} required>
          <EmployeePicker value={employee.id} label={employee.name} onChange={(id, name) => setEmployee({ id, name })} />
        </Field>
        <Field label={t('onboarding.start_date')} hint={t('onboarding.start_date_hint')} required>
          <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </Field>
      </div>
    </Modal>
  )
}
