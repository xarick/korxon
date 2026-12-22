import { ChevronDown, ChevronRight, History, Search } from 'lucide-react'
import { Fragment, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { useAuditLog } from '@/api/resources'
import { Badge, Card, EmptyState, ErrorState, Input, PageHeader, Pagination, Select, Spinner, type Tone } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, formatDateTime } from '@/lib/utils'
import type { AuditAction, AuditEntry } from '@/types/api'

const ACTIONS: AuditAction[] = ['create', 'update', 'delete', 'login', 'login_failed', 'password_reset']
const ACTION_TONE: Record<AuditAction, Tone> = {
  create: 'green',
  update: 'blue',
  delete: 'red',
  login: 'gray',
  login_failed: 'amber',
  password_reset: 'amber',
}
// Backend'dagi AUDITED_TABLES
const ENTITY_TYPES = [
  'employees',
  'users',
  'roles',
  'user_groups',
  'user_permissions',
  'organization',
  'branches',
  'departments',
  'positions',
  'tasks',
  'projects',
  'announcements',
  'assessments',
  'candidates',
  'vacancies',
  'interviews',
  'surveys',
  'employee_requests',
  'approval_delegations',
  'vacation_adjustments',
  'assets',
  'booking_resources',
  'bookings',
  'attendance',
  'calendar_days',
  'document_templates',
  'documents',
  'onboarding_templates',
  'onboarding_processes',
  'knowledge_categories',
  'knowledge_articles',
  'helpdesk_categories',
  'helpdesk_tickets',
  'courses',
  'warehouses',
  'warehouse_products',
  'stock_movements',
]
// Qaysi maydon nomlari qaysi bo'lim tarjimasida
const FIELD_NAMESPACES: Record<string, string> = {
  employees: 'employees.fields',
  assets: 'assets.fields',
  attendance: 'attendance.audit_fields',
  calendar_days: 'attendance.audit_fields',
}
const ENTITY_LINKS: Record<string, (id: number) => string> = {
  employees: (id) => `/employees/${id}`,
  assets: (id) => `/assets/${id}`,
  surveys: (id) => `/surveys/${id}`,
  assessments: (id) => `/tests/manage/${id}`,
}

export default function AuditPage() {
  const { t } = useTranslation()
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [action, setAction] = useState<AuditAction | ''>('')
  const [entityType, setEntityType] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [page, setPage] = useState(1)
  const [expanded, setExpanded] = useState<number | null>(null)
  const { data, isLoading, isFetching, error, refetch } = useAuditLog({
    q,
    action,
    entity_type: entityType,
    date_from: dateFrom,
    date_to: dateTo,
    page,
  })

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  const filter = <T,>(set: (v: T) => void) => (value: T) => {
    set(value)
    setPage(1)
  }

  return (
    <>
      <PageHeader title={t('audit.title')} description={t('audit.subtitle')} />
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-[1fr_11rem_12rem_9.5rem_9.5rem]">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('audit.search')} className="pl-9" />
        </div>
        <Select value={action} onChange={(e) => filter(setAction)(e.target.value as AuditAction | '')}>
          <option value="">{t('audit.all_actions')}</option>
          {ACTIONS.map((a) => <option key={a} value={a}>{t(`audit.actions.${a}`)}</option>)}
        </Select>
        <Select value={entityType} onChange={(e) => filter(setEntityType)(e.target.value)}>
          <option value="">{t('audit.all_entities')}</option>
          {ENTITY_TYPES.map((e) => <option key={e} value={e}>{t(`audit.entities.${e}`)}</option>)}
        </Select>
        <Input type="date" value={dateFrom} onChange={(e) => filter(setDateFrom)(e.target.value)} aria-label={t('audit.date_from')} title={t('audit.date_from')} />
        <Input type="date" value={dateTo} onChange={(e) => filter(setDateTo)(e.target.value)} aria-label={t('audit.date_to')} title={t('audit.date_to')} />
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data?.items.length ? (
        <Card><EmptyState icon={<History className="size-6" />} title={t('audit.empty')} /></Card>
      ) : (
        <Card className={cn('overflow-hidden', isFetching && 'opacity-60')}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs font-medium text-slate-500">
                <tr>
                  <th className="w-8 px-3 py-3" />
                  <th className="px-3 py-3">{t('audit.when')}</th>
                  <th className="px-3 py-3">{t('audit.who')}</th>
                  <th className="px-3 py-3">{t('audit.action')}</th>
                  <th className="px-3 py-3">{t('audit.object')}</th>
                  <th className="px-3 py-3">IP</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((e) => {
                  const open = expanded === e.id
                  const fields = Object.keys(e.changes ?? {})
                  return (
                    <Fragment key={e.id}>
                      <tr
                        className={cn(fields.length && 'cursor-pointer hover:bg-slate-50', open && 'bg-slate-50')}
                        onClick={() => fields.length && setExpanded(open ? null : e.id)}
                      >
                        <td className="px-3 py-2.5 text-slate-400">
                          {fields.length > 0 && (open ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />)}
                        </td>
                        <td className="px-3 py-2.5 whitespace-nowrap text-slate-600">{formatDateTime(e.created_at)}</td>
                        <td className="px-3 py-2.5 text-slate-900">{e.actor_name ?? <span className="text-slate-400">—</span>}</td>
                        <td className="px-3 py-2.5"><Badge tone={ACTION_TONE[e.action] ?? 'gray'}>{t(`audit.actions.${e.action}`)}</Badge></td>
                        <td className="px-3 py-2.5">
                          <EntityCell entry={e} />
                          {e.action === 'update' && fields.length > 0 && (
                            <div className="mt-0.5 truncate text-xs text-slate-500">{fields.map((f) => fieldLabel(t, e.entity_type, f)).join(', ')}</div>
                          )}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-xs text-slate-500" title={e.user_agent ?? undefined}>{e.ip}</td>
                      </tr>
                      {open && (
                        <tr className="bg-slate-50">
                          <td />
                          <td colSpan={5} className="px-3 pb-4">
                            <Changes entry={e} />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>
          <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
        </Card>
      )}
    </>
  )
}

type T = ReturnType<typeof useTranslation>['t']

function fieldLabel(t: T, entityType: string | null, field: string) {
  const ns = entityType ? FIELD_NAMESPACES[entityType] : undefined
  return ns ? t(`${ns}.${field}`, { defaultValue: field }) : field
}

function EntityCell({ entry }: { entry: AuditEntry }) {
  const { t } = useTranslation()
  if (!entry.entity_type) return <span className="text-slate-700">{entry.entity_label}</span>
  const link = entry.entity_id && entry.action !== 'delete' ? ENTITY_LINKS[entry.entity_type]?.(entry.entity_id) : undefined
  const label = entry.entity_label ?? `#${entry.entity_id}`
  return (
    <span>
      <span className="text-slate-500">{t(`audit.entities.${entry.entity_type}`, { defaultValue: entry.entity_type })}: </span>
      {link ? (
        <Link to={link} className="text-brand-700 hover:underline" onClick={(ev) => ev.stopPropagation()}>{label}</Link>
      ) : (
        <span className="text-slate-900">{label}</span>
      )}
    </span>
  )
}

function show(value: unknown) {
  if (value === null || value === undefined || value === '') return <span className="text-slate-400">—</span>
  if (typeof value === 'boolean') return value ? '✓' : '✗'
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}

function Changes({ entry }: { entry: AuditEntry }) {
  const { t } = useTranslation()
  const created = entry.action === 'create'
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <table className="w-full text-xs">
        <thead className="bg-slate-50 text-left text-slate-500">
          <tr>
            <th className="w-1/4 px-3 py-2 font-medium">{t('audit.field')}</th>
            {!created && <th className="px-3 py-2 font-medium">{t('audit.old')}</th>}
            <th className="px-3 py-2 font-medium">{created ? t('audit.value') : t('audit.new')}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {Object.entries(entry.changes ?? {}).map(([field, [oldValue, newValue]]) => (
            <tr key={field}>
              <td className="px-3 py-1.5 text-slate-600">{fieldLabel(t, entry.entity_type, field)}</td>
              {!created && <td className="px-3 py-1.5 break-all text-red-700">{show(oldValue)}</td>}
              <td className="px-3 py-1.5 break-all text-green-700">{show(newValue)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
