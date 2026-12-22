import { KeyRound, Plus, Search, UserSearch } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { useCandidates, useVacancies } from '@/api/resources'
import { Avatar, Badge, Button, Card, EmptyState, ErrorState, Input, PageHeader, Pagination, Select, Spinner, Tabs } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatDate, formatDateTime } from '@/lib/utils'
import type { CandidateStatus } from '@/types/api'

import { CandidateForm } from './CandidateForm'
import { CandidateModal } from './CandidateModal'
import { CANDIDATE_STATUSES, CANDIDATE_TONE } from './meta'
import { VacanciesTab } from './VacanciesTab'

export default function CandidatesPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'vacancies' ? 'vacancies' : 'candidates'
  return (
    <>
      <PageHeader title={t('candidates.title')} description={t('candidates.subtitle')} />
      <Tabs
        value={tab}
        onChange={(v) => setParams(v === 'vacancies' ? { tab: v } : {})}
        tabs={[
          { value: 'candidates', label: t('candidates.title') },
          { value: 'vacancies', label: t('candidates.vacancies') },
        ]}
      />
      {tab === 'vacancies' ? <VacanciesTab onShow={(id) => setParams({ vacancy: String(id) })} /> : <CandidatesTab />}
    </>
  )
}

function CandidatesTab() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [status, setStatus] = useState<CandidateStatus | ''>('')
  const [page, setPage] = useState(1)
  const [creating, setCreating] = useState(false)
  const openId = Number(params.get('open')) || null
  const vacancyId = Number(params.get('vacancy')) || ''
  const { data: vacancies = [] } = useVacancies()
  const { data, isLoading, isFetching, error, refetch } = useCandidates({ q, status, vacancy_id: vacancyId, page })

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  const open = (id: number | null) =>
    setParams((p) => {
      if (id) p.set('open', String(id))
      else p.delete('open')
      return p
    })

  return (
    <>
      <Card>
        <div className="grid gap-3 border-b border-slate-100 p-4 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_auto]">
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('candidates.search')} className="pl-9" />
          </div>
          <Select value={status} onChange={(e) => { setStatus(e.target.value as CandidateStatus | ''); setPage(1) }}>
            <option value="">{t('common.all')}</option>
            {CANDIDATE_STATUSES.map((s) => <option key={s} value={s}>{t(`candidates.status.${s}`)}</option>)}
          </Select>
          <Select
            value={vacancyId}
            aria-label={t('candidates.vacancy')}
            onChange={(e) => {
              setParams((p) => {
                if (e.target.value) p.set('vacancy', e.target.value)
                else p.delete('vacancy')
                return p
              })
              setPage(1)
            }}
          >
            <option value="">{t('candidates.all_vacancies')}</option>
            {vacancies.map((v) => <option key={v.id} value={v.id}>{v.title}</option>)}
          </Select>
          <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('candidates.add')}</Button>
        </div>
        {isLoading ? (
          <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
        ) : error ? (
          <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
        ) : !data?.items.length ? (
          <EmptyState
            icon={<UserSearch className="size-6" />}
            title={q || status || vacancyId ? t('common.nothing_found') : t('candidates.empty')}
            description={q || status || vacancyId ? undefined : t('candidates.empty_hint')}
          />
        ) : (
          <div className={isFetching ? 'opacity-60' : undefined}>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-100 text-sm">
                <thead className="bg-slate-50/60 text-left text-xs font-medium tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="px-4 py-3">{t('candidates.full_name')}</th>
                    <th className="px-4 py-3">{t('common.status')}</th>
                    <th className="hidden px-4 py-3 md:table-cell">{t('candidates.tests')}</th>
                    <th className="hidden px-4 py-3 lg:table-cell">{t('candidates.access')}</th>
                    <th className="hidden px-4 py-3 sm:table-cell">{t('candidates.created')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((c) => (
                    <tr key={c.id} className="cursor-pointer hover:bg-slate-50" onClick={() => open(c.id)}>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-3">
                          <Avatar name={c.full_name} size="sm" />
                          <div className="min-w-0">
                            <p className="truncate font-medium text-slate-900">{c.full_name}</p>
                            <p className="truncate text-xs text-slate-500">{c.vacancy?.title || c.position_title || [c.phone, c.email].filter(Boolean).join(' · ')}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3"><Badge tone={CANDIDATE_TONE[c.status]}>{t(`candidates.status.${c.status}`)}</Badge></td>
                      <td className="hidden px-4 py-3 text-slate-600 tabular-nums md:table-cell">{c.finished_count}/{c.assigned_count}</td>
                      <td className="hidden px-4 py-3 lg:table-cell">
                        {c.access_active ? (
                          <span className="inline-flex items-center gap-1.5 text-emerald-700">
                            <KeyRound className="size-3.5" />
                            {t('candidates.until', { date: formatDateTime(c.access_expires_at) })}
                          </span>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="hidden px-4 py-3 text-slate-600 sm:table-cell">{formatDate(c.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
          </div>
        )}
      </Card>
      {creating && <CandidateForm vacancyId={vacancyId || undefined} onClose={() => setCreating(false)} onSaved={(id) => open(id)} />}
      {openId && <CandidateModal id={openId} onClose={() => open(null)} />}
    </>
  )
}
