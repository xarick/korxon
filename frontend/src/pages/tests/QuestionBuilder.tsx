import { ArrowDown, ArrowUp, CircleDot, Copy, ListChecks, Lock, Plus, Save, SquareCheck, TextCursorInput, Trash2, X } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useSaveQuestions } from '@/api/resources'
import { Button, Card, EmptyState, Input, Select, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { AssessmentDetail, QuestionKind } from '@/types/api'

interface DraftOption {
  key: string
  text: string
  is_correct: boolean
}
interface DraftQuestion {
  key: string
  kind: QuestionKind
  text: string
  points: number
  options: DraftOption[]
}

let seq = 0
const uid = () => `k${++seq}`

const KIND_ICON = { single: CircleDot, multiple: SquareCheck, text: TextCursorInput }

function fromServer(a: AssessmentDetail): DraftQuestion[] {
  return a.questions.map((q) => ({
    key: uid(),
    kind: q.kind,
    text: q.text,
    points: q.points,
    options: q.options.map((o) => ({ key: uid(), text: o.text, is_correct: o.is_correct })),
  }))
}

function blank(kind: QuestionKind): DraftQuestion {
  return {
    key: uid(),
    kind,
    text: '',
    points: kind === 'text' ? 5 : 1,
    options: kind === 'text' ? [] : [{ key: uid(), text: '', is_correct: true }, { key: uid(), text: '', is_correct: false }],
  }
}

function payload(list: DraftQuestion[]) {
  return list.map(({ kind, text, points, options }) => ({
    kind,
    text: text.trim(),
    points,
    options: kind === 'text' ? [] : options.filter((o) => o.text.trim()).map((o) => ({ text: o.text.trim(), is_correct: o.is_correct })),
  }))
}

/** Savollar konstruktori: tanlov (bitta/bir nechta) va ochiq javob. */
export function QuestionBuilder({ assessment, onDuplicate }: { assessment: AssessmentDetail; onDuplicate: () => void }) {
  const { t } = useTranslation()
  const save = useSaveQuestions(assessment.id)
  const [list, setList] = useState(() => fromServer(assessment))
  const [errorAt, setErrorAt] = useState<number | null>(null)
  const original = useMemo(() => JSON.stringify(payload(fromServer(assessment))), [assessment])
  const dirty = JSON.stringify(payload(list)) !== original
  const readOnly = !assessment.editable
  const total = list.reduce((sum, q) => sum + q.points, 0)

  const patch = (i: number, p: Partial<DraftQuestion>) => setList(list.map((q, j) => (j === i ? { ...q, ...p } : q)))
  const move = (i: number, d: number) => {
    const next = [...list]
    ;[next[i], next[i + d]] = [next[i + d], next[i]]
    setList(next)
  }

  const submit = async () => {
    setErrorAt(null)
    try {
      const saved = await save.mutateAsync(payload(list))
      setList(fromServer(saved))
      toast.success(t('common.saved'))
    } catch (e) {
      const detail = (e as { response?: { data?: { detail?: { params?: { question?: number } } } } }).response?.data?.detail
      if (detail?.params?.question) setErrorAt(detail.params.question - 1)
      toast.error(errorMessage(e))
    }
  }

  return (
    <div className="space-y-4">
      {readOnly && (
        <Card className="flex flex-wrap items-center gap-3 border-amber-200 bg-amber-50/60 p-4 text-sm text-amber-900">
          <Lock className="size-4" />
          <span className="flex-1">{t('tests.locked')}</span>
          <Button size="sm" variant="secondary" icon={<Copy className="size-4" />} onClick={onDuplicate}>{t('tests.duplicate')}</Button>
        </Card>
      )}

      <div className="flex items-center justify-between gap-3 text-sm text-slate-500">
        <span>{t('tests.questions_count', { count: list.length })} · {t('tests.total_points', { count: total })}</span>
        {!readOnly && dirty && (
          <Button size="sm" icon={<Save className="size-4" />} loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        )}
      </div>

      {!list.length && <Card><EmptyState icon={<ListChecks className="size-6" />} title={t('tests.no_questions')} description={t('tests.no_questions_hint')} /></Card>}

      {list.map((q, i) => {
        const Icon = KIND_ICON[q.kind]
        return (
          <Card key={q.key} className={cn('p-4 sm:p-5', errorAt === i && 'border-red-300 ring-1 ring-red-300')}>
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="flex size-7 items-center justify-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700 tabular-nums">{i + 1}</span>
              <Select
                value={q.kind}
                disabled={readOnly}
                className="h-8 w-auto py-0 text-sm"
                onChange={(e) => {
                  const kind = e.target.value as QuestionKind
                  const options = kind === 'text' ? [] : q.options.length ? q.options : blank(kind).options
                  // Bitta javobli savolda faqat bitta to'g'ri javob qoladi
                  const fixed = kind === 'single' ? options.map((o, j) => ({ ...o, is_correct: j === Math.max(0, options.findIndex((x) => x.is_correct)) })) : options
                  patch(i, { kind, options: fixed })
                }}
              >
                {(['single', 'multiple', 'text'] as const).map((k) => <option key={k} value={k}>{t(`tests.kind.${k}`)}</option>)}
              </Select>
              <Icon className="size-4 text-slate-400" />
              <label className="ml-auto flex items-center gap-1.5 text-sm text-slate-500">
                {t('tests.points_label')}
                <Input type="number" min={0} max={100} disabled={readOnly} className="h-8 w-16" value={q.points} onChange={(e) => patch(i, { points: Math.max(0, Number(e.target.value) || 0) })} />
              </label>
              {!readOnly && (
                <div className="flex">
                  <Button variant="ghost" size="icon" disabled={i === 0} onClick={() => move(i, -1)} aria-label={t('tests.move_up')}><ArrowUp className="size-4" /></Button>
                  <Button variant="ghost" size="icon" disabled={i === list.length - 1} onClick={() => move(i, 1)} aria-label={t('tests.move_down')}><ArrowDown className="size-4" /></Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={t('common.copy')}
                    onClick={() => setList([...list.slice(0, i + 1), { ...q, key: uid(), options: q.options.map((o) => ({ ...o, key: uid() })) }, ...list.slice(i + 1)])}
                  >
                    <Copy className="size-4" />
                  </Button>
                  <Button variant="ghost" size="icon" className="hover:text-red-600" onClick={() => setList(list.filter((_, j) => j !== i))} aria-label={t('common.delete')}>
                    <Trash2 className="size-4" />
                  </Button>
                </div>
              )}
            </div>

            <Textarea rows={2} disabled={readOnly} value={q.text} placeholder={t('tests.question_placeholder')} onChange={(e) => patch(i, { text: e.target.value })} />

            {q.kind === 'text' ? (
              <p className="mt-3 text-sm text-slate-500">{t('tests.text_hint')}</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {q.options.map((o, j) => (
                  <li key={o.key} className="flex items-center gap-2">
                    <input
                      type={q.kind === 'single' ? 'radio' : 'checkbox'}
                      name={q.key}
                      disabled={readOnly}
                      checked={o.is_correct}
                      title={t('tests.mark_correct')}
                      className={cn('size-4 border-slate-300 text-emerald-600', q.kind === 'multiple' && 'rounded')}
                      onChange={() =>
                        patch(i, {
                          options: q.options.map((x, k) =>
                            q.kind === 'single' ? { ...x, is_correct: k === j } : k === j ? { ...x, is_correct: !x.is_correct } : x,
                          ),
                        })
                      }
                    />
                    <Input
                      disabled={readOnly}
                      value={o.text}
                      placeholder={t('tests.option_placeholder', { n: j + 1 })}
                      className={cn('h-9', o.is_correct && 'border-emerald-300 bg-emerald-50/50')}
                      onChange={(e) => patch(i, { options: q.options.map((x, k) => (k === j ? { ...x, text: e.target.value } : x)) })}
                    />
                    {!readOnly && q.options.length > 2 && (
                      <Button variant="ghost" size="icon" onClick={() => patch(i, { options: q.options.filter((_, k) => k !== j) })} aria-label={t('common.delete')}>
                        <X className="size-4" />
                      </Button>
                    )}
                  </li>
                ))}
                {!readOnly && q.options.length < 20 && (
                  <li>
                    <button type="button" className="ml-6 text-sm font-medium text-brand-700 hover:underline" onClick={() => patch(i, { options: [...q.options, { key: uid(), text: '', is_correct: false }] })}>
                      + {t('tests.add_option')}
                    </button>
                  </li>
                )}
              </ul>
            )}
          </Card>
        )
      })}

      {!readOnly && (
        <div className="flex flex-wrap items-center gap-2">
          {(['single', 'multiple', 'text'] as const).map((k) => {
            const Icon = KIND_ICON[k]
            return (
              <Button key={k} variant="secondary" size="sm" icon={<Plus className="size-4" />} onClick={() => setList([...list, blank(k)])}>
                <Icon className="size-4 text-slate-400" /> {t(`tests.kind.${k}`)}
              </Button>
            )
          })}
          {dirty && (
            <Button className="ml-auto" icon={<Save className="size-4" />} loading={save.isPending} onClick={submit}>{t('tests.save_questions')}</Button>
          )}
        </div>
      )}
    </div>
  )
}
