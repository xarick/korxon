import { Check, Lock, Pencil, Plus, Trash2, Undo2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDeleteRole, usePermissionCatalog, useRoles, useSaveRole } from '@/api/resources'
import { Button, Card, confirm, ErrorState, Field, Input, Modal, Select, Spinner, Textarea } from '@/components/ui'
import { useRoleLabel } from '@/features/access/roles'
import { errorMessage, fieldErrors } from '@/lib/api'
import { cn } from '@/lib/utils'
import { useAuth } from '@/stores/auth'
import type { AccessRole, Permission } from '@/types/api'

/** Rollar × ruxsatlar matritsasi. O'zgarishlar yig'iladi va bitta tugma bilan saqlanadi. */
export function RolesTab() {
  const { t } = useTranslation()
  const roleLabel = useRoleLabel()
  const mine = useAuth((s) => s.me?.permissions ?? [])
  const { data: roles, isLoading, error, refetch } = useRoles()
  const { data: catalog } = usePermissionCatalog()
  const save = useSaveRole()
  const remove = useDeleteRole()
  const [draft, setDraft] = useState<Record<number, Permission[]>>({})
  const [editing, setEditing] = useState<{ role?: AccessRole } | null>(null)

  const changed = useMemo(
    () =>
      (roles ?? []).filter((r) => {
        const d = draft[r.id]
        return d && (d.length !== r.permissions.length || d.some((p) => !r.permissions.includes(p)))
      }),
    [roles, draft],
  )

  if (isLoading || !catalog) return <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
  if (error || !roles) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const permsOf = (r: AccessRole) => draft[r.id] ?? r.permissions
  const toggle = (r: AccessRole, p: Permission) => {
    const current = permsOf(r)
    setDraft({ ...draft, [r.id]: current.includes(p) ? current.filter((x) => x !== p) : [...current, p] })
  }

  const saveAll = async () => {
    try {
      for (const r of changed) await save.mutateAsync({ id: r.id, data: { permissions: draft[r.id] } })
      setDraft({})
      toast.success(t('common.saved'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const del = async (r: AccessRole) => {
    if (!(await confirm({ title: t('access.delete_role'), message: t('access.delete_role_confirm', { name: roleLabel(r.code) }), danger: true }))) return
    try {
      await remove.mutateAsync(r.id)
      toast.success(t('common.deleted'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <>
      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-4">
          <p className="flex-1 text-sm text-slate-500">{t('access.matrix_hint')}</p>
          {changed.length > 0 && (
            <>
              <Button variant="secondary" size="sm" icon={<Undo2 className="size-4" />} onClick={() => setDraft({})}>{t('common.reset')}</Button>
              <Button size="sm" loading={save.isPending} icon={<Check className="size-4" />} onClick={saveAll}>
                {t('access.save_changes', { count: changed.length })}
              </Button>
            </>
          )}
          <Button size="sm" variant={changed.length ? 'secondary' : 'primary'} icon={<Plus className="size-4" />} onClick={() => setEditing({})}>
            {t('access.add_role')}
          </Button>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100">
                <th className="sticky left-0 z-10 min-w-64 bg-white px-4 py-3 text-left text-xs font-medium text-slate-500">{t('access.permission')}</th>
                {roles.map((r) => (
                  <th key={r.id} className="min-w-32 px-2 py-3 text-center align-bottom">
                    <div className="group flex flex-col items-center gap-1">
                      <span className="font-medium text-slate-800">{roleLabel(r.code)}</span>
                      <span className="text-xs font-normal text-slate-400">{t('access.users_count', { count: r.users_count })}</span>
                      <span className="flex gap-0.5 opacity-60 group-hover:opacity-100">
                        {r.code !== 'super_admin' && (
                          <button type="button" onClick={() => setEditing({ role: r })} className="rounded p-1 text-slate-500 hover:bg-slate-100" aria-label={t('common.edit')}>
                            <Pencil className="size-3.5" />
                          </button>
                        )}
                        {!r.is_system && (
                          <button type="button" onClick={() => del(r)} className="rounded p-1 text-slate-500 hover:bg-red-50 hover:text-red-600" aria-label={t('common.delete')}>
                            <Trash2 className="size-3.5" />
                          </button>
                        )}
                      </span>
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {catalog.map((group) => [
                <tr key={group.module} className="bg-slate-50">
                  <td colSpan={roles.length + 1} className="sticky left-0 px-4 py-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                    {t(`access.modules.${group.module}`)}
                  </td>
                </tr>,
                ...group.permissions.map((p) => (
                  <tr key={p} className="border-b border-slate-100 hover:bg-slate-50/50">
                    <td className="sticky left-0 z-10 bg-white px-4 py-2">
                      <span className="block text-slate-800">{t(`access.perms.${p}`)}</span>
                      <code className="text-[11px] text-slate-400">{p}</code>
                    </td>
                    {roles.map((r) => {
                      const superAdmin = r.code === 'super_admin'
                      const on = superAdmin || permsOf(r).includes(p)
                      const dirty = !superAdmin && draft[r.id] !== undefined && on !== r.permissions.includes(p)
                      const locked = superAdmin || (!mine.includes(p) && !on)
                      return (
                        <td key={r.id} className="px-2 py-2 text-center">
                          <button
                            type="button"
                            disabled={locked}
                            onClick={() => toggle(r, p)}
                            aria-pressed={on}
                            aria-label={`${roleLabel(r.code)}: ${t(`access.perms.${p}`)}`}
                            className={cn(
                              'inline-flex size-7 items-center justify-center rounded-md border transition-colors',
                              on ? 'border-brand-600 bg-brand-600 text-white' : 'border-slate-300 bg-white text-transparent hover:border-brand-400',
                              dirty && 'ring-2 ring-amber-400 ring-offset-1',
                              locked && 'cursor-not-allowed opacity-50',
                            )}
                          >
                            {superAdmin ? <Lock className="size-3.5" /> : <Check className="size-4" />}
                          </button>
                        </td>
                      )
                    })}
                  </tr>
                )),
              ])}
            </tbody>
          </table>
        </div>
      </Card>
      {editing && <RoleForm role={editing.role} roles={roles} onClose={() => setEditing(null)} />}
    </>
  )
}

function RoleForm({ role, roles, onClose }: { role?: AccessRole; roles: AccessRole[]; onClose: () => void }) {
  const { t } = useTranslation()
  const roleLabel = useRoleLabel()
  const save = useSaveRole()
  const { register, handleSubmit, setError, formState } = useForm({
    defaultValues: { code: role?.code ?? '', name_uz: role?.name_uz ?? '', name_ru: role?.name_ru ?? '', description: role?.description ?? '', copy_from: '' },
  })

  const submit = handleSubmit(async ({ copy_from, code, ...values }) => {
    const data: Record<string, unknown> = { ...values, name_ru: values.name_ru || null, description: values.description || null }
    if (!role) {
      data.code = code
      data.permissions = roles.find((r) => r.code === copy_from)?.permissions ?? []
    }
    try {
      await save.mutateAsync({ id: role?.id, data })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      Object.entries(fieldErrors(e)).forEach(([field, message]) => setError(field as 'code', { message }))
      toast.error(errorMessage(e))
    }
  })

  return (
    <Modal
      open
      onClose={onClose}
      title={role ? t('access.edit_role') : t('access.add_role')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <form onSubmit={submit} className="grid gap-4">
        {!role && (
          <Field label={t('access.role_code')} hint={t('access.role_code_hint')} required error={formState.errors.code?.message}>
            <Input {...register('code', { required: true, pattern: /^[a-z][a-z0-9_]{1,31}$/ })} placeholder="hr_specialist" aria-invalid={!!formState.errors.code} />
          </Field>
        )}
        <Field label={t('common.name_uz')} required><Input {...register('name_uz', { required: true })} /></Field>
        <Field label={t('common.name_ru')}><Input {...register('name_ru')} /></Field>
        <Field label={t('common.description')}><Textarea rows={2} {...register('description')} /></Field>
        {!role && (
          <Field label={t('access.copy_from')}>
            <Select {...register('copy_from')}>
              <option value="">{t('access.copy_none')}</option>
              {roles.filter((r) => r.code !== 'super_admin').map((r) => <option key={r.code} value={r.code}>{roleLabel(r.code)}</option>)}
            </Select>
          </Field>
        )}
      </form>
    </Modal>
  )
}
