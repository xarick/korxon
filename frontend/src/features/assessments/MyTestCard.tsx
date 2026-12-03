import { CalendarDays, CheckCircle2, ClipboardCheck, Clock, Hourglass, ListChecks, Play, RotateCcw, XCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge, Button, Card } from '@/components/ui'
import { cn, formatDate } from '@/lib/utils'
import type { MyAssessment } from '@/types/api'

/** Tayinlangan test kartochkasi (xodim va nomzod uchun). */
export function MyTestCard({ item, onStart, loading }: { item: MyAssessment; onStart: () => void; loading?: boolean }) {
  const { t } = useTranslation()
  const r = item.result
  const inProgress = !!item.in_progress_attempt_id
  const overdue = item.due_date && !item.attempts_used && item.due_date < new Date().toISOString().slice(0, 10)

  return (
    <Card className="flex flex-col p-5">
      <div className="flex items-start gap-3">
        <span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700"><ClipboardCheck className="size-5" /></span>
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-slate-900">{item.title}</h3>
          {item.description && <p className="mt-1 line-clamp-2 text-sm text-slate-600">{item.description}</p>}
        </div>
      </div>
      <dl className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 text-sm text-slate-500">
        <span className="inline-flex items-center gap-1.5"><ListChecks className="size-4" />{t('tests.questions_count', { count: item.questions_count })}</span>
        <span className="inline-flex items-center gap-1.5"><Clock className="size-4" />{item.time_limit_minutes ? t('tests.minutes', { count: item.time_limit_minutes }) : t('tests.no_limit')}</span>
        {item.due_date && (
          <span className={cn('inline-flex items-center gap-1.5', overdue && 'font-medium text-red-600')}><CalendarDays className="size-4" />{t('tests.due', { date: formatDate(item.due_date) })}</span>
        )}
        {item.max_attempts > 1 && <span className="inline-flex items-center gap-1.5"><RotateCcw className="size-4" />{t('tests.attempts_used', { used: item.attempts_used, max: item.max_attempts })}</span>}
      </dl>
      <div className="mt-auto flex flex-wrap items-center gap-3 pt-5">
        {r && r.percent !== null ? (
          <Badge tone={r.passed ? 'green' : 'red'}>
            {r.passed ? <CheckCircle2 className="mr-1 inline size-3.5" /> : <XCircle className="mr-1 inline size-3.5" />}
            {Math.round(r.percent)}% · {r.passed ? t('take.passed') : t('take.failed')}
          </Badge>
        ) : item.last_status === 'pending_review' ? (
          <Badge tone="amber"><Hourglass className="mr-1 inline size-3.5" />{t('tests.pending_review')}</Badge>
        ) : item.last_status === 'graded' ? (
          <Badge tone="blue">{t('tests.submitted')}</Badge>
        ) : null}
        {(item.can_start || inProgress) && (
          <Button className="ml-auto" size="sm" loading={loading} icon={<Play className="size-4" />} onClick={onStart}>
            {inProgress ? t('tests.continue') : item.attempts_used ? t('tests.retry') : t('tests.start')}
          </Button>
        )}
      </div>
    </Card>
  )
}
