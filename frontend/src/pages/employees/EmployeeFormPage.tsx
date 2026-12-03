import { ArrowLeft } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'

import { useEmployee, useSaveEmployee } from '@/api/resources'
import { Button, Card, CardHeader, ErrorState, Field, Input, PageHeader, PageLoader, Textarea } from '@/components/ui'
import { ALL_FIELDS, SECTIONS, type FieldDef } from '@/features/employees/fields'
import { BranchSelect, DepartmentSelect, EmployeePicker, EnumSelect, PositionSelect } from '@/features/employees/selects'
import { errorMessage, fieldErrors } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { Employee } from '@/types/api'

type FormValues = Record<string, string>

function toForm(employee?: Employee): FormValues {
  const values: FormValues = {}
  ALL_FIELDS.forEach(({ name }) => {
    const value = employee?.[name]
    values[name] = value === null || value === undefined ? '' : String(value)
  })
  if (!employee) values.employment_status = 'active'
  return values
}

export default function EmployeeFormPage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const employeeId = id ? Number(id) : undefined
  const navigate = useNavigate()
  const { data: employee, isLoading, error } = useEmployee(employeeId)
  const save = useSaveEmployee()
  // Foydalanuvchi rahbarni o'zgartirmaguncha bazadagi nom ko'rsatiladi
  const [pickedManager, setManagerName] = useState<string | null | undefined>(undefined)
  const managerName = pickedManager === undefined ? (employee?.manager?.full_name ?? null) : pickedManager

  const defaults = useMemo(() => toForm(employee), [employee])
  const { register, handleSubmit, control, reset, setError, formState } = useForm<FormValues>({ defaultValues: defaults })

  useEffect(() => {
    reset(defaults)
  }, [defaults, reset])

  if (employeeId && isLoading) return <PageLoader />
  if (employeeId && (error || !employee)) return <ErrorState message={errorMessage(error)} />

  const onSubmit = handleSubmit(async (values) => {
    // Bo'sh satrlar backendda null'ga aylanadi; tahrirlashda faqat o'zgargan maydonlar yuboriladi
    const payload = employeeId
      ? Object.fromEntries(Object.entries(values).filter(([key, value]) => value !== defaults[key]))
      : values
    try {
      const saved = await save.mutateAsync({ id: employeeId, data: payload })
      toast.success(employeeId ? t('employees.updated') : t('employees.created'))
      navigate(`/employees/${saved.id}`, { replace: true })
    } catch (e) {
      const errors = fieldErrors(e)
      Object.entries(errors).forEach(([field, message]) => setError(field, { message }))
      toast.error(errorMessage(e))
    }
  })

  const renderControl = (field: FieldDef) => {
    const props = register(field.name, { required: field.required ? t('common.required') : false })
    const invalid = !!formState.errors[field.name]
    switch (field.type) {
      case 'textarea':
        return <Textarea {...props} aria-invalid={invalid} />
      case 'enum':
        return <EnumSelect enumName={field.enumName!} {...props} aria-invalid={invalid} />
      case 'branch':
        return <BranchSelect {...props} />
      case 'department':
        return <DepartmentSelect {...props} />
      case 'position':
        return <PositionSelect {...props} />
      case 'manager':
        return (
          <Controller
            control={control}
            name="manager_id"
            render={({ field: f }) => (
              <EmployeePicker
                value={f.value ? Number(f.value) : null}
                label={managerName}
                excludeId={employeeId}
                onChange={(value, name) => {
                  f.onChange(value ? String(value) : '')
                  setManagerName(name)
                }}
              />
            )}
          />
        )
      default:
        return (
          <Input
            {...props}
            type={field.type === 'date' ? 'date' : field.type === 'email' ? 'email' : 'text'}
            inputMode={field.inputMode ?? (field.type === 'number' ? 'decimal' : undefined)}
            maxLength={field.maxLength}
            aria-invalid={invalid}
          />
        )
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate>
      <div className="mb-4">
        <Link to={employeeId ? `/employees/${employeeId}` : '/employees'} className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
          <ArrowLeft className="size-4" /> {t('common.back')}
        </Link>
      </div>
      <PageHeader
        title={employeeId ? t('employees.edit') : t('employees.new')}
        description={employee?.full_name}
        actions={
          <Button type="submit" loading={formState.isSubmitting}>
            {t('common.save')}
          </Button>
        }
      />

      <div className="space-y-6">
        {SECTIONS.map((section) => (
          <Card key={section.key}>
            <CardHeader title={t(`employees.sections.${section.key}`)} />
            <div className="grid gap-4 px-5 py-5 sm:grid-cols-2 xl:grid-cols-3">
              {section.fields.map((field) => (
                <Field
                  key={field.name}
                  label={t(`employees.fields.${field.name}`)}
                  required={field.required}
                  error={formState.errors[field.name]?.message}
                  hint={field.hint ? t(`employees.hints.${field.name}`) : undefined}
                  className={cn(field.wide && 'sm:col-span-2 xl:col-span-3')}
                >
                  {renderControl(field)}
                </Field>
              ))}
            </div>
          </Card>
        ))}
      </div>

      <div className="sticky bottom-0 mt-6 -mx-4 flex justify-end gap-2 border-t border-slate-200 bg-white px-4 py-3 shadow-[0_-4px_12px_-6px_rgb(0_0_0/0.08)] sm:mx-0 sm:rounded-xl sm:border">
        <Button variant="secondary" onClick={() => navigate(-1)}>
          {t('common.cancel')}
        </Button>
        <Button type="submit" loading={formState.isSubmitting}>
          {t('common.save')}
        </Button>
      </div>
    </form>
  )
}
