import { Building2 } from 'lucide-react'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useOrganization, useSaveOrganization } from '@/api/resources'
import { Button, Card, CardHeader, ErrorState, Field, InfoItem, Input, PageHeader, PageLoader, Select, Textarea } from '@/components/ui'
import { LANGUAGES } from '@/i18n'
import { errorMessage, fieldErrors } from '@/lib/api'
import { LogoCard } from '@/features/organization/LogoCard'
import { ModulesCard } from '@/features/modules/ModulesCard'
import { RemindersCard } from '@/features/organization/RemindersCard'
import { cn, formatDate } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Organization } from '@/types/api'

type Key = keyof Organization

const SECTIONS: { key: string; fields: { name: Key; type?: 'textarea' | 'date' | 'language'; wide?: boolean; required?: boolean }[] }[] = [
  {
    key: 'main',
    fields: [
      { name: 'name_uz', required: true },
      { name: 'name_ru' },
      { name: 'short_name' },
      { name: 'legal_form' },
      { name: 'description', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'requisites',
    fields: [
      { name: 'inn' },
      { name: 'oked' },
      { name: 'vat_number' },
      { name: 'registration_number' },
      { name: 'registration_date', type: 'date' },
      { name: 'bank_name' },
      { name: 'bank_account' },
      { name: 'bank_mfo' },
      { name: 'director_name' },
      { name: 'accountant_name' },
    ],
  },
  {
    key: 'contacts',
    fields: [
      { name: 'phone' },
      { name: 'email' },
      { name: 'website' },
      { name: 'region' },
      { name: 'district' },
      { name: 'address_legal', type: 'textarea', wide: true },
      { name: 'address_actual', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'settings',
    fields: [
      { name: 'default_language', type: 'language' },
      { name: 'timezone' },
    ],
  },
]

const FIELD_NAMES = SECTIONS.flatMap((s) => s.fields.map((f) => f.name))

export default function OrganizationPage() {
  const { t } = useTranslation()
  const can = useCan()
  const editable = can('organization.manage')
  const { data, isLoading, error, refetch } = useOrganization()
  const save = useSaveOrganization()
  const { register, handleSubmit, reset, setError, formState } = useForm<Record<string, string>>()

  useEffect(() => {
    if (data) reset(Object.fromEntries(FIELD_NAMES.map((name) => [name, (data[name] as string | null) ?? ''])))
  }, [data, reset])

  if (isLoading) return <PageLoader />
  if (error || !data) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const onSubmit = handleSubmit(async (values) => {
    try {
      await save.mutateAsync({ data: values })
      toast.success(t('common.saved'))
    } catch (e) {
      Object.entries(fieldErrors(e)).forEach(([field, message]) => setError(field, { message }))
      toast.error(errorMessage(e))
    }
  })

  return (
    <>
    <form onSubmit={onSubmit} noValidate>
      <PageHeader
        title={t('organization.title')}
        description={t('organization.subtitle')}
        actions={editable && <Button type="submit" loading={save.isPending}>{t('common.save')}</Button>}
      />
      {!data.id && (
        <div className="mb-6 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <Building2 className="size-4" /> {t('organization.not_configured')}
        </div>
      )}
      <div className="space-y-6">
        {SECTIONS.map((section) => (
          <Card key={section.key}>
            <CardHeader title={t(`organization.sections.${section.key}`)} />
            <div className="grid gap-4 px-5 py-5 sm:grid-cols-2">
              {section.fields.map((field) => {
                const label = t(`organization.fields.${field.name}`)
                const className = cn(field.wide && 'sm:col-span-2')
                if (!editable) {
                  const raw = data[field.name] as string | null
                  const value = field.type === 'date' ? formatDate(raw) : field.type === 'language' && raw ? t(`enums.language.${raw}`) : raw
                  return <div key={field.name} className={className}><InfoItem label={label} value={value} /></div>
                }
                return (
                  <Field key={field.name} label={label} required={field.required} error={formState.errors[field.name]?.message} className={className}>
                    {field.type === 'textarea' ? (
                      <Textarea {...register(field.name)} />
                    ) : field.type === 'language' ? (
                      <Select {...register(field.name)}>
                        {LANGUAGES.map((lng) => <option key={lng} value={lng}>{t(`enums.language.${lng}`)}</option>)}
                      </Select>
                    ) : (
                      <Input type={field.type === 'date' ? 'date' : 'text'} {...register(field.name, { required: field.required ? t('common.required') : false })} />
                    )}
                  </Field>
                )
              })}
            </div>
          </Card>
        ))}
      </div>
    </form>
    {editable && !!data.id && (
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <LogoCard />
        <RemindersCard />
        <ModulesCard />
      </div>
    )}
    </>
  )
}
