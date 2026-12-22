import { BookOpen, Folder, Pencil, Pin, Plus, Settings2, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { useArticles, useDeleteKnowledgeCategory, useKnowledgeCategories, useSaveKnowledgeCategory } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { SearchBox } from '@/components/content/SearchBox'
import { Badge, Button, Card, confirm, Field, Input, Modal, PageHeader, Pagination } from '@/components/ui'
import { attempt } from '@/lib/attempt'
import { cn, formatDate, localized } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { KnowledgeCategory } from '@/types/modules'

export default function KnowledgePage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const manager = useCan()('knowledge.manage')
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [categoriesOpen, setCategoriesOpen] = useState(false)
  const category = params.get('category') ?? ''
  const { data: categories = [] } = useKnowledgeCategories()
  const query = useArticles({ q, category_id: category, page })
  const choose = (id: string) => {
    setPage(1)
    setParams(id ? { category: id } : {}, { replace: true })
  }

  return (
    <>
      <PageHeader
        title={t('knowledge.title')}
        description={t('knowledge.subtitle')}
        actions={
          manager && (
            <>
              <Button variant="secondary" icon={<Settings2 className="size-4" />} onClick={() => setCategoriesOpen(true)}>{t('knowledge.categories')}</Button>
              <Button icon={<Plus className="size-4" />} onClick={() => navigate(`/knowledge/new${category ? `?category=${category}` : ''}`)}>{t('knowledge.add')}</Button>
            </>
          )
        }
      />
      <SearchBox
        className="mb-4 max-w-2xl"
        placeholder={t('knowledge.search')}
        onChange={(value) => {
          setQ(value)
          setPage(1)
        }}
      />
      <div className="grid gap-6 lg:grid-cols-[15rem_1fr]">
        <nav className="flex gap-1 overflow-x-auto lg:flex-col" aria-label={t('knowledge.categories')}>
          {[{ id: '', name: t('common.all'), count: null as number | null }, ...categories.map((c) => ({ id: String(c.id), name: localized(c.name_uz, c.name_ru), count: c.articles_count as number | null }))].map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => choose(c.id)}
              className={cn('flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium', category === c.id ? 'bg-brand-50 text-brand-800' : 'text-slate-600 hover:bg-slate-100')}
            >
              <Folder className="size-4 shrink-0" />
              <span className="flex-1 whitespace-nowrap lg:whitespace-normal">{c.name}</span>
              {c.count !== null && <span className="text-xs text-slate-400">{c.count}</span>}
            </button>
          ))}
        </nav>
        <div className="min-w-0">
          <QueryState query={query} empty={!query.data?.items.length && (q ? t('common.nothing_found') : t('knowledge.empty'))} icon={<BookOpen className="size-6" />}>
            <Card className={cn(query.isFetching && 'opacity-60')}>
              <ul className="divide-y divide-slate-100">
                {query.data?.items.map((a) => (
                  <li key={a.id}>
                    <Link to={`/knowledge/${a.id}`} className="block px-5 py-4 hover:bg-slate-50">
                      <span className="flex flex-wrap items-center gap-2">
                        {a.is_pinned && <Pin className="size-4 rotate-45 text-brand-600" />}
                        <span className="font-medium text-slate-900">{a.title}</span>
                        {!a.is_published && <Badge tone="amber">{t('knowledge.draft')}</Badge>}
                      </span>
                      <span className="mt-1 line-clamp-2 block text-sm text-slate-600">{a.snippet}</span>
                      <span className="mt-1 block text-xs text-slate-500">
                        {[a.category && localized(a.category.name_uz, a.category.name_ru), t('knowledge.updated', { date: formatDate(a.updated_at) })].filter(Boolean).join(' · ')}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
              {query.data && <Pagination page={query.data.page} pages={query.data.pages} total={query.data.total} onChange={setPage} />}
            </Card>
          </QueryState>
        </div>
      </div>
      {categoriesOpen && <CategoriesModal items={categories} onClose={() => setCategoriesOpen(false)} />}
    </>
  )
}

function CategoriesModal({ items, onClose }: { items: KnowledgeCategory[]; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveKnowledgeCategory()
  const remove = useDeleteKnowledgeCategory()
  const empty = { id: null as number | null, uz: '', ru: '', order: 0 }
  const [form, setForm] = useState(empty)

  const submit = async () => {
    const data = { name_uz: form.uz, name_ru: form.ru || null, sort_order: form.order }
    if (await attempt(() => save.mutateAsync({ id: form.id, data }), t('common.saved'))) setForm(empty)
  }
  const onDelete = async (c: KnowledgeCategory) => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('knowledge.delete_category', { name: localized(c.name_uz, c.name_ru) }), confirmText: t('common.delete'), danger: true }))) return
    await attempt(() => remove.mutateAsync(c.id), t('common.deleted'))
  }

  return (
    <Modal open onClose={onClose} title={t('knowledge.categories')} size="lg">
      <ul className="mb-4 divide-y divide-slate-100 rounded-lg border border-slate-200">
        {items.map((c) => (
          <li key={c.id} className="flex items-center gap-2 px-4 py-2 text-sm">
            <span className="flex-1">{localized(c.name_uz, c.name_ru)} <span className="text-slate-400">({c.articles_count})</span></span>
            <Button variant="ghost" size="icon" aria-label={t('common.edit')} onClick={() => setForm({ id: c.id, uz: c.name_uz, ru: c.name_ru ?? '', order: c.sort_order })}><Pencil className="size-4" /></Button>
            <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('common.delete')} onClick={() => onDelete(c)}><Trash2 className="size-4" /></Button>
          </li>
        ))}
        {!items.length && <li className="px-4 py-3 text-sm text-slate-500">{t('common.empty')}</li>}
      </ul>
      <div className="grid gap-3 sm:grid-cols-[1fr_1fr_6rem]">
        <Field label={t('common.name_uz')} required><Input value={form.uz} onChange={(e) => setForm({ ...form, uz: e.target.value })} maxLength={100} /></Field>
        <Field label={t('common.name_ru')}><Input value={form.ru} onChange={(e) => setForm({ ...form, ru: e.target.value })} maxLength={100} /></Field>
        <Field label={t('common.sort_order')}><Input type="number" value={form.order} onChange={(e) => setForm({ ...form, order: Number(e.target.value) })} /></Field>
      </div>
      <div className="mt-4 flex justify-end gap-2">
        {form.id && <Button variant="secondary" onClick={() => setForm(empty)}>{t('common.cancel')}</Button>}
        <Button loading={save.isPending} disabled={!form.uz.trim()} onClick={submit}>{form.id ? t('common.save') : t('common.add')}</Button>
      </div>
    </Modal>
  )
}
