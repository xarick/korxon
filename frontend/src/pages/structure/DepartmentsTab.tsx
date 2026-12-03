import { ChevronDown, ChevronRight, FolderTree, MapPin, Plus, Users } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { useDeleteDepartment, useDepartments, useSaveDepartment } from '@/api/resources'
import { Badge, Button, Card, EmptyState, ErrorState, Field, Input, Modal, PageLoader, Textarea } from '@/components/ui'
import { BranchSelect, DepartmentSelect, EmployeePicker } from '@/features/employees/selects'
import { errorMessage } from '@/lib/api'
import { toPayload } from '@/lib/forms'
import { buildTree, localized, type TreeNode } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Department } from '@/types/api'

import { RowActions } from './shared'

type Editing = { department?: Department; parentId?: number | null } | null

function DepartmentForm({ editing, onClose }: { editing: NonNullable<Editing>; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveDepartment()
  const d = editing.department
  const [headName, setHeadName] = useState(d?.head?.full_name ?? null)
  const { register, handleSubmit, control, formState } = useForm({
    defaultValues: {
      name_uz: d?.name_uz ?? '',
      name_ru: d?.name_ru ?? '',
      short_name: d?.short_name ?? '',
      code: d?.code ?? '',
      parent_id: String(d?.parent_id ?? editing.parentId ?? ''),
      branch_id: String(d?.branch_id ?? ''),
      head_employee_id: String(d?.head_employee_id ?? ''),
      phone: d?.phone ?? '',
      email: d?.email ?? '',
      location: d?.location ?? '',
      description: d?.description ?? '',
      sort_order: String(d?.sort_order ?? 0),
    },
  })

  const submit = handleSubmit(async (values) => {
    try {
      await save.mutateAsync({ id: d?.id, data: toPayload(values, ['parent_id', 'branch_id', 'head_employee_id', 'sort_order']) })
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
      title={d ? t('structure.edit_department') : editing.parentId ? t('structure.add_subdepartment') : t('structure.add_department')}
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
        <Field label={t('structure.short_name')}><Input {...register('short_name')} /></Field>
        <Field label={t('common.code')}><Input {...register('code')} /></Field>
        <Field label={t('structure.parent')}>
          <DepartmentSelect {...register('parent_id')} exclude={d?.id} placeholder={t('structure.no_parent')} />
        </Field>
        <Field label={t('structure.branch')}><BranchSelect {...register('branch_id')} /></Field>
        <Field label={t('structure.head')} className="sm:col-span-2">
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
        <Field label={t('common.phone')}><Input {...register('phone')} /></Field>
        <Field label={t('common.email')}><Input type="email" {...register('email')} /></Field>
        <Field label={t('structure.location')}><Input {...register('location')} /></Field>
        <Field label={t('common.sort_order')}><Input type="number" {...register('sort_order')} /></Field>
        <Field label={t('common.description')} className="sm:col-span-2"><Textarea {...register('description')} /></Field>
      </form>
    </Modal>
  )
}

function TreeRow({
  node,
  expanded,
  toggle,
  onEdit,
  onAddChild,
}: {
  node: TreeNode<Department>
  expanded: Set<number>
  toggle: (id: number) => void
  onEdit: (d: Department) => void
  onAddChild: (parentId: number) => void
}) {
  const { t } = useTranslation()
  const can = useCan()
  const remove = useDeleteDepartment()
  const d = node.item
  const open = expanded.has(d.id)
  const name = localized(d.name_uz, d.name_ru)

  return (
    <>
      <div className="group flex items-center gap-2 border-b border-slate-100 py-2.5 pr-3 hover:bg-slate-50" style={{ paddingLeft: 12 + node.depth * 24 }}>
        <button
          type="button"
          onClick={() => toggle(d.id)}
          className={node.children.length ? 'rounded p-0.5 text-slate-500 hover:bg-slate-200' : 'invisible p-0.5'}
        >
          {open ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
        </button>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium text-slate-900">{name}</span>
            {d.code && <Badge>{d.code}</Badge>}
            {!d.is_active && <Badge tone="amber">{t('common.inactive')}</Badge>}
          </div>
          <div className="mt-0.5 flex flex-wrap gap-x-4 text-xs text-slate-500">
            {d.head && <span>{t('structure.head')}: {d.head.full_name}</span>}
            {d.location && <span className="flex items-center gap-1"><MapPin className="size-3" />{d.location}</span>}
          </div>
        </div>
        <Link
          to={`/employees?department_id=${d.id}`}
          className="flex items-center gap-1 rounded-md px-2 py-1 text-sm text-slate-600 hover:bg-white hover:text-brand-700"
          title={t('structure.employees_link')}
        >
          <Users className="size-4" /> {d.employees_count}
        </Link>
        {can('structure.manage') && (
          <div className="flex items-center opacity-100 transition-opacity lg:opacity-0 lg:group-hover:opacity-100">
            <Button variant="ghost" size="icon" onClick={() => onAddChild(d.id)} aria-label={t('structure.add_subdepartment')}>
              <Plus className="size-4" />
            </Button>
            <RowActions name={name} id={d.id} remove={remove} onEdit={() => onEdit(d)} />
          </div>
        )}
      </div>
      {open &&
        node.children.map((child) => (
          <TreeRow key={child.item.id} node={child} expanded={expanded} toggle={toggle} onEdit={onEdit} onAddChild={onAddChild} />
        ))}
    </>
  )
}

export function DepartmentsTab() {
  const { t } = useTranslation()
  const can = useCan()
  const { data, isLoading, error, refetch } = useDepartments()
  const tree = useMemo(() => buildTree(data ?? []), [data])
  const [expanded, setExpanded] = useState<Set<number> | null>(null)
  const [editing, setEditing] = useState<Editing>(null)

  if (isLoading) return <PageLoader />
  if (error) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  // Standart holatda birinchi daraja ochiq
  const openIds = expanded ?? new Set(tree.map((n) => n.item.id))
  const toggle = (id: number) => {
    const next = new Set(openIds)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setExpanded(next)
  }

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={() => setExpanded(new Set((data ?? []).map((d) => d.id)))}>{t('structure.expand_all')}</Button>
          <Button variant="ghost" size="sm" onClick={() => setExpanded(new Set())}>{t('structure.collapse_all')}</Button>
        </div>
        {can('structure.manage') && (
          <Button size="sm" icon={<Plus className="size-4" />} onClick={() => setEditing({ parentId: null })}>
            {t('structure.add_department')}
          </Button>
        )}
      </div>
      {tree.length === 0 ? (
        <EmptyState icon={<FolderTree className="size-6" />} title={t('common.empty')} />
      ) : (
        tree.map((node) => (
          <TreeRow
            key={node.item.id}
            node={node}
            expanded={openIds}
            toggle={toggle}
            onEdit={(department) => setEditing({ department })}
            onAddChild={(parentId) => setEditing({ parentId })}
          />
        ))
      )}
      {editing && <DepartmentForm editing={editing} onClose={() => setEditing(null)} />}
    </Card>
  )
}
