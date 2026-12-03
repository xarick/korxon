import { Star } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Card } from '@/components/ui'
import type { SurveyResults } from '@/types/api'

function Bar({ label, count, total }: { label: string; count: number; total: number }) {
  const pct = total ? Math.round((count / total) * 100) : 0
  return (
    <li>
      <div className="mb-1 flex justify-between gap-3 text-sm">
        <span className="text-slate-700">{label}</span>
        <span className="text-slate-500 tabular-nums">{count} · {pct}%</span>
      </div>
      <div className="h-2.5 rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${pct}%` }} />
      </div>
    </li>
  )
}

export function SurveyResultsView({ results }: { results: SurveyResults }) {
  const { t } = useTranslation()
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Card className="p-4">
          <p className="text-2xl font-semibold tabular-nums">{results.responses}</p>
          <p className="text-sm text-slate-500">{t('surveys.responses')}</p>
        </Card>
        {results.audience_count !== null && (
          <Card className="p-4">
            <p className="text-2xl font-semibold tabular-nums">
              {results.audience_count ? Math.round((results.responses / results.audience_count) * 100) : 0}%
            </p>
            <p className="text-sm text-slate-500">{t('surveys.participation', { count: results.audience_count })}</p>
          </Card>
        )}
      </div>
      {results.questions.map((q, i) => (
        <Card key={q.id} className="p-5">
          <div className="mb-4 flex items-start gap-2">
            <span className="font-semibold text-slate-400 tabular-nums">{i + 1}.</span>
            <p className="flex-1 font-medium text-slate-900">{q.text}</p>
            <span className="text-xs whitespace-nowrap text-slate-400">{t('surveys.answered_n', { count: q.answered })}</span>
          </div>
          {(q.kind === 'single' || q.kind === 'multiple') && (
            <ul className="space-y-3">
              {q.options.map((o) => <Bar key={o.id} label={o.text} count={o.count} total={q.answered} />)}
            </ul>
          )}
          {q.kind === 'rating' && (
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
              <div className="text-center sm:w-32">
                <p className="text-4xl font-bold text-slate-900 tabular-nums">{q.rating_avg?.toFixed(1) ?? '—'}</p>
                <div className="mt-1 flex justify-center">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <Star key={n} className={n <= Math.round(q.rating_avg ?? 0) ? 'size-4 fill-amber-400 text-amber-400' : 'size-4 text-slate-300'} />
                  ))}
                </div>
              </div>
              <ul className="flex-1 space-y-2">
                {[5, 4, 3, 2, 1].map((n) => <Bar key={n} label={`${n} ★`} count={q.rating_counts[String(n)] ?? 0} total={q.answered} />)}
              </ul>
            </div>
          )}
          {q.kind === 'text' &&
            (q.texts.length ? (
              <ul className="max-h-80 space-y-2 overflow-y-auto">
                {q.texts.map((x, j) => (
                  <li key={j} className="rounded-lg bg-slate-50 p-3 text-sm">
                    <p className="whitespace-pre-wrap text-slate-800">{x.text}</p>
                    {x.author && <p className="mt-1 text-xs text-slate-500">— {x.author.full_name}</p>}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-slate-500">{q.answered ? t('surveys.texts_hidden') : t('surveys.no_answers')}</p>
            ))}
        </Card>
      ))}
    </div>
  )
}
