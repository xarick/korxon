import { ArrowDown, ArrowUp, Plus, Trash2, X } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'

import { useSaveSurvey } from '@/api/resources'
import { Button, Checkbox, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { audienceFrom, audiencePayload } from '@/features/audience/audience'
import { AudiencePicker } from '@/features/audience/AudiencePicker'
import { errorMessage } from '@/lib/api'
import { fromLocalInput, toLocalInput } from '@/lib/dates'
import type { SurveyDetail, SurveyQuestionKind } from '@/types/api'

interface DraftQ {
  key: string
  kind: SurveyQuestionKind
  text: string
  required: boolean
  options: string[]
}

let seq = 0
const uid = () => `q${++seq}`
const KINDS: SurveyQuestionKind[] = ['single', 'multiple', 'rating', 'text']

export function SurveyEditor({ survey, onClose }: { survey?: SurveyDetail; onClose: () => void }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const save = useSaveSurvey()
  const editableQuestions = !survey || survey.status === 'draft'
  const [title, setTitle] = useState(survey?.title ?? '')
  const [description, setDescription] = useState(survey?.description ?? '')
  const [anonymous, setAnonymous] = useState(survey?.is_anonymous ?? true)
  const [visible, setVisible] = useState(survey?.results_visible ?? false)
  const [endsAt, setEndsAt] = useState(toLocalInput(survey?.ends_at))
  const [audience, setAudience] = useState(audienceFrom(survey?.audience))
  const [questions, setQuestions] = useState<DraftQ[]>(
    () =>
      survey?.questions.map((q) => ({ key: uid(), kind: q.kind, text: q.text, required: q.required, options: q.options.map((o) => o.text) })) ?? [
        { key: uid(), kind: 'single', text: '', required: true, options: ['', ''] },
      ],
  )

  const patch = (i: number, p: Partial<DraftQ>) => setQuestions(questions.map((q, j) => (j === i ? { ...q, ...p } : q)))
  const move = (i: number, d: number) => {
    const next = [...questions]
    ;[next[i], next[i + d]] = [next[i + d], next[i]]
    setQuestions(next)
  }

  const submit = async () => {
    const data: Record<string, unknown> = {
      title,
      description: description || null,
      is_anonymous: anonymous,
      results_visible: visible,
      ends_at: fromLocalInput(endsAt),
      audience: audiencePayload(audience),
    }
    if (editableQuestions) {
      data.questions = questions.map(({ kind, text, required, options }) => ({
        kind,
        text: text.trim(),
        required,
        options: kind === 'single' || kind === 'multiple' ? options.map((o) => o.trim()).filter(Boolean) : [],
      }))
    }
    try {
      const saved = await save.mutateAsync({ id: survey?.id, data })
      toast.success(t('common.saved'))
      onClose()
      if (!survey) navigate(`/surveys/${saved.id}`)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={survey ? t('surveys.edit') : t('surveys.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!title.trim()} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-5">
        <Field label={t('surveys.field_title')} required><Input autoFocus value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
        <Field label={t('surveys.description')}><Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-2 sm:col-span-2">
            <Checkbox label={t('surveys.anonymous_label')} checked={anonymous} disabled={!editableQuestions} onChange={(e) => setAnonymous(e.target.checked)} />
            <p className="pl-6 text-xs text-slate-500">{t('surveys.anonymous_hint')}</p>
            <Checkbox label={t('surveys.results_visible')} checked={visible} onChange={(e) => setVisible(e.target.checked)} />
          </div>
          <Field label={t('surveys.ends_at')}><Input type="datetime-local" value={endsAt} onChange={(e) => setEndsAt(e.target.value)} /></Field>
        </div>

        <section>
          <h4 className="mb-2 text-sm font-medium text-slate-700">{t('surveys.questions')}</h4>
          {!editableQuestions && <p className="mb-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{t('surveys.questions_locked')}</p>}
          <ol className="space-y-3">
            {questions.map((q, i) => (
              <li key={q.key} className="rounded-lg border border-slate-200 p-3">
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-slate-400 tabular-nums">{i + 1}.</span>
                  <Select
                    className="h-8 w-auto py-0 text-sm"
                    value={q.kind}
                    disabled={!editableQuestions}
                    onChange={(e) => {
                      const kind = e.target.value as SurveyQuestionKind
                      patch(i, { kind, options: (kind === 'single' || kind === 'multiple') && q.options.length < 2 ? ['', ''] : q.options })
                    }}
                  >
                    {KINDS.map((k) => <option key={k} value={k}>{t(`surveys.kind.${k}`)}</option>)}
                  </Select>
                  <label className="flex items-center gap-1.5 text-sm text-slate-600">
                    <input type="checkbox" className="size-4 rounded border-slate-300 text-brand-600" disabled={!editableQuestions} checked={q.required} onChange={(e) => patch(i, { required: e.target.checked })} />
                    {t('surveys.required')}
                  </label>
                  {editableQuestions && (
                    <div className="ml-auto flex">
                      <Button variant="ghost" size="icon" disabled={i === 0} onClick={() => move(i, -1)} aria-label={t('tests.move_up')}><ArrowUp className="size-4" /></Button>
                      <Button variant="ghost" size="icon" disabled={i === questions.length - 1} onClick={() => move(i, 1)} aria-label={t('tests.move_down')}><ArrowDown className="size-4" /></Button>
                      <Button variant="ghost" size="icon" className="hover:text-red-600" onClick={() => setQuestions(questions.filter((_, j) => j !== i))} aria-label={t('common.delete')}><Trash2 className="size-4" /></Button>
                    </div>
                  )}
                </div>
                <Input value={q.text} disabled={!editableQuestions} placeholder={t('surveys.question_placeholder')} onChange={(e) => patch(i, { text: e.target.value })} />
                {(q.kind === 'single' || q.kind === 'multiple') && (
                  <ul className="mt-2 space-y-1.5 pl-5">
                    {q.options.map((o, j) => (
                      <li key={j} className="flex items-center gap-2">
                        <span className={q.kind === 'single' ? 'size-3.5 rounded-full border border-slate-300' : 'size-3.5 rounded border border-slate-300'} />
                        <Input className="h-8" value={o} disabled={!editableQuestions} placeholder={t('tests.option_placeholder', { n: j + 1 })} onChange={(e) => patch(i, { options: q.options.map((x, k) => (k === j ? e.target.value : x)) })} />
                        {editableQuestions && q.options.length > 2 && (
                          <Button variant="ghost" size="icon" onClick={() => patch(i, { options: q.options.filter((_, k) => k !== j) })} aria-label={t('common.delete')}><X className="size-4" /></Button>
                        )}
                      </li>
                    ))}
                    {editableQuestions && (
                      <li><button type="button" className="text-sm font-medium text-brand-700 hover:underline" onClick={() => patch(i, { options: [...q.options, ''] })}>+ {t('tests.add_option')}</button></li>
                    )}
                  </ul>
                )}
                {q.kind === 'rating' && <p className="mt-2 pl-5 text-xs text-slate-500">{t('surveys.rating_hint')}</p>}
              </li>
            ))}
          </ol>
          {editableQuestions && (
            <Button className="mt-3" variant="secondary" size="sm" icon={<Plus className="size-4" />} onClick={() => setQuestions([...questions, { key: uid(), kind: 'single', text: '', required: true, options: ['', ''] }])}>
              {t('surveys.add_question')}
            </Button>
          )}
        </section>

        <Field label={t('audience.title')}><AudiencePicker value={audience} onChange={setAudience} /></Field>
      </div>
    </Modal>
  )
}
