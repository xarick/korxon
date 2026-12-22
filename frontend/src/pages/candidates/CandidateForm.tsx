import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useAssessments, useSaveCandidate, useVacancies } from '@/api/resources'
import { Button, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { errorMessage, fieldErrors } from '@/lib/api'
import type { Candidate } from '@/types/api'

export function CandidateForm({ candidate, vacancyId, onClose, onSaved }: { candidate?: Candidate; vacancyId?: number; onClose: () => void; onSaved?: (id: number) => void }) {
  const { t } = useTranslation()
  const save = useSaveCandidate()
  const { data: tests = [] } = useAssessments({ status: 'published' }, !candidate)
  const { data: allVacancies = [] } = useVacancies()
  // Yopilganlari yashiriladi, lekin nomzodning hozirgi vakansiyasi qoladi
  const vacancies = allVacancies.filter((v) => v.status !== 'closed' || v.id === candidate?.vacancy?.id)
  const [vacancy, setVacancy] = useState(String(candidate?.vacancy?.id ?? vacancyId ?? ''))
  const [assessmentIds, setAssessmentIds] = useState<number[]>([])
  const { register, handleSubmit, setError, formState } = useForm({
    defaultValues: {
      full_name: candidate?.full_name ?? '',
      phone: candidate?.phone ?? '',
      email: candidate?.email ?? '',
      position_title: candidate?.position_title ?? '',
      notes: candidate?.notes ?? '',
    },
  })

  const submit = handleSubmit(async (v) => {
    const data: Record<string, unknown> = {
      full_name: v.full_name,
      phone: v.phone || null,
      email: v.email || null,
      vacancy_id: vacancy ? Number(vacancy) : null,
      position_title: v.position_title || null,
      notes: v.notes || null,
    }
    if (!candidate) data.assessment_ids = assessmentIds
    try {
      const saved = await save.mutateAsync({ id: candidate?.id, data })
      toast.success(t('common.saved'))
      onClose()
      onSaved?.(saved.id)
    } catch (e) {
      Object.entries(fieldErrors(e)).forEach(([field, message]) => setError(field as 'email', { message }))
      toast.error(errorMessage(e))
    }
  })

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={candidate ? t('candidates.edit') : t('candidates.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t('candidates.full_name')} required className="sm:col-span-2" error={formState.errors.full_name?.message}>
          <Input autoFocus {...register('full_name', { required: true })} />
        </Field>
        {vacancies.length > 0 && (
          <Field label={t('candidates.vacancy')} className="sm:col-span-2">
            <Select value={vacancy} onChange={(e) => setVacancy(e.target.value)}>
              <option value="">{t('common.not_selected')}</option>
              {vacancies.map((v) => <option key={v.id} value={v.id}>{v.title}</option>)}
            </Select>
          </Field>
        )}
        <Field label={t('candidates.position')} className="sm:col-span-2" hint={vacancy ? t('candidates.position_from_vacancy') : undefined}><Input {...register('position_title')} placeholder={t('candidates.position_placeholder')} /></Field>
        <Field label={t('common.phone')}><Input {...register('phone')} /></Field>
        <Field label={t('common.email')} error={formState.errors.email?.message}><Input type="email" {...register('email')} /></Field>
        <Field label={t('candidates.notes')} className="sm:col-span-2"><Textarea rows={2} {...register('notes')} /></Field>
        {!candidate && (
          <Field label={t('candidates.assign_tests')} className="sm:col-span-2" hint={tests.length ? undefined : t('candidates.no_published_tests')}>
            <div className="max-h-48 space-y-1 overflow-y-auto">
              {tests.map((a) => (
                <label key={a.id} className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-sm hover:bg-slate-50">
                  <input
                    type="checkbox"
                    className="size-4 rounded border-slate-300 text-brand-600"
                    checked={assessmentIds.includes(a.id)}
                    onChange={() => setAssessmentIds(assessmentIds.includes(a.id) ? assessmentIds.filter((x) => x !== a.id) : [...assessmentIds, a.id])}
                  />
                  <span className="flex-1 text-slate-800">{a.title}</span>
                  <span className="text-xs text-slate-400">{t('tests.questions_count', { count: a.questions_count })}</span>
                </label>
              ))}
            </div>
          </Field>
        )}
      </form>
    </Modal>
  )
}
