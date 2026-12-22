import { AlertTriangle, LifeBuoy, Plus, Star } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'

import { useHelpdeskAccess, useHelpdeskCategories, useHelpdeskStats, useTickets } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { SearchBox } from '@/components/content/SearchBox'
import { Badge, Button, Card, PageHeader, Pagination, Select, Tabs } from '@/components/ui'
import { TICKET_PRIORITY_TONE, TICKET_STATUS_TONE, TICKET_STATUSES } from '@/features/helpdesk/meta'
import { cn, formatDateTime, localized } from '@/lib/utils'

import { CategoriesTab } from './CategoriesTab'
import { CreateTicketModal } from './CreateTicketModal'

type Tab = 'my' | 'queue' | 'categories'

export default function HelpdeskPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const [creating, setCreating] = useState(false)
  const { data: access } = useHelpdeskAccess()
  const requested = params.get('tab')
  const tab: Tab = requested === 'queue' && access?.is_agent ? 'queue' : requested === 'categories' && access?.can_manage ? 'categories' : 'my'

  return (
    <>
      <PageHeader
        title={t('helpdesk.title')}
        description={t('helpdesk.subtitle')}
        actions={<Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('helpdesk.add')}</Button>}
      />
      {access?.is_agent && (
        <div className="mb-4">
          <Tabs<Tab>
            value={tab}
            onChange={(v) => setParams(v === 'my' ? {} : { tab: v }, { replace: true })}
            tabs={[
              { value: 'my', label: t('helpdesk.tabs.my') },
              { value: 'queue', label: t('helpdesk.tabs.queue') },
              ...(access.can_manage ? [{ value: 'categories' as const, label: t('helpdesk.tabs.categories') }] : []),
            ]}
          />
        </div>
      )}
      {tab === 'queue' && <Stats />}
      {tab === 'categories' ? <CategoriesTab /> : <Tickets key={tab} scope={tab} />}
      {creating && <CreateTicketModal onClose={() => setCreating(false)} />}
    </>
  )
}

function Stats() {
  const { t } = useTranslation()
  const { data } = useHelpdeskStats(true)
  if (!data) return null
  const items = [
    [t('helpdesk.stats.open'), data.open],
    [t('helpdesk.stats.unassigned'), data.unassigned],
    [t('helpdesk.stats.overdue'), data.overdue],
    [t('helpdesk.stats.resolved'), data.resolved_30d],
    [t('helpdesk.stats.avg_hours'), data.avg_hours ?? '—'],
    [t('helpdesk.stats.avg_rating'), data.avg_rating ?? '—'],
  ]
  return (
    <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
      {items.map(([label, value]) => (
        <Card key={label} className="p-4">
          <p className="text-xl font-semibold text-slate-900 tabular-nums">{value}</p>
          <p className="text-xs text-slate-500">{label}</p>
        </Card>
      ))}
    </div>
  )
}

function Tickets({ scope }: { scope: 'my' | 'queue' }) {
  const { t } = useTranslation()
  const { data: categories = [] } = useHelpdeskCategories()
  const [filters, setFilters] = useState({ q: '', status: scope === 'queue' ? 'open' : '', category_id: '', assigned: '', page: 1 })
  const query = useTickets({ scope, ...filters })
  const { data } = query
  const set = (patch: Partial<typeof filters>) => setFilters((f) => ({ ...f, page: 1, ...patch }))

  return (
    <>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
        <SearchBox className="sm:w-64" onChange={(q) => set({ q })} placeholder={t('helpdesk.search')} />
        <Select className="sm:w-44" value={filters.status} onChange={(e) => set({ status: e.target.value })} aria-label={t('common.status')}>
          <option value="">{t('helpdesk.all_statuses')}</option>
          <option value="open">{t('helpdesk.open')}</option>
          {TICKET_STATUSES.map((s) => <option key={s} value={s}>{t(`helpdesk.status.${s}`)}</option>)}
        </Select>
        {scope === 'queue' && (
          <>
            <Select className="sm:w-48" value={filters.category_id} onChange={(e) => set({ category_id: e.target.value })} aria-label={t('helpdesk.category')}>
              <option value="">{t('helpdesk.all_categories')}</option>
              {categories.map((c) => <option key={c.id} value={c.id}>{localized(c.name_uz, c.name_ru)}</option>)}
            </Select>
            <Select className="sm:w-44" value={filters.assigned} onChange={(e) => set({ assigned: e.target.value })} aria-label={t('helpdesk.assignee')}>
              <option value="">{t('helpdesk.anyone')}</option>
              <option value="me">{t('helpdesk.assigned_me')}</option>
              <option value="none">{t('helpdesk.unassigned')}</option>
            </Select>
          </>
        )}
      </div>
      <QueryState query={query} empty={!data?.items.length && t('helpdesk.empty')} icon={<LifeBuoy className="size-6" />}>
        <Card className={cn(query.isFetching && 'opacity-60')}>
          <ul className="divide-y divide-slate-100">
            {data?.items.map((x) => (
              <li key={x.id}>
                <Link to={`/helpdesk/${x.id}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-5 py-3 hover:bg-slate-50">
                  <span className="w-12 shrink-0 font-mono text-xs text-slate-400">#{x.id}</span>
                  <span className="min-w-0 flex-1 basis-56">
                    <span className="block truncate text-sm font-medium text-slate-900">{x.title}</span>
                    <span className="block truncate text-xs text-slate-500">
                      {[localized(x.category.name_uz, x.category.name_ru), scope === 'queue' && x.requester?.full_name, formatDateTime(x.created_at)].filter(Boolean).join(' · ')}
                    </span>
                  </span>
                  {x.is_overdue && <span className="inline-flex items-center gap-1 text-xs font-medium text-red-600"><AlertTriangle className="size-3.5" />{t('helpdesk.overdue')}</span>}
                  {x.rating && <span className="inline-flex items-center gap-0.5 text-xs text-amber-600"><Star className="size-3.5 fill-current" />{x.rating}</span>}
                  {scope === 'queue' && <span className="text-xs text-slate-500">{x.assignee?.full_name ?? t('helpdesk.unassigned')}</span>}
                  {x.priority !== 'normal' && <Badge tone={TICKET_PRIORITY_TONE[x.priority]}>{t(`helpdesk.priority.${x.priority}`)}</Badge>}
                  <Badge tone={TICKET_STATUS_TONE[x.status]}>{t(`helpdesk.status.${x.status}`)}</Badge>
                </Link>
              </li>
            ))}
          </ul>
          {data && <Pagination page={data.page} pages={data.pages} total={data.total} onChange={(page) => set({ page })} />}
        </Card>
      </QueryState>
    </>
  )
}
