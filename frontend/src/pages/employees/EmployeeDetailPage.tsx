import { ArrowLeft, KeyRound, Lock, Mail, Pencil, Phone, Send, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'

import { useDeleteEmployee, useEmployee, useSaveUser } from '@/api/resources'
import { Avatar, Badge, Button, Card, CardHeader, confirm, ErrorState, Field, InfoItem, Input, Modal, PageLoader, Select } from '@/components/ui'
import { SECTIONS, type FieldDef } from '@/features/employees/fields'
import { PhotoEditor } from '@/features/employees/PhotoEditor'
import { useModules } from '@/features/modules/modules'
import { VacationCard } from '@/features/employees/VacationCard'
import { errorMessage } from '@/lib/api'
import { ROLES, STATUS_TONE } from '@/lib/constants'
import { deptName, formatDate, formatMoney, localized, positionTitle } from '@/lib/utils'
import { useAuth, useCan } from '@/stores/auth'
import type { Employee, Role } from '@/types/api'
import { EmployeeAssetsCard } from '@/features/assets/HeldAssets'

function displayValue(employee: Employee, field: FieldDef, t: (key: string) => string): React.ReactNode {
  const value = employee[field.name]
  switch (field.type) {
    case 'enum':
      return value ? t(`enums.${field.enumName}.${value}`) : null
    case 'date':
      return formatDate(value as string | null)
    case 'branch':
      return employee.branch ? localized(employee.branch.name_uz, employee.branch.name_ru) : null
    case 'department':
      return employee.department ? <Link className="text-brand-700 hover:underline" to={`/employees?department_id=${employee.department.id}`}>{deptName(employee.department)}</Link> : null
    case 'position':
      return positionTitle(employee.position) || null
    case 'manager':
      return employee.manager ? <Link className="text-brand-700 hover:underline" to={`/employees/${employee.manager.id}`}>{employee.manager.full_name}</Link> : null
    default:
      if (field.name === 'salary') return formatMoney(value as string | null, (employee.salary_currency as string) || 'UZS')
      return (value as string | number | null) ?? null
  }
}

function CreateAccountModal({ employee, onClose }: { employee: Employee; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveUser()
  const { register, handleSubmit } = useForm({
    defaultValues: { email: employee.email ?? '', phone: employee.phone ?? '', password: '', role: 'employee' as Role },
  })
  const isSuperAdmin = useAuth((st) => st.me?.user.role === 'super_admin')

  const submit = handleSubmit(async (values) => {
    try {
      await save.mutateAsync({ data: { ...values, employee_id: employee.id } })
      toast.success(t('employees.account_created'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  })

  return (
    <Modal
      open
      onClose={onClose}
      title={t('employees.create_account')}
      description={employee.full_name}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.create')}</Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4">
        <p className="text-xs text-slate-500">{t('users.login_hint')}</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('common.email')}><Input type="email" {...register('email')} /></Field>
          <Field label={t('common.phone')}><Input {...register('phone')} /></Field>
        </div>
        <Field label={t('users.password')} required hint={t('users.password_hint').split('.')[0]}>
          <Input type="password" autoComplete="new-password" {...register('password', { required: true, minLength: 8 })} />
        </Field>
        <Field label={t('users.role')}>
          <Select {...register('role')}>
            {ROLES.filter((r) => r !== 'super_admin' || isSuperAdmin).map((role) => (
              <option key={role} value={role}>{t(`roles.${role}`)}</option>
            ))}
          </Select>
        </Field>
      </form>
    </Modal>
  )
}

export default function EmployeeDetailPage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const navigate = useNavigate()
  const can = useCan()
  const enabled = useModules()
  const { data: employee, isLoading, error, refetch } = useEmployee(Number(id))
  const remove = useDeleteEmployee()
  const [accountOpen, setAccountOpen] = useState(false)
  const myEmployeeId = useAuth((s) => s.me?.employee?.id)

  if (isLoading) return <PageLoader />
  if (error || !employee) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const onDelete = async () => {
    const ok = await confirm({ title: t('common.confirm_delete_title'), message: t('employees.delete_confirm', { name: employee.full_name }), confirmText: t('common.delete'), danger: true })
    if (!ok) return
    try {
      await remove.mutateAsync(employee.id)
      toast.success(t('employees.deleted'))
      navigate('/employees', { replace: true })
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  // Kartochkada: shaxsiy + aloqa yonma-yon, ish joyi to'liq kenglikda, qolganlari juft-juft
  const order = ['personal', 'contacts', 'work', 'documents', 'address', 'education', 'bank', 'emergency', 'other']
  const sections = [...SECTIONS].sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key)).map((s) => ({
    ...s,
    fields: s.fields.filter((f) => (employee.is_full || !f.private) && !['last_name', 'first_name', 'middle_name'].includes(f.name)),
  })).filter((s) => s.fields.length)

  return (
    <>
      <div className="mb-4">
        <Link to="/employees" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
          <ArrowLeft className="size-4" /> {t('employees.title')}
        </Link>
      </div>

      <Card className="mb-6 p-5 sm:p-6">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
          {can('employees.write') || employee.id === myEmployeeId ? (
            <PhotoEditor employeeId={employee.id} name={employee.full_name} src={employee.photo_url} />
          ) : (
            <Avatar name={employee.full_name} src={employee.photo_url} size="xl" />
          )}
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold text-slate-900">{employee.full_name}</h1>
              <Badge tone={STATUS_TONE[employee.employment_status]}>{t(`enums.employment_status.${employee.employment_status}`)}</Badge>
            </div>
            <p className="mt-1 text-slate-600">
              {[positionTitle(employee.position), deptName(employee.department)].filter(Boolean).join(' · ') || '—'}
            </p>
            <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-600">
              {employee.phone && <a href={`tel:${employee.phone}`} className="flex items-center gap-1.5 hover:text-brand-700"><Phone className="size-4" />{employee.phone}</a>}
              {employee.email && <a href={`mailto:${employee.email}`} className="flex items-center gap-1.5 hover:text-brand-700"><Mail className="size-4" />{employee.email}</a>}
              {employee.telegram_username && <a href={`https://t.me/${employee.telegram_username}`} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 hover:text-brand-700"><Send className="size-4" />@{employee.telegram_username}</a>}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {can('users.manage') && employee.is_full && !employee.user_id && (
              <Button variant="secondary" icon={<KeyRound className="size-4" />} onClick={() => setAccountOpen(true)}>{t('employees.create_account')}</Button>
            )}
            {can('employees.write') && (
              <Button variant="secondary" icon={<Pencil className="size-4" />} onClick={() => navigate(`/employees/${employee.id}/edit`)}>{t('common.edit')}</Button>
            )}
            {can('employees.delete') && (
              <Button variant="ghost" className="text-red-600 hover:bg-red-50 hover:text-red-700" icon={<Trash2 className="size-4" />} loading={remove.isPending} onClick={onDelete}>
                {t('common.delete')}
              </Button>
            )}
          </div>
        </div>
      </Card>

      {!employee.is_full && (
        <div className="mb-6 flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
          <Lock className="size-4 shrink-0" /> {t('employees.restricted')}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {sections.map((section) => (
          <Card key={section.key} className={section.key === 'work' ? 'lg:col-span-2' : undefined}>
            <CardHeader title={t(`employees.sections.${section.key}`)} />
            <dl className="grid gap-x-6 gap-y-4 px-5 py-4 sm:grid-cols-2 xl:grid-cols-3">
              {section.fields.map((field) => (
                <div key={field.name} className={field.wide ? 'sm:col-span-2 xl:col-span-3' : undefined}>
                  <InfoItem label={t(`employees.fields.${field.name}`)} value={displayValue(employee, field, t)} />
                </div>
              ))}
            </dl>
          </Card>
        ))}
        {can('assets.manage') && enabled('assets') && (
          <div className="lg:col-span-2">
            <EmployeeAssetsCard employeeId={employee.id} dismissed={employee.employment_status === 'dismissed'} />
          </div>
        )}
        {can('requests.manage') && enabled('requests') && <VacationCard employeeId={employee.id} />}
        {employee.is_full && (
          <Card>
            <CardHeader title={t('employees.account')} />
            <div className="px-5 py-4">
              <Badge tone={employee.user_id ? 'green' : 'gray'}>{employee.user_id ? t('employees.has_account') : t('employees.no_account')}</Badge>
            </div>
          </Card>
        )}
      </div>

      {accountOpen && <CreateAccountModal employee={employee} onClose={() => { setAccountOpen(false); void refetch() }} />}
    </>
  )
}
