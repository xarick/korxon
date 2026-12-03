import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui'
import { formatDateTime } from '@/lib/utils'
import type { AttemptRow } from '@/types/api'

import { AttemptStatusBadge } from './status'

/** Urinishlar jadvali (test sahifasi, nomzod sahifasi, tekshirish navbati). */
export function AttemptsTable({ rows, onOpen, showTest }: { rows: AttemptRow[]; onOpen: (id: number) => void; showTest?: boolean }) {
  const { t } = useTranslation()
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-slate-100 text-sm">
        <thead className="bg-slate-50/60 text-left text-xs font-medium tracking-wide text-slate-500 uppercase">
          <tr>
            <th className="px-4 py-3">{showTest ? t('tests.test') : t('tests.taker')}</th>
            {showTest && <th className="px-4 py-3">{t('tests.taker')}</th>}
            <th className="px-4 py-3">{t('common.status')}</th>
            <th className="hidden px-4 py-3 md:table-cell">{t('tests.submitted_at')}</th>
            <th className="px-4 py-3 text-right">{t('tests.result')}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((r) => {
            const name = r.user?.full_name ?? r.candidate?.full_name ?? '—'
            return (
              <tr key={r.id} className="cursor-pointer hover:bg-slate-50" onClick={() => onOpen(r.id)}>
                {showTest && <td className="px-4 py-3 font-medium text-slate-900">{r.assessment_title}</td>}
                <td className="px-4 py-3">
                  <span className={showTest ? 'text-slate-700' : 'font-medium text-slate-900'}>{name}</span>
                  {r.candidate && <Badge tone="purple" className="ml-2">{t('tests.candidate')}</Badge>}
                </td>
                <td className="px-4 py-3"><AttemptStatusBadge status={r.status} /></td>
                <td className="hidden px-4 py-3 whitespace-nowrap text-slate-600 md:table-cell">{r.submitted_at ? formatDateTime(r.submitted_at) : '—'}</td>
                <td className="px-4 py-3 text-right whitespace-nowrap tabular-nums">
                  {r.percent !== null ? (
                    <span className={r.passed ? 'font-medium text-emerald-700' : 'font-medium text-red-600'}>
                      {Math.round(r.percent)}% <span className="font-normal text-slate-400">({r.score}/{r.max_score})</span>
                    </span>
                  ) : (
                    <span className="text-slate-400">—</span>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
