import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'

import { useBranches, useDepartments, useHireCandidate, usePositions } from '@/api/resources'
import { Button, Field, Input, Modal, Spinner } from '@/components/ui'
import { BranchSelect, DepartmentSelect, PositionSelect } from '@/features/employees/selects'
import { errorMessage } from '@/lib/api'
import { toPayload } from '@/lib/forms'
import { localDay } from '@/lib/utils'
import type { CandidateDetail } from '@/types/api'

/** Nomzoddan xodim kartasini yaratish. */
export function HireModal({ candidate, onClose }: { candidate: CandidateDetail; onClose: () => void }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const hire = useHireCandidate(candidate.id)
  // Ro'yxatlar yuklangach ochiladi: aks holda tanlangan bo'lim/lavozim ko'rinmay qoladi
  const lists = [useBranches(), useDepartments(), usePositions()]
  const ready = lists.every((q) => q.data)
  const [last = '', first = '', ...rest] = candidate.full_name.trim().split(/\s+/)
  const { register, handleSubmit } = useForm({
    defaultValues: {
      last_name: last,
      first_name: first,
      middle_name: rest.join(' '),
      branch_id: '',
      department_id: String(candidate.vacancy?.department_id ?? ''),
      position_id: String(candidate.vacancy?.position_id ?? ''),
      hire_date: localDay(),
      probation_end_date: '',
    },
  })

  const submit = handleSubmit(async (values) => {
    try {
      const result = await hire.mutateAsync(toPayload(values, ['branch_id', 'department_id', 'position_id']))
      toast.success(t('candidates.hired'))
      navigate(`/employees/${result.employee_id}`)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  })

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t('candidates.hire')}
      description={t('candidates.hire_hint')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={hire.isPending} disabled={!ready} onClick={submit}>{t('candidates.hire')}</Button>
        </>
      }
    >
      {!ready ? (
        <div className="flex justify-center py-10"><Spinner /></div>
      ) : (
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <Field label={t('employees.fields.last_name')} required><Input {...register('last_name', { required: true })} /></Field>
          <Field label={t('employees.fields.first_name')} required><Input {...register('first_name', { required: true })} /></Field>
          <Field label={t('employees.fields.middle_name')}><Input {...register('middle_name')} /></Field>
          <Field label={t('employees.fields.branch_id')}><BranchSelect {...register('branch_id')} /></Field>
          <Field label={t('employees.fields.department_id')}><DepartmentSelect {...register('department_id')} /></Field>
          <Field label={t('employees.fields.position_id')}><PositionSelect {...register('position_id')} /></Field>
          <Field label={t('employees.fields.hire_date')} required><Input type="date" {...register('hire_date', { required: true })} /></Field>
          <Field label={t('employees.fields.probation_end_date')} hint={t('candidates.probation_hint')}><Input type="date" {...register('probation_end_date')} /></Field>
        </form>
      )}
    </Modal>
  )
}
