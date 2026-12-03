import { Package, Plus, Printer, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'

import { useAssets, useAssetSummary } from '@/api/resources'
import { Badge, Button, Card, Checkbox, EmptyState, ErrorState, Input, PageHeader, Pagination, Select, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, formatMoney } from '@/lib/utils'
import type { AssetCategory, AssetStatus } from '@/types/api'

import { AssetForm } from './AssetForm'
import { ASSET_CATEGORIES, ASSET_STATUS_TONE, ASSET_STATUSES } from './meta'

export default function AssetsPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [category, setCategory] = useState<AssetCategory | ''>('')
  const [status, setStatus] = useState<AssetStatus | ''>('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [creating, setCreating] = useState(false)
  const { data, isLoading, isFetching, error, refetch } = useAssets({ q, category, status, page })
  const { data: summary } = useAssetSummary()

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  const toggle = (id: number) =>
    setSelected((s) => {
      const next = new Set(s)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  const pageIds = data?.items.map((a) => a.id) ?? []
  const allSelected = pageIds.length > 0 && pageIds.every((id) => selected.has(id))
  const toggleAll = () =>
    setSelected((s) => {
      const next = new Set(s)
      for (const id of pageIds) {
        if (allSelected) next.delete(id)
        else next.add(id)
      }
      return next
    })
  const printLabels = () => window.open(`/assets/labels?ids=${[...selected].join(',')}`, '_blank')

  return (
    <>
      <PageHeader
        title={t('assets.title')}
        description={t('assets.subtitle')}
        actions={
          <>
            <Button variant="secondary" icon={<Printer className="size-4" />} disabled={!selected.size} onClick={printLabels}>
              {t('assets.print_labels')}{selected.size ? ` (${selected.size})` : ''}
            </Button>
            <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('assets.add')}</Button>
          </>
        }
      />

      {summary && (
        <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-5">
          <Card className="p-4">
            <div className="text-xs text-slate-500">{t('assets.total')}</div>
            <div className="mt-1 text-2xl font-semibold text-slate-900">{summary.total}</div>
          </Card>
          {(['in_use', 'in_stock', 'repair'] as const).map((s) => (
            <button key={s} type="button" onClick={() => setStatus(status === s ? '' : s)} className="text-left">
              <Card className={cn('p-4 transition-shadow hover:shadow-md', status === s && 'ring-2 ring-brand-500')}>
                <div className="text-xs text-slate-500">{t(`assets.statuses.${s}`)}</div>
                <div className="mt-1 text-2xl font-semibold text-slate-900">{summary.by_status[s] ?? 0}</div>
              </Card>
            </button>
          ))}
          <Card className="p-4">
            <div className="text-xs text-slate-500">{t('assets.value')}</div>
            <div className="mt-1 text-lg font-semibold text-slate-900">
              {Object.entries(summary.value).map(([currency, total]) => <div key={currency}>{formatMoney(total, currency)}</div>)}
              {!Object.keys(summary.value).length && '—'}
            </div>
            {summary.warranty_expiring > 0 && <div className="mt-1 text-xs text-amber-600">{t('assets.warranty_expiring', { count: summary.warranty_expiring })}</div>}
          </Card>
        </div>
      )}

      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative sm:flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('assets.search')} className="pl-9" />
        </div>
        <Select value={category} onChange={(e) => { setCategory(e.target.value as AssetCategory | ''); setPage(1) }} className="sm:w-48">
          <option value="">{t('assets.all_categories')}</option>
          {ASSET_CATEGORIES.map((c) => <option key={c} value={c}>{t(`assets.categories.${c}`)}</option>)}
        </Select>
        <Select value={status} onChange={(e) => { setStatus(e.target.value as AssetStatus | ''); setPage(1) }} className="sm:w-44">
          <option value="">{t('assets.all_statuses')}</option>
          {ASSET_STATUSES.map((s) => <option key={s} value={s}>{t(`assets.statuses.${s}`)}</option>)}
        </Select>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data?.items.length ? (
        <Card>
          <EmptyState
            icon={<Package className="size-6" />}
            title={q || category || status ? t('common.nothing_found') : t('assets.empty')}
            action={<Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('assets.add')}</Button>}
          />
        </Card>
      ) : (
        <Card className={cn('overflow-hidden', isFetching && 'opacity-60')}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs font-medium text-slate-500">
                <tr>
                  <th className="w-10 px-4 py-3"><Checkbox label="" checked={allSelected} onChange={toggleAll} aria-label={t('common.all')} /></th>
                  <th className="px-4 py-3">{t('assets.fields.inventory_number')}</th>
                  <th className="px-4 py-3">{t('assets.fields.name')}</th>
                  <th className="px-4 py-3">{t('assets.fields.category')}</th>
                  <th className="px-4 py-3">{t('assets.holder')}</th>
                  <th className="px-4 py-3">{t('common.status')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((a) => (
                  <tr key={a.id} className="cursor-pointer hover:bg-slate-50" onClick={() => navigate(`/assets/${a.id}`)}>
                    <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                      <Checkbox label="" checked={selected.has(a.id)} onChange={() => toggle(a.id)} aria-label={a.inventory_number} />
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">{a.inventory_number}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{a.name}</div>
                      {(a.brand || a.serial_number) && (
                        <div className="text-xs text-slate-500">{[a.brand, a.model, a.serial_number && `S/N ${a.serial_number}`].filter(Boolean).join(' · ')}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-600">{t(`assets.categories.${a.category}`)}</td>
                    <td className="px-4 py-3 text-slate-700">{a.holder?.full_name ?? <span className="text-slate-400">{a.location ?? '—'}</span>}</td>
                    <td className="px-4 py-3"><Badge tone={ASSET_STATUS_TONE[a.status]}>{t(`assets.statuses.${a.status}`)}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
        </Card>
      )}

      {creating && (
        <AssetForm
          onClose={() => setCreating(false)}
          onSaved={(a) => {
            setCreating(false)
            navigate(`/assets/${a.id}`)
          }}
        />
      )}
    </>
  )
}
