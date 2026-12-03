import { Briefcase, Plus } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDeletePosition, useDepartments, usePositions, useSavePosition } from '@/api/resources'
import { Badge, Button, Card, EmptyState, ErrorState, Field, Input, Modal, PageLoader, Textarea } from '@/components/ui'
import { DepartmentSelect, EnumSelect } from '@/features/employees/selects'
import { errorMessage } from '@/lib/api'
import { toPayload } from '@/lib/forms'
import { formatMoney, localized } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Position } from '@/types/api'

import { RowActions } from './shared'

function PositionForm({ position, onClose }: { position?: Position; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSavePosition()
  const p = position
  const { register, handleSubmit, formState } = useForm({
    defaultValues: {
      title_uz: p?.title_uz ?? '',
      title_ru: p?.title_ru ?? '',
      code: p?.code ?? '',
      department_id: String(p?.department_id ?? ''),
      category: p?.category ?? '',
      grade: p?.grade ?? '',
      headcount: String(p?.headcount ?? ''),
      min_salary: p?.min_salary ?? '',
      max_salary: p?.max_salary ?? '',
      description: p?.description ?? '',
      requirements: p?.requirements ?? '',
      responsibilities: p?.responsibilities ?? '',
    },
  })

  const submit = handleSubmit(async (values) => {
    try {
      await save.mutateAsync({ id: p?.id, data: toPayload(values, ['department_id', 'headcount']) })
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
      title={p ? t('structure.edit_position') : t('structure.add_position')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t('structure.title_uz')} required error={formState.errors.title_uz && t('common.required')}>
          <Input {...register('title_uz', { required: true })} autoFocus />
        </Field>
        <Field label={t('structure.title_ru')}><Input {...register('title_ru')} /></Field>
        <Field label={t('structure.department')}><DepartmentSelect {...register('department_id')} /></Field>
        <Field label={t('structure.category')}><EnumSelect enumName="position_category" {...register('category')} /></Field>
        <Field label={t('common.code')}><Input {...register('code')} /></Field>
        <Field label={t('structure.grade')}><Input {...register('grade')} /></Field>
        <Field label={t('structure.min_salary')}><Input inputMode="decimal" {...register('min_salary')} /></Field>
        <Field label={t('structure.max_salary')}><Input inputMode="decimal" {...register('max_salary')} /></Field>
        <Field label={t('structure.headcount')}><Input type="number" min={0} {...register('headcount')} /></Field>
        <Field label={t('common.description')} className="sm:col-span-2"><Textarea {...register('description')} /></Field>
        <Field label={t('structure.responsibilities')} className="sm:col-span-2"><Textarea {...register('responsibilities')} /></Field>
        <Field label={t('structure.requirements')} className="sm:col-span-2"><Textarea {...register('requirements')} /></Field>
      </form>
    </Modal>
  )
}

export function PositionsTab() {
  const { t } = useTranslation()
  const can = useCan()
  const { data, isLoading, error, refetch } = usePositions()
  const { data: departments = [] } = useDepartments()
  const remove = useDeletePosition()
  const [editing, setEditing] = useState<{ position?: Position } | null>(null)

  if (isLoading) return <PageLoader />
  if (error) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const departmentName = (id: number | null) => {
    const d = departments.find((x) => x.id === id)
    return d ? localized(d.name_uz, d.name_ru) : '—'
  }

  return (
    <Card>
      {can('structure.manage') && (
        <div className="flex justify-end border-b border-slate-100 px-4 py-3">
          <Button size="sm" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('structure.add_position')}</Button>
        </div>
      )}
      {!data?.length ? (
        <EmptyState icon={<Briefcase className="size-6" />} title={t('common.empty')} />
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-100 text-sm">
            <thead className="bg-slate-50/60 text-left text-xs font-medium tracking-wide text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-3">{t('common.name')}</th>
                <th className="hidden px-4 py-3 md:table-cell">{t('structure.department')}</th>
                <th className="hidden px-4 py-3 lg:table-cell">{t('structure.category')}</th>
                <th className="hidden px-4 py-3 lg:table-cell">{t('structure.min_salary')} – {t('structure.max_salary')}</th>
                <th className="px-4 py-3 text-right">{t('common.employees_count')}</th>
                {can('structure.manage') && <th className="w-24" />}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <span className="font-medium text-slate-900">{localized(p.title_uz, p.title_ru)}</span>
                    {p.code && <span className="ml-2 text-xs text-slate-400">{p.code}</span>}
                  </td>
                  <td className="hidden px-4 py-3 text-slate-600 md:table-cell">{departmentName(p.department_id)}</td>
                  <td className="hidden px-4 py-3 lg:table-cell">{p.category ? <Badge>{t(`enums.position_category.${p.category}`)}</Badge> : '—'}</td>
                  <td className="hidden px-4 py-3 whitespace-nowrap text-slate-600 lg:table-cell">
                    {p.min_salary || p.max_salary ? `${formatMoney(p.min_salary, '')} – ${formatMoney(p.max_salary)}` : '—'}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{p.employees_count}</td>
                  {can('structure.manage') && (
                    <td className="px-2 py-1">
                      <RowActions name={localized(p.title_uz, p.title_ru)} id={p.id} remove={remove} onEdit={() => setEditing({ position: p })} />
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && <PositionForm position={editing.position} onClose={() => setEditing(null)} />}
    </Card>
  )
}
