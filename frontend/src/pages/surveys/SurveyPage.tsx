import { ArrowLeft, CheckCircle2, Clock, EyeOff, Lock, Pencil, Play, Send, Square, Star, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'

import { useDeleteSurvey, useRespondSurvey, useSurvey, useSurveyResults, useSurveyStatus } from '@/api/resources'
import { Button, Card, confirm, ErrorState, PageHeader, PageLoader, Tabs, Textarea } from '@/components/ui'
import { useAudienceSummary } from '@/features/audience/audience'
import { errorMessage } from '@/lib/api'
import { cn, formatDateTime } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { SurveyDetail } from '@/types/api'

import { SurveyEditor } from './SurveyEditor'
import { SurveyResultsView } from './SurveyResultsView'
import { SurveyStatusBadge } from './status'

export default function SurveyPage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const navigate = useNavigate()
  const can = useCan()
  const manager = can('surveys.manage')
  const { data: s, isLoading, error, refetch } = useSurvey(Number(id))
  const status = useSurveyStatus(Number(id))
  const remove = useDeleteSurvey()
  const [editing, setEditing] = useState(false)
  const [tab, setTab] = useState<'answer' | 'results' | null>(null)
  const summary = useAudienceSummary()

  if (isLoading) return <PageLoader />
  if (error || !s) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const canAnswer = s.is_open && !s.has_responded
  const canResults = s.can_see_results
  const current = tab ?? (canAnswer ? 'answer' : 'results')

  const change = async (next: 'active' | 'closed') => {
    const message = next === 'active' && s.status === 'draft' ? t('surveys.start_confirm') : next === 'closed' ? t('surveys.close_confirm') : t('surveys.reopen_confirm')
    if (!(await confirm({ title: s.title, message }))) return
    try {
      await status.mutateAsync(next)
      toast.success(t('common.saved'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const del = async () => {
    if (!(await confirm({ title: t('surveys.delete'), message: t('common.confirm_delete'), danger: true }))) return
    await remove.mutateAsync(s.id)
    toast.success(t('common.deleted'))
    navigate('/surveys')
  }

  return (
    <>
      <Link to="/surveys" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
        <ArrowLeft className="size-4" /> {t('surveys.title')}
      </Link>
      <PageHeader
        title={<span className="flex flex-wrap items-center gap-3">{s.title}{manager && <SurveyStatusBadge s={s} />}</span>}
        description={
          <span className="flex flex-wrap gap-x-4 gap-y-1">
            {s.is_anonymous && <span className="inline-flex items-center gap-1"><EyeOff className="size-3.5" />{t('surveys.anonymous_note')}</span>}
            {s.ends_at && <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{t('surveys.until', { date: formatDateTime(s.ends_at) })}</span>}
            {manager && s.audience && <span>{t('audience.title')}: {summary(s.audience)}</span>}
          </span>
        }
        actions={
          manager && (
            <>
              <Button variant="ghost" size="icon" onClick={() => setEditing(true)} aria-label={t('common.edit')} title={t('common.edit')}><Pencil className="size-4" /></Button>
              <Button variant="ghost" size="icon" className="hover:text-red-600" onClick={del} aria-label={t('common.delete')} title={t('common.delete')}><Trash2 className="size-4" /></Button>
              {s.status === 'draft' && <Button icon={<Play className="size-4" />} loading={status.isPending} disabled={!s.questions.length} onClick={() => change('active')}>{t('surveys.start')}</Button>}
              {s.status === 'active' && <Button variant="secondary" icon={<Square className="size-4" />} loading={status.isPending} onClick={() => change('closed')}>{t('surveys.close')}</Button>}
              {s.status === 'closed' && <Button variant="secondary" icon={<Play className="size-4" />} loading={status.isPending} onClick={() => change('active')}>{t('surveys.reopen')}</Button>}
            </>
          )
        }
      />
      {s.description && <p className="mb-6 max-w-3xl whitespace-pre-wrap text-slate-700">{s.description}</p>}

      {canAnswer && canResults && (
        <div className="mb-5">
          <Tabs value={current} onChange={setTab} tabs={[{ value: 'answer', label: t('surveys.answer') }, { value: 'results', label: t('surveys.results') }]} />
        </div>
      )}

      {current === 'answer' && canAnswer ? (
        <ResponseForm s={s} />
      ) : canResults ? (
        <ResultsLoader id={s.id} />
      ) : s.has_responded ? (
        <Card className="mx-auto max-w-lg p-8 text-center">
          <CheckCircle2 className="mx-auto size-12 text-emerald-500" />
          <p className="mt-3 font-medium text-slate-900">{t('surveys.thanks')}</p>
          <p className="mt-1 text-sm text-slate-500">{t('surveys.results_hidden')}</p>
        </Card>
      ) : (
        <Card className="mx-auto max-w-lg p-8 text-center">
          <Lock className="mx-auto size-10 text-slate-400" />
          <p className="mt-3 text-slate-600">{s.status === 'draft' ? t('surveys.draft_note') : t('surveys.closed_note')}</p>
        </Card>
      )}
      {editing && <SurveyEditor survey={s} onClose={() => setEditing(false)} />}
    </>
  )
}

function ResultsLoader({ id }: { id: number }) {
  const { data, error } = useSurveyResults(id)
  if (error) return <ErrorState message={errorMessage(error)} />
  if (!data) return <PageLoader />
  return <SurveyResultsView results={data} />
}

type Answer = { option_ids: number[]; text: string; rating: number | null }

function ResponseForm({ s }: { s: SurveyDetail }) {
  const { t } = useTranslation()
  const respond = useRespondSurvey(s.id)
  const [answers, setAnswers] = useState<Record<number, Answer>>({})
  const [missing, setMissing] = useState<number[]>([])
  const get = (id: number): Answer => answers[id] ?? { option_ids: [], text: '', rating: null }
  const set = (id: number, p: Partial<Answer>) => setAnswers({ ...answers, [id]: { ...get(id), ...p } })
  const filled = (id: number) => {
    const a = get(id)
    return a.option_ids.length > 0 || !!a.text.trim() || a.rating !== null
  }

  const submit = async () => {
    const empty = s.questions.filter((q) => q.required && !filled(q.id)).map((q) => q.id)
    setMissing(empty)
    if (empty.length) {
      document.getElementById(`sq${empty[0]}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      return toast.error(t('surveys.fill_required'))
    }
    try {
      await respond.mutateAsync(
        s.questions.filter((q) => filled(q.id)).map((q) => {
          const a = get(q.id)
          return { question_id: q.id, option_ids: a.option_ids, text: a.text.trim() || null, rating: a.rating }
        }),
      )
      toast.success(t('surveys.thanks'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      {s.questions.map((q, i) => {
        const a = get(q.id)
        return (
          <Card key={q.id} className={cn('p-5', missing.includes(q.id) && !filled(q.id) && 'border-red-300 ring-1 ring-red-200')}>
            <div id={`sq${q.id}`} className="mb-3 flex gap-2">
              <span className="font-semibold text-slate-400 tabular-nums">{i + 1}.</span>
              <p className="font-medium whitespace-pre-wrap text-slate-900">
                {q.text}
                {q.required && <span className="ml-1 text-red-500">*</span>}
              </p>
            </div>
            {q.kind === 'text' && <Textarea rows={3} value={a.text} onChange={(e) => set(q.id, { text: e.target.value })} placeholder={t('surveys.text_placeholder')} />}
            {q.kind === 'rating' && (
              <div className="flex gap-1" role="radiogroup">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    role="radio"
                    aria-checked={a.rating === n}
                    aria-label={String(n)}
                    onClick={() => set(q.id, { rating: n })}
                    className="rounded p-1 transition-transform hover:scale-110"
                  >
                    <Star className={cn('size-8', a.rating !== null && n <= a.rating ? 'fill-amber-400 text-amber-400' : 'text-slate-300')} />
                  </button>
                ))}
              </div>
            )}
            {(q.kind === 'single' || q.kind === 'multiple') && (
              <div className="space-y-2">
                {q.options.map((o) => {
                  const checked = a.option_ids.includes(o.id)
                  return (
                    <label key={o.id} className={cn('flex cursor-pointer items-center gap-3 rounded-lg border px-4 py-2.5 text-sm', checked ? 'border-brand-500 bg-brand-50' : 'border-slate-200 hover:bg-slate-50')}>
                      <input
                        type={q.kind === 'single' ? 'radio' : 'checkbox'}
                        name={`sq${q.id}`}
                        className={cn('size-4 border-slate-300 text-brand-600', q.kind === 'multiple' && 'rounded')}
                        checked={checked}
                        onChange={() =>
                          set(q.id, {
                            option_ids: q.kind === 'single' ? [o.id] : checked ? a.option_ids.filter((x) => x !== o.id) : [...a.option_ids, o.id],
                          })
                        }
                      />
                      {o.text}
                    </label>
                  )
                })}
              </div>
            )}
          </Card>
        )
      })}
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm text-slate-500">{s.is_anonymous ? t('surveys.anonymous_note') : t('surveys.named_note')}</p>
        <Button icon={<Send className="size-4" />} loading={respond.isPending} onClick={submit}>{t('surveys.submit')}</Button>
      </div>
    </div>
  )
}
