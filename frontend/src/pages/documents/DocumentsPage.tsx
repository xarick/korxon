import { FileSignature, Plus } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { useDocuments } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { SearchBox } from '@/components/content/SearchBox'
import { Badge, Button, Card, PageHeader, Pagination, Select, Tabs } from '@/components/ui'
import { DOCUMENT_KINDS, DOCUMENT_STATUSES, DOCUMENT_TONE } from '@/features/documents/meta'
import { cn, formatDate } from '@/lib/utils'
import { useCan } from '@/stores/auth'

import { CreateDocumentModal } from './CreateDocumentModal'
import { DocumentView } from './DocumentView'
import { TemplatesTab } from './TemplatesTab'

type Tab = 'my' | 'all' | 'templates'

export default function DocumentsPage() {
  const { t } = useTranslation()
  const manager = useCan()('documents.manage')
  const [params, setParams] = useSearchParams()
  const [creating, setCreating] = useState(false)
  const openId = Number(params.get('open')) || null
  const requested = params.get('tab')
  const tab: Tab = manager && (requested === 'all' || requested === 'templates') ? requested : 'my'

  if (openId) return <DocumentView id={openId} back={tab === 'all' ? '/documents?tab=all' : '/documents'} />

  return (
    <>
      <PageHeader
        title={t('documents.title')}
        description={t('documents.subtitle')}
        actions={manager && <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('documents.add')}</Button>}
      />
      {manager && (
        <div className="mb-4">
          <Tabs<Tab>
            value={tab}
            onChange={(v) => setParams(v === 'my' ? {} : { tab: v }, { replace: true })}
            tabs={[
              { value: 'my', label: t('documents.tabs.my') },
              { value: 'all', label: t('documents.tabs.all') },
              { value: 'templates', label: t('documents.tabs.templates') },
            ]}
          />
        </div>
      )}
      {tab === 'templates' ? <TemplatesTab /> : <DocumentList key={tab} scope={tab} />}
      {creating && (
        <CreateDocumentModal
          onClose={() => setCreating(false)}
          onCreated={(ids) => {
            setCreating(false)
            setParams(ids.length === 1 ? { tab: 'all', open: String(ids[0]) } : { tab: 'all' })
          }}
        />
      )}
    </>
  )
}

function DocumentList({ scope }: { scope: 'my' | 'all' }) {
  const { t } = useTranslation()
  const [, setParams] = useSearchParams()
  const [filters, setFilters] = useState({ q: '', kind: '', status: '', page: 1 })
  const query = useDocuments({ scope, ...filters })
  const { data } = query
  const set = (patch: Partial<typeof filters>) => setFilters((f) => ({ ...f, page: 1, ...patch }))

  return (
    <>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <SearchBox className="sm:w-72" onChange={(q) => set({ q })} placeholder={t('documents.search')} />
        <Select className="sm:w-48" value={filters.kind} onChange={(e) => set({ kind: e.target.value })} aria-label={t('documents.kind')}>
          <option value="">{t('documents.all_kinds')}</option>
          {DOCUMENT_KINDS.map((k) => <option key={k} value={k}>{t(`documents.kinds.${k}`)}</option>)}
        </Select>
        {scope === 'all' && (
          <Select className="sm:w-48" value={filters.status} onChange={(e) => set({ status: e.target.value })} aria-label={t('common.status')}>
            <option value="">{t('documents.all_statuses')}</option>
            {DOCUMENT_STATUSES.map((s) => <option key={s} value={s}>{t(`documents.status.${s}`)}</option>)}
          </Select>
        )}
      </div>
      <QueryState query={query} empty={!data?.items.length && t('documents.empty')} icon={<FileSignature className="size-6" />}>
        <Card className={cn(query.isFetching && 'opacity-60')}>
          <ul className="divide-y divide-slate-100">
            {data?.items.map((d) => {
              const waiting = d.is_recipient && d.requires_ack && d.status === 'issued' && !d.acknowledged_at
              return (
                <li key={d.id}>
                  <button
                    type="button"
                    onClick={() => setParams(scope === 'all' ? { tab: 'all', open: String(d.id) } : { open: String(d.id) })}
                    className="flex w-full flex-wrap items-center gap-x-4 gap-y-1 px-5 py-3 text-left hover:bg-slate-50"
                  >
                    <span className="min-w-0 flex-1 basis-60">
                      <span className={cn('block truncate text-sm text-slate-900', waiting ? 'font-semibold' : 'font-medium')}>{d.title}</span>
                      <span className="block truncate text-xs text-slate-500">
                        {[t(`documents.kinds.${d.kind}`), d.number && `№ ${d.number}`, formatDate(d.doc_date), scope === 'all' && d.employee?.full_name].filter(Boolean).join(' · ')}
                      </span>
                    </span>
                    {scope === 'all' && d.requires_ack && d.status === 'issued' && (
                      <span className="text-xs text-slate-500 tabular-nums">{t('documents.ack_count', { done: d.acknowledged_count, total: d.recipients_count })}</span>
                    )}
                    {waiting && <Badge tone="red">{t('documents.ack_waiting')}</Badge>}
                    {scope === 'my' && d.acknowledged_at && <Badge tone="green">{t('documents.acked')}</Badge>}
                    {(scope === 'all' || d.status !== 'issued') && <Badge tone={DOCUMENT_TONE[d.status]}>{t(`documents.status.${d.status}`)}</Badge>}
                  </button>
                </li>
              )
            })}
          </ul>
          {data && <Pagination page={data.page} pages={data.pages} total={data.total} onChange={(page) => set({ page })} />}
        </Card>
      </QueryState>
    </>
  )
}
