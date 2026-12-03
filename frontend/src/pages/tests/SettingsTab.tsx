import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useSaveAssessment } from '@/api/resources'
import { Button, Card, Checkbox, Field, Input, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import type { AssessmentDetail } from '@/types/api'

export function SettingsTab({ assessment: a }: { assessment: AssessmentDetail }) {
  const { t } = useTranslation()
  const save = useSaveAssessment()
  const { register, handleSubmit, formState } = useForm({
    defaultValues: {
      title: a.title,
      description: a.description ?? '',
      time_limit_minutes: a.time_limit_minutes ? String(a.time_limit_minutes) : '',
      pass_percent: a.pass_percent,
      max_attempts: a.max_attempts,
      shuffle_questions: a.shuffle_questions,
      shuffle_options: a.shuffle_options,
      show_results: a.show_results,
    },
  })

  const submit = handleSubmit(async (v) => {
    try {
      await save.mutateAsync({
        id: a.id,
        data: {
          ...v,
          description: v.description || null,
          time_limit_minutes: v.time_limit_minutes ? Number(v.time_limit_minutes) : null,
          pass_percent: Number(v.pass_percent),
          max_attempts: Number(v.max_attempts),
        },
      })
      toast.success(t('common.saved'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  })

  return (
    <Card className="p-5 sm:p-6">
      <form onSubmit={submit} className="grid gap-5 sm:grid-cols-3">
        <Field label={t('tests.field_title')} required className="sm:col-span-3"><Input {...register('title', { required: true })} /></Field>
        <Field label={t('tests.description')} hint={t('tests.description_hint')} className="sm:col-span-3"><Textarea rows={3} {...register('description')} /></Field>
        <Field label={t('tests.time_limit')} hint={t('tests.time_limit_hint')}>
          <Input type="number" min={1} max={600} {...register('time_limit_minutes')} placeholder="∞" />
        </Field>
        <Field label={t('tests.pass_percent')}><Input type="number" min={0} max={100} {...register('pass_percent')} /></Field>
        <Field label={t('tests.max_attempts')}><Input type="number" min={1} max={20} {...register('max_attempts')} /></Field>
        <div className="space-y-2 sm:col-span-3">
          <Checkbox label={t('tests.shuffle_questions')} {...register('shuffle_questions')} />
          <Checkbox label={t('tests.shuffle_options')} {...register('shuffle_options')} />
          <Checkbox label={t('tests.show_results')} {...register('show_results')} />
          <p className="pl-6 text-xs text-slate-500">{t('tests.show_results_hint')}</p>
        </div>
        <div className="sm:col-span-3">
          <Button type="submit" loading={save.isPending} disabled={!formState.isDirty}>{t('common.save')}</Button>
        </div>
      </form>
    </Card>
  )
}
