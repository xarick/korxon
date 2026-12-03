import { AlertTriangle, CheckCheck, Clock, Megaphone, Pin, Plus, Search, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { useAnnouncements, useMarkAllAnnouncementsRead } from '@/api/resources'
import { Avatar, Badge, Button, Card, EmptyState, ErrorState, Input, PageHeader, Pagination, Spinner, Tabs } from '@/components/ui'
import { useAudienceSummary } from '@/features/audience/audience'
import { errorMessage } from '@/lib/api'
import { cn, formatDateTime } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Announcement } from '@/types/api'

import { AnnouncementEditor } from './AnnouncementEditor'
import { AnnouncementModal } from './AnnouncementModal'

export default function AnnouncementsPage() {
  const { t } = useTranslation()
  const can = useCan()
  const manager = can('announcements.manage')
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [manage, setManage] = useState(false)
  const [editing, setEditing] = useState<{ item?: Announcement } | null>(null)
  const openId = Number(params.get('open')) || null
  const { data, isLoading, isFetching, error, refetch } = useAnnouncements({ q, page, manage: manager && manage })
  const readAll = useMarkAllAnnouncementsRead()
  const summary = useAudienceSummary()

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  const setOpen = (id: number | null) =>
    setParams((p) => {
      if (id) p.set('open', String(id))
      else p.delete('open')
      return p
    })

  return (
    <>
      <PageHeader
        title={t('announcements.title')}
        description={t('announcements.subtitle')}
        actions={
          <>
            <Button variant="secondary" icon={<CheckCheck className="size-4" />} loading={readAll.isPending} onClick={() => readAll.mutate()}>
              {t('announcements.read_all')}
            </Button>
            {manager && <Button icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('announcements.add')}</Button>}
          </>
        }
      />

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        {manager && (
          <Tabs
            value={manage ? 'all' : 'feed'}
            onChange={(v) => {
              setManage(v === 'all')
              setPage(1)
            }}
            tabs={[
              { value: 'feed', label: t('announcements.feed') },
              { value: 'all', label: t('announcements.manage') },
            ]}
          />
        )}
        <div className="relative sm:ml-auto sm:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('common.search')} className="pl-9" />
        </div>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
      ) : error ? (
        <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
      ) : !data?.items.length ? (
        <Card>
          <EmptyState icon={<Megaphone className="size-6" />} title={q ? t('common.nothing_found') : t('announcements.empty')} />
        </Card>
      ) : (
        <div className={cn('space-y-3', isFetching && 'opacity-60')}>
          {data.items.map((a) => (
            <button key={a.id} type="button" onClick={() => setOpen(a.id)} className="block w-full text-left">
              <Card
                className={cn(
                  'relative p-5 transition-shadow hover:shadow-md',
                  a.is_important && 'border-red-200',
                  !a.is_read && 'bg-brand-50/30',
                  a.is_expired && 'opacity-60',
                )}
              >
                {!a.is_read && <span className="absolute top-6 left-2 size-2 rounded-full bg-brand-600" aria-label={t('announcements.unread')} />}
                <div className="flex items-start gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="mb-1 flex flex-wrap items-center gap-2">
                      {a.is_pinned && <Pin className="size-4 rotate-45 text-brand-600" aria-label={t('announcements.pinned')} />}
                      <h3 className={cn('text-base text-slate-900', a.is_read ? 'font-medium' : 'font-semibold')}>{a.title}</h3>
                      {a.is_important && (
                        <Badge tone="red">
                          <AlertTriangle className="mr-1 inline size-3" />
                          {t('announcements.important')}
                        </Badge>
                      )}
                      {a.is_expired && <Badge tone="gray">{t('announcements.expired')}</Badge>}
                    </div>
                    <p className="line-clamp-2 text-sm whitespace-pre-line text-slate-600">{a.body}</p>
                    <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                      {a.author && (
                        <span className="inline-flex items-center gap-1.5">
                          <Avatar name={a.author.full_name} size="sm" />
                          {a.author.full_name}
                        </span>
                      )}
                      <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{formatDateTime(a.created_at)}</span>
                      {a.audience && (
                        <span className="inline-flex items-center gap-1"><Users className="size-3.5" />{summary(a.audience)}</span>
                      )}
                      {a.read_count !== null && <span>{t('announcements.read_count', { count: a.read_count })}</span>}
                    </div>
                  </div>
                </div>
              </Card>
            </button>
          ))}
          <Card>
            <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
          </Card>
        </div>
      )}

      {openId && (
        <AnnouncementModal
          id={openId}
          onClose={() => setOpen(null)}
          onEdit={(item) => {
            setOpen(null)
            setEditing({ item })
          }}
        />
      )}
      {editing && <AnnouncementEditor item={editing.item} onClose={() => setEditing(null)} />}
    </>
  )
}
