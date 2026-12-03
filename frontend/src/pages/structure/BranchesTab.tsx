import { Building, MapPin, Phone, Plus, Users } from 'lucide-react'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useBranches, useDeleteBranch, useSaveBranch } from '@/api/resources'
import { Badge, Button, Card, Checkbox, EmptyState, ErrorState, Field, Input, Modal, PageLoader, Textarea } from '@/components/ui'
import { EmployeePicker } from '@/features/employees/selects'
import { errorMessage } from '@/lib/api'
import { toPayload } from '@/lib/forms'
import { localized } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Branch } from '@/types/api'

import { RowActions } from './shared'

function BranchForm({ branch, onClose }: { branch?: Branch; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveBranch()
  const b = branch
  const [headName, setHeadName] = useState(b?.head?.full_name ?? null)
  const { register, handleSubmit, control, formState } = useForm({
    defaultValues: {
      name_uz: b?.name_uz ?? '',
      name_ru: b?.name_ru ?? '',
      code: b?.code ?? '',
      region: b?.region ?? '',
      district: b?.district ?? '',
      address: b?.address ?? '',
      phone: b?.phone ?? '',
      email: b?.email ?? '',
      head_employee_id: String(b?.head_employee_id ?? ''),
      is_main: b?.is_main ?? false,
      is_active: b?.is_active ?? true,
      notes: b?.notes ?? '',
    },
  })

  const submit = handleSubmit(async (values) => {
    try {
      await save.mutateAsync({ id: b?.id, data: toPayload(values, ['head_employee_id']) })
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
      title={b ? t('structure.edit_branch') : t('structure.add_branch')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t('common.name_uz')} required error={formState.errors.name_uz && t('common.required')}>
          <Input {...register('name_uz', { required: true })} autoFocus />
        </Field>
        <Field label={t('common.name_ru')}><Input {...register('name_ru')} /></Field>
        <Field label={t('common.code')}><Input {...register('code')} /></Field>
        <Field label={t('common.phone')}><Input {...register('phone')} /></Field>
        <Field label={t('structure.region')}><Input {...register('region')} /></Field>
        <Field label={t('structure.district')}><Input {...register('district')} /></Field>
        <Field label={t('common.address')} className="sm:col-span-2"><Input {...register('address')} /></Field>
        <Field label={t('common.email')}><Input type="email" {...register('email')} /></Field>
        <Field label={t('structure.head')}>
          <Controller
            control={control}
            name="head_employee_id"
            render={({ field }) => (
              <EmployeePicker
                value={field.value ? Number(field.value) : null}
                label={headName}
                onChange={(id, name) => {
                  field.onChange(id ? String(id) : '')
                  setHeadName(name)
                }}
              />
            )}
          />
        </Field>
        <Field label={t('structure.notes')} className="sm:col-span-2"><Textarea {...register('notes')} /></Field>
        <div className="flex gap-6 sm:col-span-2">
          <Checkbox label={t('structure.is_main')} {...register('is_main')} />
          <Checkbox label={t('common.active')} {...register('is_active')} />
        </div>
      </form>
    </Modal>
  )
}

export function BranchesTab() {
  const { t } = useTranslation()
  const can = useCan()
  const { data, isLoading, error, refetch } = useBranches()
  const remove = useDeleteBranch()
  const [editing, setEditing] = useState<{ branch?: Branch } | null>(null)

  if (isLoading) return <PageLoader />
  if (error) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  return (
    <>
      {can('structure.manage') && (
        <div className="mb-4 flex justify-end">
          <Button size="sm" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('structure.add_branch')}</Button>
        </div>
      )}
      {!data?.length ? (
        <Card>
          <EmptyState icon={<Building className="size-6" />} title={t('common.empty')} />
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data.map((b) => (
            <Card key={b.id} className="flex flex-col p-5">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-semibold text-slate-900">{localized(b.name_uz, b.name_ru)}</p>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {b.is_main && <Badge tone="blue">{t('structure.is_main')}</Badge>}
                    {b.code && <Badge>{b.code}</Badge>}
                    {!b.is_active && <Badge tone="amber">{t('common.inactive')}</Badge>}
                  </div>
                </div>
                {can('structure.manage') && (
                  <RowActions name={localized(b.name_uz, b.name_ru)} id={b.id} remove={remove} onEdit={() => setEditing({ branch: b })} />
                )}
              </div>
              <div className="mt-4 space-y-1.5 text-sm text-slate-600">
                {(b.region || b.address) && (
                  <p className="flex gap-2"><MapPin className="mt-0.5 size-4 shrink-0 text-slate-400" />{[b.region, b.district, b.address].filter(Boolean).join(', ')}</p>
                )}
                {b.phone && <p className="flex gap-2"><Phone className="mt-0.5 size-4 shrink-0 text-slate-400" />{b.phone}</p>}
                {b.head && <p className="text-slate-500">{t('structure.head')}: <span className="text-slate-700">{b.head.full_name}</span></p>}
              </div>
              <p className="mt-auto flex items-center gap-1.5 pt-4 text-sm text-slate-500">
                <Users className="size-4" /> {b.employees_count}
              </p>
            </Card>
          ))}
        </div>
      )}
      {editing && <BranchForm branch={editing.branch} onClose={() => setEditing(null)} />}
    </>
  )
}
