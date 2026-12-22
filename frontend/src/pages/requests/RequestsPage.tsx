import { FileText, Plus, Search, UserCheck } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { useCounters, useRequests, useVacationBalance, type RequestFilters } from '@/api/resources'
import { Avatar, Badge, Button, Card, EmptyState, ErrorState, Input, PageHeader, Pagination, Select, Spinner, Tabs } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, formatDate, formatDateTime, formatMoney } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { EmployeeRequest, RequestStatus, RequestType } from '@/types/api'

import { DeputyModal } from './DeputyModal'
import { LeaveCalendar } from './LeaveCalendar'
import { REQUEST_TYPES, STATUS_TONE } from './meta'
import { RequestForm } from './RequestForm'
import { RequestModal } from './RequestModal'

type Tab = RequestFilters['scope'] | 'calendar'

export default function RequestsPage() {
  const { t } = useTranslation()
  const can = useCan()
  const { data: counters } = useCounters()
  const [params, setParams] = useSearchParams()
  const approver = can('requests.manage') || can('requests.finance') || can('employees.read_department') || !!counters?.requests
  // Tanlanmagan bo'lsa: qarorimni kutayotgan arizalar bor — shular, aks holda o'zimniki
  const [picked, setPicked] = useState<Tab | null>(() => params.get('tab') as Tab | null)
  const tab: Tab = picked ?? (counters?.requests ? 'approvals' : 'mine')
  const setTab = setPicked
  const [status, setStatus] = useState<RequestStatus | ''>('')
  const [type, setType] = useState<RequestType | ''>('')
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [creating, setCreating] = useState(false)
  const [deputy, setDeputy] = useState(false)
  const openId = Number(params.get('open')) || null
  const scope = tab === 'calendar' ? 'mine' : tab
  const list = useRequests({ scope, status, type, q, page })
  const { data: balance } = useVacationBalance()

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  const setOpen = (id: number | null) => {
    // Ochilgan ariza hal qilingach ro'yxat boshqa tabga sakrab ketmasin
    setPicked(tab)
    setParams((p) => {
      if (id) p.set('open', String(id))
      else p.delete('open')
      return p
    })
  }

  const tabs: { value: Tab; label: ReactNode }[] = [
    { value: 'mine', label: t('requests.tabs.mine') },
    ...(approver
      ? [
          {
            value: 'approvals' as Tab,
            label: (
              <span className="inline-flex items-center gap-1.5">
                {t('requests.tabs.approvals')}
                {!!counters?.requests && <span className="rounded-full bg-amber-500 px-1.5 text-[11px] leading-4 font-semibold text-white">{counters.requests}</span>}
              </span>
            ),
          },
          { value: 'all' as Tab, label: t('requests.tabs.all') },
        ]
      : []),
    { value: 'calendar', label: t('requests.tabs.calendar') },
  ]

  return (
    <>
      <PageHeader
        title={t('requests.title')}
        description={t('requests.subtitle')}
        actions={
          <>
            {approver && <Button variant="secondary" icon={<UserCheck className="size-4" />} onClick={() => setDeputy(true)}>{t('requests.deputy')}</Button>}
            <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('requests.new')}</Button>
          </>
        }
      />

      {balance && (
        <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {(
            [
              ['entitled', balance.entitled, 'text-slate-900'],
              ['used', balance.used, 'text-slate-900'],
              ['pending', balance.pending, 'text-amber-600'],
              ['remaining', balance.remaining, 'text-emerald-600'],
            ] as const
          ).map(([key, value, color]) => (
            <Card key={key} className="p-4">
              <div className="text-xs text-slate-500">{t(`requests.balance.${key}`, { year: balance.year })}</div>
              <div className={cn('mt-1 text-2xl font-semibold', color)}>{t('requests.days_count', { count: value })}</div>
              {key === 'entitled' && balance.carried !== 0 && (
                <div className="mt-0.5 text-xs text-slate-500">{t('requests.with_carried', { base: balance.base, carried: balance.carried })}</div>
              )}
            </Card>
          ))}
        </div>
      )}

      <div className="mb-4 flex flex-col gap-3">
        <Tabs
          value={tab}
          onChange={(v) => {
            setTab(v)
            setPage(1)
          }}
          tabs={tabs}
        />
        {tab !== 'calendar' && (
          <div className="flex flex-col gap-2 sm:flex-row sm:justify-end">
            <Select value={type} onChange={(e) => setType(e.target.value as RequestType | '')} className="sm:w-48">
              <option value="">{t('requests.all_types')}</option>
              {REQUEST_TYPES.map((v) => <option key={v} value={v}>{t(`requests.types.${v}`)}</option>)}
            </Select>
            <Select value={status} onChange={(e) => setStatus(e.target.value as RequestStatus | '')} className="sm:w-40">
              <option value="">{t('requests.all_statuses')}</option>
              {(['pending', 'approved', 'rejected', 'cancelled'] as const).map((v) => <option key={v} value={v}>{t(`requests.status.${v}`)}</option>)}
            </Select>
            {tab !== 'mine' && (
              <div className="relative sm:w-56">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
                <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('requests.search')} className="pl-9" />
              </div>
            )}
          </div>
        )}
      </div>

      {tab === 'calendar' ? (
        <LeaveCalendar onOpen={setOpen} />
      ) : list.isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : list.error ? (
        <ErrorState message={errorMessage(list.error)} onRetry={() => list.refetch()} />
      ) : !list.data?.items.length ? (
        <Card>
          <EmptyState
            icon={<FileText className="size-6" />}
            title={t(tab === 'approvals' ? 'requests.empty_approvals' : 'requests.empty')}
            action={tab === 'mine' ? <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('requests.new')}</Button> : undefined}
          />
        </Card>
      ) : (
        <Card className={cn('overflow-hidden', list.isFetching && 'opacity-60')}>
          <ul className="divide-y divide-slate-100">
            {list.data.items.map((r) => (
              <RequestRow key={r.id} r={r} showRequester={tab !== 'mine'} onOpen={() => setOpen(r.id)} />
            ))}
          </ul>
          <Pagination page={list.data.page} pages={list.data.pages} total={list.data.total} onChange={setPage} />
        </Card>
      )}

      {deputy && <DeputyModal onClose={() => setDeputy(false)} />}
      {openId && <RequestModal id={openId} onClose={() => setOpen(null)} />}
      {creating && (
        <RequestForm
          onClose={() => setCreating(false)}
          onCreated={(id) => {
            setCreating(false)
            setTab('mine')
            setOpen(id)
          }}
        />
      )}
    </>
  )
}

function RequestRow({ r, showRequester, onOpen }: { r: EmployeeRequest; showRequester: boolean; onOpen: () => void }) {
  const { t } = useTranslation()
  const detail =
    r.start_date && r.end_date
      ? `${formatDate(r.start_date)} – ${formatDate(r.end_date)} · ${t('requests.days_count', { count: r.days ?? 0 })}`
      : r.amount
        ? formatMoney(r.amount, r.currency ?? 'UZS')
        : r.reason
  return (
    <li>
      <button type="button" onClick={onOpen} className="flex w-full items-center gap-4 px-4 py-3 text-left hover:bg-slate-50">
        {showRequester && <Avatar name={r.requester.full_name} size="sm" />}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium text-slate-900">{t(`requests.types.${r.type}`)}</span>
            {showRequester && <span className="text-sm text-slate-600">· {r.requester.full_name}</span>}
          </div>
          <div className="truncate text-sm text-slate-500">{detail}</div>
        </div>
        <div className="hidden text-right text-xs text-slate-500 sm:block">
          <div>{formatDateTime(r.created_at)}</div>
          {r.current_stage && <div>{t('requests.waiting_for', { stage: t(`requests.stages.${r.current_stage}`) })}</div>}
        </div>
        <div className="flex flex-col items-end gap-1">
          <Badge tone={STATUS_TONE[r.status]}>{t(`requests.status.${r.status}`)}</Badge>
          {r.can_decide && <Badge tone="blue">{t('requests.needs_you')}</Badge>}
        </div>
      </button>
    </li>
  )
}
