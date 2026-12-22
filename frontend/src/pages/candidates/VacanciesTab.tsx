import { BriefcaseBusiness, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDeleteVacancy, useDepartments, usePositions, useSaveVacancy, useVacancies } from '@/api/resources'
import { Badge, Button, Card, confirm, EmptyState, ErrorState, Field, Input, Modal, Select, Spinner, Textarea } from '@/components/ui'
import { DepartmentSelect, PositionSelect } from '@/features/employees/selects'
import { errorMessage } from '@/lib/api'
import { toPayload } from '@/lib/forms'
import { deptName, formatDate, positionTitle } from '@/lib/utils'
import type { Vacancy } from '@/types/api'

import { VACANCY_STATUSES, VACANCY_TONE } from './meta'

export function VacanciesTab({ onShow }: { onShow: (id: number) => void }) {
  const { t } = useTranslation()
  const { data, isLoading, error, refetch } = useVacancies()
  const remove = useDeleteVacancy()
  const [editing, setEditing] = useState<{ vacancy?: Vacancy } | null>(null)
  const add = <Button icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('candidates.vacancy_add')}</Button>

  const onDelete = async (v: Vacancy) => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('candidates.vacancy_delete', { name: v.title }), danger: true }))) return
    remove.mutate(v.id, { onError: (e) => toast.error(errorMessage(e)) })
  }

  return (
    <>
      <Card>
        {isLoading ? (
          <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
        ) : error ? (
          <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
        ) : !data?.length ? (
          <EmptyState icon={<BriefcaseBusiness className="size-6" />} title={t('candidates.no_vacancies')} description={t('candidates.no_vacancies_hint')} action={add} />
        ) : (
          <>
            <div className="flex justify-end border-b border-slate-100 p-4">{add}</div>
            <ul className="divide-y divide-slate-100">
              {data.map((v) => (
                <li key={v.id} className="flex flex-wrap items-center gap-3 px-4 py-3 hover:bg-slate-50">
                  <button type="button" className="min-w-0 flex-1 text-left" onClick={() => onShow(v.id)}>
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-slate-900">{v.title}</span>
                      <Badge tone={VACANCY_TONE[v.status]}>{t(`candidates.vacancy_status.${v.status}`)}</Badge>
                    </span>
                    <span className="block truncate text-xs text-slate-500">
                      {[deptName(v.department), positionTitle(v.position), formatDate(v.created_at)].filter(Boolean).join(' · ')}
                    </span>
                  </button>
                  <span className="text-right text-sm text-slate-600">
                    <span className="block">{t('candidates.hired_of', { done: v.candidates_hired, total: v.headcount })}</span>
                    <span className="block text-xs text-slate-400">{t('candidates.active_count', { count: v.candidates_active })}</span>
                  </span>
                  <span className="flex">
                    <Button variant="ghost" size="icon" aria-label={t('common.edit')} onClick={() => setEditing({ vacancy: v })}><Pencil className="size-4" /></Button>
                    <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('common.delete')} onClick={() => onDelete(v)}><Trash2 className="size-4" /></Button>
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>
      {editing && <VacancyForm vacancy={editing.vacancy} onClose={() => setEditing(null)} />}
    </>
  )
}

function VacancyForm({ vacancy, onClose }: { vacancy?: Vacancy; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveVacancy()
  // Variantlar yuklangach select'larda tanlangan qiymat ko'rinishi uchun
  const lists = [useDepartments(), usePositions()]
  const ready = lists.every((q) => q.data)
  const { register, handleSubmit } = useForm({
    defaultValues: {
      title: vacancy?.title ?? '',
      department_id: String(vacancy?.department_id ?? ''),
      position_id: String(vacancy?.position_id ?? ''),
      headcount: String(vacancy?.headcount ?? 1),
      status: vacancy?.status ?? 'open',
      description: vacancy?.description ?? '',
    },
  })
  const submit = handleSubmit(async (values) => {
    try {
      await save.mutateAsync({ id: vacancy?.id, data: toPayload(values, ['department_id', 'position_id', 'headcount']) })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  })

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={vacancy ? vacancy.title : t('candidates.vacancy_add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!ready} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      {!ready ? (
        <div className="flex justify-center py-10"><Spinner /></div>
      ) : (
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <Field label={t('common.name')} required className="sm:col-span-2"><Input autoFocus maxLength={255} placeholder={t('candidates.position_placeholder')} {...register('title', { required: true })} /></Field>
          <Field label={t('tasks.fields.department')}><DepartmentSelect {...register('department_id')} /></Field>
          <Field label={t('employees.fields.position_id')}><PositionSelect {...register('position_id')} /></Field>
          <Field label={t('candidates.headcount')}><Input type="number" min={1} max={1000} {...register('headcount', { required: true, min: 1 })} /></Field>
          <Field label={t('common.status')}>
            <Select {...register('status')}>
              {VACANCY_STATUSES.map((s) => <option key={s} value={s}>{t(`candidates.vacancy_status.${s}`)}</option>)}
            </Select>
          </Field>
          <Field label={t('common.description')} className="sm:col-span-2"><Textarea rows={5} {...register('description')} /></Field>
        </form>
      )}
    </Modal>
  )
}
