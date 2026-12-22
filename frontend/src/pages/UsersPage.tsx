import { KeyRound, Plus, Search, Send, ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useResetTotp, useRoles, useSaveUser, useUsers } from '@/api/resources'
import { Avatar, Badge, Button, Card, Checkbox, confirm, EmptyState, ErrorState, Field, Input, Modal, PageHeader, Pagination, Select, Spinner } from '@/components/ui'
import { EmployeePicker } from '@/features/employees/selects'
import { LANGUAGES } from '@/i18n'
import { errorMessage, fieldErrors } from '@/lib/api'
import { useRoleLabel } from '@/features/access/roles'
import { UserAccessModal } from '@/features/access/UserAccessModal'
import { ROLE_TONE } from '@/lib/constants'
import { formatDateTime } from '@/lib/utils'
import { useAuth, useCan } from '@/stores/auth'
import type { Role, User } from '@/types/api'

/** Rol tanlash ro'yxati: super adminni faqat super admin beradi. */
function useRoleOptions() {
  const me = useAuth((s) => s.me)
  const { data: roles = [] } = useRoles()
  return roles.filter((r) => r.code !== 'super_admin' || me?.user.role === 'super_admin').map((r) => r.code)
}

function UserForm({ user, onClose }: { user?: User; onClose: () => void }) {
  const { t } = useTranslation()
  const me = useAuth((s) => s.me)
  const save = useSaveUser()
  const resetTotp = useResetTotp()
  const [employeeName, setEmployeeName] = useState<string | null>(user?.employee_id ? user.full_name : null)
  const { register, handleSubmit, control, setError, formState } = useForm({
    defaultValues: {
      full_name: user?.full_name ?? '',
      email: user?.email ?? '',
      phone: user?.phone ?? '',
      password: '',
      role: (user?.role ?? 'employee') as Role,
      language: user?.language ?? 'uz',
      is_active: user?.is_active ?? true,
      employee_id: user?.employee_id ?? null,
    },
  })

  const roleLabel = useRoleLabel()
  const roles = useRoleOptions()
  const isSelf = user?.id === me?.user.id

  const submit = handleSubmit(async (values) => {
    const data: Record<string, unknown> = { ...values }
    if (!values.password) delete data.password
    try {
      await save.mutateAsync({ id: user?.id, data })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      Object.entries(fieldErrors(e)).forEach(([field, message]) => setError(field as 'email', { message }))
      toast.error(errorMessage(e))
    }
  })

  const onResetTotp = async () => {
    if (!user) return
    if (!(await confirm({ title: t('users.reset_2fa'), message: t('users.reset_2fa_confirm', { name: user.full_name }), danger: true }))) return
    try {
      await resetTotp.mutateAsync(user.id)
      toast.success(t('users.reset_2fa_done'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={user ? t('users.edit') : t('users.add')}
      footer={
        <>
          {user?.totp_enabled && !isSelf && (
            <Button variant="ghost" className="mr-auto text-red-600" loading={resetTotp.isPending} onClick={onResetTotp}>{t('users.reset_2fa')}</Button>
          )}
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t('users.employee')} className="sm:col-span-2">
          <Controller
            control={control}
            name="employee_id"
            render={({ field }) => (
              <EmployeePicker value={field.value} label={employeeName} onChange={(id, name) => { field.onChange(id); setEmployeeName(name) }} />
            )}
          />
        </Field>
        <Field label={t('users.full_name')} className="sm:col-span-2"><Input {...register('full_name')} /></Field>
        <Field label={t('common.email')} error={formState.errors.email?.message}><Input type="email" {...register('email')} /></Field>
        <Field label={t('common.phone')}><Input {...register('phone')} /></Field>
        <p className="-mt-2 text-xs text-slate-500 sm:col-span-2">{t('users.login_hint')}</p>
        <Field label={user ? t('users.new_password') : t('users.password')} required={!user} hint={t('users.password_hint')}>
          <Input type="password" autoComplete="new-password" {...register('password', { required: !user, minLength: 8 })} aria-invalid={!!formState.errors.password} />
        </Field>
        <Field label={t('users.role')}>
          <Select {...register('role')} disabled={isSelf}>
            {roles.map((role) => <option key={role} value={role}>{roleLabel(role)}</option>)}
          </Select>
        </Field>
        <Field label={t('users.language')}>
          <Select {...register('language')}>
            {LANGUAGES.map((lng) => <option key={lng} value={lng}>{t(`enums.language.${lng}`)}</option>)}
          </Select>
        </Field>
        <div className="flex items-end pb-2">
          <Checkbox label={t('users.is_active')} disabled={isSelf} {...register('is_active')} />
        </div>
      </form>
    </Modal>
  )
}

export default function UsersPage() {
  const { t } = useTranslation()
  const can = useCan()
  const roleLabel = useRoleLabel()
  const roles = useRoleOptions()
  const [accessFor, setAccessFor] = useState<User | null>(null)
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [role, setRole] = useState<Role | ''>('')
  const [page, setPage] = useState(1)
  const [editing, setEditing] = useState<{ user?: User } | null>(null)
  const { data, isLoading, isFetching, error, refetch } = useUsers({ q, role, page })

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(search)
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  return (
    <>
      <PageHeader
        title={t('users.title')}
        description={t('users.subtitle')}
        actions={<Button icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('users.add')}</Button>}
      />
      <Card>
        <div className="grid gap-3 border-b border-slate-100 p-4 sm:grid-cols-[2fr_1fr]">
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('common.search')} className="pl-9" />
          </div>
          <Select value={role} onChange={(e) => { setRole(e.target.value as Role | ''); setPage(1) }}>
            <option value="">{t('users.all_roles')}</option>
            {roles.map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}
          </Select>
        </div>
        {isLoading ? (
          <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
        ) : error ? (
          <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
        ) : !data?.items.length ? (
          <EmptyState icon={<ShieldCheck className="size-6" />} title={t('common.nothing_found')} />
        ) : (
          <div className={isFetching ? 'opacity-60' : undefined}>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-100 text-sm">
                <thead className="bg-slate-50/60 text-left text-xs font-medium tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="px-4 py-3">{t('users.full_name')}</th>
                    <th className="px-4 py-3">{t('users.role')}</th>
                    <th className="hidden px-4 py-3 md:table-cell">{t('users.last_login')}</th>
                    <th className="hidden px-4 py-3 sm:table-cell">{t('common.status')}</th>
                    {can('access.manage') && <th className="w-12 px-4 py-3" />}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((u) => (
                    <tr key={u.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setEditing({ user: u })}>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-3">
                          <Avatar name={u.full_name} size="sm" />
                          <div className="min-w-0">
                            <p className="flex items-center gap-1.5 truncate font-medium text-slate-900">
                              {u.full_name}
                              {u.telegram_linked && <Send className="size-3.5 text-sky-500" aria-label="Telegram" />}
                              {u.totp_enabled && <ShieldCheck className="size-3.5 text-emerald-600" aria-label={t('profile.two_factor')} />}
                            </p>
                            <p className="truncate text-xs text-slate-500">{[u.email, u.phone].filter(Boolean).join(' · ')}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3"><Badge tone={ROLE_TONE[u.role] ?? 'blue'}>{roleLabel(u.role)}</Badge></td>
                      <td className="hidden px-4 py-3 whitespace-nowrap text-slate-600 md:table-cell">
                        {u.last_login_at ? formatDateTime(u.last_login_at) : <span className="text-slate-400">{t('users.never')}</span>}
                      </td>
                      <td className="hidden px-4 py-3 sm:table-cell">
                        <Badge tone={u.is_active ? 'green' : 'gray'}>{u.is_active ? t('common.active') : t('common.inactive')}</Badge>
                      </td>
                      {can('access.manage') && (
                        <td className="px-4 py-3 text-right">
                          <Button
                            variant="ghost"
                            size="icon"
                            title={t('access.permissions')}
                            aria-label={t('access.permissions')}
                            onClick={(e) => {
                              e.stopPropagation()
                              setAccessFor(u)
                            }}
                          >
                            <KeyRound className="size-4" />
                          </Button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
          </div>
        )}
      </Card>
      {editing && <UserForm user={editing.user} onClose={() => setEditing(null)} />}
      {accessFor && <UserAccessModal user={accessFor} onClose={() => setAccessFor(null)} />}
    </>
  )
}
