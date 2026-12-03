import { Building2, Trash2, UserRound } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useAssign, useAssignments, useUnassign } from '@/api/resources'
import { Badge, Button, Card, CardHeader, confirm, EmptyState, Field, Input } from '@/components/ui'
import { AttemptStatusBadge } from '@/features/assessments/status'
import { DepartmentChecklist } from '@/features/audience/DepartmentChecklist'
import { MultiUserPicker } from '@/features/users/MultiUserPicker'
import { errorMessage } from '@/lib/api'
import { formatDate } from '@/lib/utils'
import type { AssessmentDetail, UserMini } from '@/types/api'

export function AssignTab({ assessment }: { assessment: AssessmentDetail }) {
  const { t } = useTranslation()
  const { data: rows = [] } = useAssignments(assessment.id)
  const assign = useAssign(assessment.id)
  const unassign = useUnassign(assessment.id)
  const [users, setUsers] = useState<UserMini[]>([])
  const [departments, setDepartments] = useState<number[]>([])
  const [due, setDue] = useState('')
  const published = assessment.status === 'published'

  const submit = async () => {
    try {
      const r = await assign.mutateAsync({ user_ids: users.map((u) => u.id), department_ids: departments, due_date: due || null })
      toast.success(t('tests.assigned', { created: r.created, skipped: r.skipped }))
      setUsers([])
      setDepartments([])
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const remove = async (id: number) => {
    if (!(await confirm({ title: t('tests.unassign'), message: t('tests.unassign_confirm'), danger: true }))) return
    try {
      await unassign.mutateAsync(id)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <Card className="h-fit p-5 lg:col-span-2">
        <h3 className="mb-4 font-semibold text-slate-900">{t('tests.assign_title')}</h3>
        {!published ? (
          <p className="text-sm text-slate-500">{t('tests.assign_need_publish')}</p>
        ) : (
          <div className="space-y-4">
            <Field label={<span className="inline-flex items-center gap-1.5"><UserRound className="size-4 text-slate-400" />{t('tests.employees')}</span>}>
              <MultiUserPicker value={users} onChange={setUsers} />
            </Field>
            <Field label={<span className="inline-flex items-center gap-1.5"><Building2 className="size-4 text-slate-400" />{t('tests.departments')}</span>} hint={t('tests.departments_hint')}>
              <DepartmentChecklist value={departments} onChange={setDepartments} />
            </Field>
            <Field label={t('tests.due_date')}><Input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></Field>
            <Button className="w-full" loading={assign.isPending} disabled={!users.length && !departments.length} onClick={submit}>{t('tests.assign')}</Button>
            <p className="text-xs text-slate-500">{t('tests.assign_candidates_hint')}</p>
          </div>
        )}
      </Card>

      <Card className="lg:col-span-3">
        <CardHeader title={t('tests.assigned_list', { count: rows.length })} />
        {rows.length ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((r) => {
              const last = r.attempts[r.attempts.length - 1]
              return (
                <li key={r.id} className="flex items-center gap-3 px-5 py-3">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">
                      {r.user?.full_name ?? r.candidate?.full_name}
                      {r.candidate && <Badge tone="purple" className="ml-2">{t('tests.candidate')}</Badge>}
                    </p>
                    <p className="text-xs text-slate-500">{r.due_date ? t('tests.due', { date: formatDate(r.due_date) }) : t('tests.no_due')}</p>
                  </div>
                  {last ? (
                    <span className="flex items-center gap-2">
                      <AttemptStatusBadge status={last.status} />
                      {last.percent !== null && <span className="text-sm font-medium tabular-nums">{Math.round(last.percent)}%</span>}
                    </span>
                  ) : (
                    <Badge tone="gray">{t('tests.not_started')}</Badge>
                  )}
                  {!r.attempts.length && (
                    <Button variant="ghost" size="icon" className="hover:text-red-600" onClick={() => remove(r.id)} aria-label={t('tests.unassign')}>
                      <Trash2 className="size-4" />
                    </Button>
                  )}
                </li>
              )
            })}
          </ul>
        ) : (
          <EmptyState title={t('tests.nobody_assigned')} />
        )}
      </Card>
    </div>
  )
}
