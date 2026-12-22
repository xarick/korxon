import { History, Pencil, RotateCcw, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'

import { useArticle, useArticleVersion, useArticleVersions, useDeleteArticle, useRestoreVersion } from '@/api/modules'
import { BackLink } from '@/components/content/BackLink'
import { Markdown } from '@/components/content/Markdown'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, confirm, Modal, PageHeader, Spinner } from '@/components/ui'
import { Attachments } from '@/features/attachments/Attachments'
import { useAudienceSummary } from '@/features/audience/audience'
import { attempt } from '@/lib/attempt'
import { cn, formatDateTime, localized } from '@/lib/utils'
import { useCan } from '@/stores/auth'

export default function ArticlePage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const manager = useCan()('knowledge.manage')
  const summary = useAudienceSummary()
  const query = useArticle(id)
  const remove = useDeleteArticle()
  const [history, setHistory] = useState(false)
  const a = query.data

  const onDelete = async () => {
    if (!a || !(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name: a.title }), confirmText: t('common.delete'), danger: true }))) return
    if (await attempt(() => remove.mutateAsync(a.id), t('common.deleted'))) navigate('/knowledge', { replace: true })
  }

  return (
    <>
      <BackLink to={a?.category ? `/knowledge?category=${a.category.id}` : '/knowledge'} label={a?.category ? localized(a.category.name_uz, a.category.name_ru) : t('knowledge.title')} />
      <QueryState query={query}>
        {a && (
          <div className="max-w-4xl">
            <PageHeader
              title={a.title}
              description={
                <span className="flex flex-wrap items-center gap-2">
                  {!a.is_published && <Badge tone="amber">{t('knowledge.draft')}</Badge>}
                  {[a.author?.full_name, t('knowledge.updated', { date: formatDateTime(a.updated_at) }), a.audience && !a.audience.all && summary(a.audience)].filter(Boolean).join(' · ')}
                </span>
              }
              actions={
                manager && (
                  <>
                    <Button variant="ghost" size="sm" icon={<History className="size-4" />} onClick={() => setHistory(true)}>{t('knowledge.versions')} ({a.version})</Button>
                    <Button variant="ghost" size="sm" className="hover:text-red-600" icon={<Trash2 className="size-4" />} onClick={onDelete}>{t('common.delete')}</Button>
                    <Button variant="secondary" size="sm" icon={<Pencil className="size-4" />} onClick={() => navigate(`/knowledge/${a.id}/edit`)}>{t('common.edit')}</Button>
                  </>
                )
              }
            />
            <Card className="px-6 py-6 sm:px-8"><Markdown>{a.body}</Markdown></Card>
            <Attachments owner="article" ownerId={a.id} className="mt-6" />
          </div>
        )}
      </QueryState>
      {history && a && <VersionsModal id={a.id} current={a.version} onClose={() => setHistory(false)} />}
    </>
  )
}

function VersionsModal({ id, current, onClose }: { id: number; current: number; onClose: () => void }) {
  const { t } = useTranslation()
  const { data: versions = [] } = useArticleVersions(id)
  const [selected, setSelected] = useState(current)
  const { data, isFetching } = useArticleVersion(id, selected)
  const restore = useRestoreVersion(id)

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={t('knowledge.versions')}
      footer={
        selected !== current && (
          <Button icon={<RotateCcw className="size-4" />} loading={restore.isPending} onClick={async () => (await attempt(() => restore.mutateAsync(selected), t('knowledge.restored'))) && onClose()}>
            {t('knowledge.restore')}
          </Button>
        )
      }
    >
      <div className="grid gap-4 sm:grid-cols-[14rem_1fr]">
        <ul className="max-h-96 space-y-1 overflow-y-auto">
          {versions.map((v) => (
            <li key={v.version}>
              <button type="button" onClick={() => setSelected(v.version)} className={cn('w-full rounded-lg px-3 py-2 text-left text-sm', v.version === selected ? 'bg-brand-50 text-brand-800' : 'hover:bg-slate-50')}>
                <span className="font-medium">#{v.version}{v.version === current && ` · ${t('knowledge.current')}`}</span>
                <span className="block text-xs text-slate-500">{formatDateTime(v.created_at)}</span>
                <span className="block truncate text-xs text-slate-500">{[v.editor?.full_name, v.comment].filter(Boolean).join(' — ')}</span>
              </button>
            </li>
          ))}
        </ul>
        <div className={cn('min-w-0 rounded-lg border border-slate-200 p-4', isFetching && 'opacity-60')}>
          {data ? <><h3 className="mb-3 text-lg font-semibold">{data.title}</h3><Markdown>{data.body}</Markdown></> : <Spinner />}
        </div>
      </div>
    </Modal>
  )
}
