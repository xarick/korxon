import { CheckCircle2, Circle, GraduationCap, KeyRound, Package, Pencil, RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { useCompleteStep, useReopenStep, useUpdateStep } from '@/api/modules'
import { Button, confirm, Field, Input, Modal, Textarea } from '@/components/ui'
import { UserPicker } from '@/features/users/UserPicker'
import { attempt } from '@/lib/attempt'
import { cn, formatDate, localDay } from '@/lib/utils'
import type { ProcessStep } from '@/types/modules'

const ACTION_ICON = { return_assets: Package, close_account: KeyRound, course: GraduationCap }

interface StepItemProps {
  step: ProcessStep
  /** «Mening bosqichlarim»da — kim haqida */
  employee?: string
  processId?: number
  /** Boshqaruvchi: mas'ul va muddatni almashtirish, qayta ochish */
  editable?: boolean
}

export function StepItem({ step, employee, processId, editable }: StepItemProps) {
  const { t } = useTranslation()
  const complete = useCompleteStep()
  const reopen = useReopenStep()
  const [modal, setModal] = useState<'complete' | 'edit' | null>(null)
  const [note, setNote] = useState('')
  const done = !!step.done_at
  const overdue = !done && step.due_date < localDay()
  const Icon = step.action === 'none' ? null : ACTION_ICON[step.action]

  const finish = async () => {
    if (step.action === 'close_account') {
      const ok = await confirm({ title: t('onboarding.close_account_title'), message: t('onboarding.close_account_confirm'), confirmText: t('onboarding.complete'), danger: true })
      if (!ok) return
    }
    if (await attempt(() => complete.mutateAsync({ id: step.id, note }), t('onboarding.step_done'))) setModal(null)
  }

  return (
    <li className="flex items-start gap-3 px-5 py-4">
      {done ? <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald-600" /> : <Circle className="mt-0.5 size-5 shrink-0 text-slate-300" />}
      <div className="min-w-0 flex-1">
        <p className={cn('text-sm font-medium', done ? 'text-slate-500 line-through' : 'text-slate-900')}>{step.title}</p>
        {step.description && <p className="mt-0.5 text-sm whitespace-pre-line text-slate-600">{step.description}</p>}
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
          {employee && <Link className="font-medium text-brand-700 hover:underline" to={`/onboarding?open=${processId}`}>{employee}</Link>}
          {!employee && !done && step.assignee && <span>{step.assignee.full_name}</span>}
          {done ? (
            <span>{t('onboarding.done_by', { name: step.done_by?.full_name ?? '—', date: formatDate(step.done_at) })}</span>
          ) : (
            <span className={cn(overdue && 'font-medium text-red-600')}>{t('tests.due', { date: formatDate(step.due_date) })}</span>
          )}
          {Icon && (
            <span className="inline-flex items-center gap-1">
              <Icon className="size-3.5" />
              {step.course ? <Link className="text-brand-700 hover:underline" to={`/courses/${step.course.id}`}>{step.course.title}</Link> : t(`onboarding.actions.${step.action}`)}
            </span>
          )}
        </div>
        {step.note && <p className="mt-1 rounded bg-slate-50 px-2 py-1 text-sm text-slate-600">{step.note}</p>}
      </div>
      <div className="flex shrink-0 gap-1">
        {editable && !done && (
          <Button variant="ghost" size="icon" aria-label={t('common.edit')} onClick={() => setModal('edit')}><Pencil className="size-4" /></Button>
        )}
        {editable && done && (
          <Button variant="ghost" size="icon" aria-label={t('onboarding.reopen')} title={t('onboarding.reopen')} loading={reopen.isPending} onClick={() => attempt(() => reopen.mutateAsync(step.id))}>
            <RotateCcw className="size-4" />
          </Button>
        )}
        {step.can_complete && !done && <Button size="sm" variant="outline" onClick={() => setModal('complete')}>{t('onboarding.complete')}</Button>}
      </div>
      {modal === 'complete' && (
        <Modal
          open
          onClose={() => setModal(null)}
          title={step.title}
          footer={
            <>
              <Button variant="secondary" onClick={() => setModal(null)}>{t('common.cancel')}</Button>
              <Button loading={complete.isPending} onClick={finish}>{t('onboarding.complete')}</Button>
            </>
          }
        >
          <Field label={t('onboarding.note')}><Textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} autoFocus /></Field>
        </Modal>
      )}
      {modal === 'edit' && <EditStep step={step} onClose={() => setModal(null)} />}
    </li>
  )
}

function EditStep({ step, onClose }: { step: ProcessStep; onClose: () => void }) {
  const { t } = useTranslation()
  const update = useUpdateStep()
  const [assignee, setAssignee] = useState({ id: step.assignee?.id ?? null, name: step.assignee?.full_name ?? null })
  const [due, setDue] = useState(step.due_date)
  const submit = async () => {
    if (await attempt(() => update.mutateAsync({ id: step.id, data: { assignee_id: assignee.id, due_date: due } }), t('common.saved'))) onClose()
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={step.title}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={update.isPending} disabled={!assignee.id || !due} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('onboarding.assignee')} required><UserPicker value={assignee.id} label={assignee.name} onChange={(id, name) => setAssignee({ id, name })} /></Field>
        <Field label={t('onboarding.due_date')} required><Input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></Field>
      </div>
    </Modal>
  )
}
