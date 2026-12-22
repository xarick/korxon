import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams, useSearchParams } from 'react-router'

import { useArticle, useKnowledgeCategories, useSaveArticle } from '@/api/modules'
import { BackLink } from '@/components/content/BackLink'
import { MarkdownEditor } from '@/components/content/MarkdownEditor'
import { QueryState } from '@/components/content/QueryState'
import { Button, Card, Checkbox, Field, Input, PageHeader, Select } from '@/components/ui'
import { audienceFrom, audiencePayload } from '@/features/audience/audience'
import { AudiencePicker } from '@/features/audience/AudiencePicker'
import { attempt } from '@/lib/attempt'
import { localized } from '@/lib/utils'
import type { ArticleDetail } from '@/types/modules'

export default function ArticleEditorPage() {
  const id = Number(useParams().id) || null
  const query = useArticle(id ?? 0, id !== null)
  if (!id) return <Editor />
  return <QueryState query={query}>{query.data && <Editor key={query.data.id} item={query.data} />}</QueryState>
}

function Editor({ item }: { item?: ArticleDetail }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const { data: categories = [] } = useKnowledgeCategories()
  const save = useSaveArticle()
  // Tahrir shu versiyadan boshlandi: fonda yangilansa ham o'zgarmaydi (ziddiyat serverda aniqlanadi)
  const [base] = useState(item?.version ?? null)
  const [title, setTitle] = useState(item?.title ?? '')
  const [body, setBody] = useState(item?.body ?? '')
  const [category, setCategory] = useState(item ? String(item.category?.id ?? '') : (params.get('category') ?? ''))
  const [published, setPublished] = useState(item?.is_published ?? true)
  const [pinned, setPinned] = useState(item?.is_pinned ?? false)
  const [comment, setComment] = useState('')
  const [audience, setAudience] = useState(audienceFrom(item?.audience))
  const back = item ? `/knowledge/${item.id}` : '/knowledge'

  const submit = async () => {
    const done = await attempt(
      () =>
        save.mutateAsync({
          id: item?.id,
          data: { title, body, category_id: Number(category) || null, is_published: published, is_pinned: pinned, audience: audiencePayload(audience), comment: comment || null, base_version: base },
        }),
      t('common.saved'),
    )
    if (done) navigate(`/knowledge/${done.data.id}`, { replace: true })
  }

  return (
    <>
      <BackLink to={back} label={item?.title ?? t('knowledge.title')} />
      <PageHeader
        title={item ? t('knowledge.edit') : t('knowledge.add')}
        actions={
          <>
            <Button variant="secondary" onClick={() => navigate(back)}>{t('common.cancel')}</Button>
            <Button loading={save.isPending} disabled={!title.trim() || !body.trim()} onClick={submit}>{t('common.save')}</Button>
          </>
        }
      />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="space-y-4 p-5 lg:col-span-2">
          <Field label={t('knowledge.field_title')} required><Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} autoFocus={!item} /></Field>
          <MarkdownEditor value={body} onChange={setBody} rows={20} />
        </Card>
        <Card className="h-fit space-y-4 p-5">
          <Field label={t('knowledge.category')}>
            <Select value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">{t('common.not_selected')}</option>
              {categories.map((c) => <option key={c.id} value={c.id}>{localized(c.name_uz, c.name_ru)}</option>)}
            </Select>
          </Field>
          <Checkbox label={t('knowledge.published')} checked={published} onChange={(e) => setPublished(e.target.checked)} />
          <div><Checkbox label={t('knowledge.pinned')} checked={pinned} onChange={(e) => setPinned(e.target.checked)} /></div>
          {item && <Field label={t('knowledge.comment')} hint={t('knowledge.comment_hint')}><Input value={comment} onChange={(e) => setComment(e.target.value)} maxLength={255} /></Field>}
          <Field label={t('audience.title')}><AudiencePicker value={audience} onChange={setAudience} /></Field>
        </Card>
      </div>
    </>
  )
}
