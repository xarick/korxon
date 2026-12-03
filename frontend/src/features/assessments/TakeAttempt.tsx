import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { AxiosInstance } from 'axios'
import { AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, Clock, CloudCheck, Loader2, Send, XCircle } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { Button, Card, confirm, ErrorState, PageLoader, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatCountdown } from '@/lib/dates'
import { cn } from '@/lib/utils'
import type { AttemptView } from '@/types/api'

type Draft = Record<number, { option_ids: number[]; text: string | null }>

/**
 * Testni topshirish: bitta savol bir sahifada, javoblar darhol serverga saqlanadi,
 * vaqt tugasa — avtomatik topshiriladi. Xodim (`/testing`) va nomzod (`/exam`) uchun umumiy.
 */
export function TakeAttempt({ client, base, attemptId, onExit, exitLabel }: { client: AxiosInstance; base: string; attemptId: number; onExit: () => void; exitLabel: string }) {
  const qc = useQueryClient()
  const key = useMemo(() => ['take', base, attemptId], [base, attemptId])
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: key,
    queryFn: async () => {
      const r = await client.get<AttemptView>(`${base}/attempts/${attemptId}`)
      return { ...r.data, offset: new Date(r.data.server_time).getTime() - Date.now() }
    },
    refetchOnWindowFocus: false,
  })

  if (isLoading) return <PageLoader />
  if (error || !data) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
  if (data.status !== 'in_progress') return <Finished attempt={data} onExit={onExit} exitLabel={exitLabel} />
  return <Runner key={data.id} client={client} base={base} attempt={data} onDone={(v) => qc.setQueryData(key, { ...v, offset: data.offset })} />
}

function Runner({ client, base, attempt, onDone }: { client: AxiosInstance; base: string; attempt: AttemptView & { offset: number }; onDone: (v: AttemptView) => void }) {
  const { t } = useTranslation()
  const [index, setIndex] = useState(0)
  const [draft, setDraft] = useState<Draft>(() =>
    Object.fromEntries(attempt.answers.map((a) => [a.question_id, { option_ids: a.option_ids, text: a.text }])),
  )
  const [pending, setPending] = useState(0)
  const [failed, setFailed] = useState(false)
  // Hali yuborilmagan javoblar (matn yozilayotganda kechiktirib yuboriladi)
  const queue = useRef<Record<number, { timer: ReturnType<typeof setTimeout>; answer: Draft[number] }>>({})
  const deadline = attempt.deadline_at ? new Date(attempt.deadline_at).getTime() : null
  const [now, setNow] = useState(() => Date.now() + attempt.offset)

  const submit = useMutation({
    mutationFn: async () => (await client.post<AttemptView>(`${base}/attempts/${attempt.id}/submit`)).data,
    onSuccess: onDone,
    onError: (e) => toast.error(errorMessage(e)),
  })

  // Bitta savolning javoblari navbat bilan yuboriladi: tez-tez bosilganda eski javob
  // yangisidan keyin yetib kelib, uning ustiga yozib qo'ymasin
  const chains = useRef<Record<number, Promise<void>>>({})
  const send = useCallback(
    (questionId: number, answer: Draft[number]) => {
      setPending((n) => n + 1)
      const run = async () => {
        try {
          await client.put(`${base}/attempts/${attempt.id}/answers/${questionId}`, answer)
          setFailed(false)
        } catch (e) {
          setFailed(true)
          toast.error(errorMessage(e))
        } finally {
          setPending((n) => n - 1)
        }
      }
      const next = (chains.current[questionId] ?? Promise.resolve()).then(run)
      chains.current[questionId] = next
      return next
    },
    [client, base, attempt.id],
  )

  const flush = useCallback(async () => {
    const entries = Object.entries(queue.current)
    queue.current = {}
    entries.forEach(([qid, { timer, answer }]) => {
      clearTimeout(timer)
      void send(Number(qid), answer)
    })
    // Yakunlashdan oldin hali yo'ldagi javoblar ham saqlanib bo'lsin
    await Promise.all(Object.values(chains.current))
  }, [send])

  const finish = useCallback(async () => {
    await flush()
    submit.mutate()
  }, [flush, submit])

  // Taymer
  useEffect(() => {
    if (!deadline) return
    const id = setInterval(() => setNow(Date.now() + attempt.offset), 1000)
    return () => clearInterval(id)
  }, [deadline, attempt.offset])

  const remaining = deadline ? deadline - now : null
  const expired = remaining !== null && remaining <= 0
  useEffect(() => {
    if (expired && !submit.isPending && !submit.isSuccess) void finish()
  }, [expired, finish, submit.isPending, submit.isSuccess])

  // Sahifadan chiqib ketishdan oldin ogohlantirish
  useEffect(() => {
    const onLeave = (e: BeforeUnloadEvent) => {
      if (pending || Object.keys(queue.current).length) e.preventDefault()
    }
    window.addEventListener('beforeunload', onLeave)
    return () => window.removeEventListener('beforeunload', onLeave)
  }, [pending])

  const update = (questionId: number, answer: Draft[number], delay: number) => {
    setDraft((d) => ({ ...d, [questionId]: answer }))
    clearTimeout(queue.current[questionId]?.timer)
    queue.current[questionId] = {
      answer,
      timer: setTimeout(() => {
        delete queue.current[questionId]
        void send(questionId, answer)
      }, delay),
    }
  }

  const answered = (qid: number) => {
    const a = draft[qid]
    return !!a && (a.option_ids.length > 0 || !!a.text?.trim())
  }
  const unanswered = attempt.questions.filter((q) => !answered(q.id)).length
  const question = attempt.questions[index]
  const current = draft[question.id] ?? { option_ids: [], text: null }

  const askSubmit = async () => {
    const ok = await confirm({
      title: t('take.submit_title'),
      message: unanswered ? t('take.submit_unanswered', { count: unanswered }) : t('take.submit_confirm'),
      confirmText: t('take.submit'),
    })
    if (ok) void finish()
  }

  const lowTime = remaining !== null && remaining < 60_000

  return (
    <div className="mx-auto max-w-3xl">
      <div className="sticky top-0 z-10 -mx-4 mb-6 border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur sm:mx-0 sm:rounded-xl sm:border">
        <div className="flex items-center gap-3">
          <div className="min-w-0 flex-1">
            <p className="truncate font-semibold text-slate-900">{attempt.title}</p>
            <p className="flex items-center gap-1.5 text-xs text-slate-500">
              {t('take.answered', { done: attempt.questions.length - unanswered, total: attempt.questions.length })}
              <span aria-live="polite" className="inline-flex items-center gap-1">
                {pending ? (
                  <><Loader2 className="size-3 animate-spin" />{t('take.saving')}</>
                ) : failed ? (
                  <span className="text-red-600">{t('take.save_failed')}</span>
                ) : (
                  <><CloudCheck className="size-3.5 text-emerald-600" />{t('take.saved')}</>
                )}
              </span>
            </p>
          </div>
          {remaining !== null && (
            <span className={cn('inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-mono text-sm font-semibold tabular-nums', lowTime ? 'animate-pulse bg-red-50 text-red-700' : 'bg-slate-100 text-slate-700')}>
              <Clock className="size-4" />
              {formatCountdown(remaining)}
            </span>
          )}
          <Button size="sm" icon={<Send className="size-4" />} loading={submit.isPending} onClick={askSubmit}>
            <span className="hidden sm:inline">{t('take.submit')}</span>
          </Button>
        </div>
        <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${((attempt.questions.length - unanswered) / attempt.questions.length) * 100}%` }} />
        </div>
      </div>

      <Card className="p-5 sm:p-8">
        <div className="mb-4 flex items-center justify-between text-sm text-slate-500">
          <span>{t('take.question_of', { n: index + 1, total: attempt.questions.length })}</span>
          <span>{t('take.points', { count: question.points })}</span>
        </div>
        <h2 className="mb-1 text-lg font-medium whitespace-pre-wrap text-slate-900">{question.text}</h2>
        {question.kind === 'multiple' && <p className="mb-4 text-sm text-slate-500">{t('take.multiple_hint')}</p>}

        <div className="mt-5 space-y-2.5">
          {question.kind === 'text' ? (
            <Textarea
              rows={8}
              value={current.text ?? ''}
              placeholder={t('take.text_placeholder')}
              onChange={(e) => update(question.id, { option_ids: [], text: e.target.value }, 800)}
              onBlur={() => void flush()}
            />
          ) : (
            question.options.map((o) => {
              const checked = current.option_ids.includes(o.id)
              const multiple = question.kind === 'multiple'
              return (
                <label
                  key={o.id}
                  className={cn(
                    'flex cursor-pointer items-start gap-3 rounded-xl border p-4 transition-colors',
                    checked ? 'border-brand-500 bg-brand-50 ring-1 ring-brand-500' : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50',
                  )}
                >
                  <input
                    type={multiple ? 'checkbox' : 'radio'}
                    name={`q${question.id}`}
                    className={cn('mt-0.5 size-4 border-slate-300 text-brand-600', multiple && 'rounded')}
                    checked={checked}
                    onChange={() => {
                      const option_ids = multiple ? (checked ? current.option_ids.filter((x) => x !== o.id) : [...current.option_ids, o.id]) : [o.id]
                      update(question.id, { option_ids, text: null }, 0)
                    }}
                  />
                  <span className="text-slate-800">{o.text}</span>
                </label>
              )
            })
          )}
        </div>

        <div className="mt-8 flex items-center justify-between gap-3">
          <Button variant="secondary" icon={<ArrowLeft className="size-4" />} disabled={index === 0} onClick={() => setIndex(index - 1)}>
            {t('common.prev')}
          </Button>
          {index < attempt.questions.length - 1 ? (
            <Button onClick={() => setIndex(index + 1)}>
              {t('common.next')} <ArrowRight className="size-4" />
            </Button>
          ) : (
            <Button icon={<Send className="size-4" />} loading={submit.isPending} onClick={askSubmit}>{t('take.submit')}</Button>
          )}
        </div>
      </Card>

      <nav className="mt-6 flex flex-wrap gap-2" aria-label={t('take.navigator')}>
        {attempt.questions.map((q, i) => (
          <button
            key={q.id}
            type="button"
            onClick={() => setIndex(i)}
            className={cn(
              'size-9 rounded-lg border text-sm font-medium tabular-nums transition-colors',
              i === index ? 'border-brand-600 bg-brand-600 text-white' : answered(q.id) ? 'border-brand-200 bg-brand-50 text-brand-800' : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50',
            )}
          >
            {i + 1}
          </button>
        ))}
      </nav>
    </div>
  )
}

function Finished({ attempt, onExit, exitLabel }: { attempt: AttemptView; onExit: () => void; exitLabel: string }) {
  const { t } = useTranslation()
  const r = attempt.result
  return (
    <Card className="mx-auto max-w-lg p-8 text-center">
      {r && r.passed === false ? (
        <XCircle className="mx-auto size-14 text-red-500" />
      ) : r?.passed ? (
        <CheckCircle2 className="mx-auto size-14 text-emerald-500" />
      ) : attempt.status === 'pending_review' ? (
        <AlertTriangle className="mx-auto size-14 text-amber-500" />
      ) : (
        <CheckCircle2 className="mx-auto size-14 text-brand-600" />
      )}
      <h2 className="mt-4 text-xl font-semibold text-slate-900">{t('take.finished')}</h2>
      <p className="mt-1 text-slate-500">{attempt.title}</p>
      {r && r.percent !== null ? (
        <div className="mt-6">
          <p className="text-4xl font-bold text-slate-900 tabular-nums">{Math.round(r.percent)}%</p>
          <p className="mt-1 text-sm text-slate-500">{t('take.score', { score: r.score, max: r.max_score })}</p>
          <p className={cn('mt-3 font-medium', r.passed ? 'text-emerald-600' : 'text-red-600')}>{r.passed ? t('take.passed') : t('take.failed')}</p>
        </div>
      ) : (
        <p className="mt-6 text-sm text-slate-600">{attempt.status === 'pending_review' ? t('take.pending_review') : t('take.accepted')}</p>
      )}
      <Button className="mt-8" variant="secondary" onClick={onExit}>{exitLabel}</Button>
    </Card>
  )
}
