import { GraduationCap, LogIn } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'

import { useMeta } from '@/api/auth'
import { LanguageSwitcher } from '@/components/layout/LanguageSwitcher'
import { Button, Field, Input } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { examApi, examToken } from '@/lib/examApi'
import { localized } from '@/lib/utils'

export default function ExamLoginPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: meta } = useMeta()
  const [error, setError] = useState<string | null>(null)
  const { register, handleSubmit, formState } = useForm<{ login: string; password: string }>()

  const onSubmit = handleSubmit(async (v) => {
    setError(null)
    try {
      const { data } = await examApi.post<{ access_token: string }>('/exam/login', { login: v.login.trim(), password: v.password.trim() })
      examToken.set(data.access_token)
      navigate('/exam', { replace: true })
    } catch (e) {
      setError(errorMessage(e))
    }
  })

  return (
    <div className="flex min-h-dvh flex-col bg-slate-50">
      <div className="flex justify-end p-4"><LanguageSwitcher /></div>
      <div className="flex flex-1 items-center justify-center px-4 pb-16">
        <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <span className="mb-5 inline-flex rounded-xl bg-brand-50 p-3 text-brand-700"><GraduationCap className="size-6" /></span>
          <h1 className="text-2xl font-semibold text-slate-900">{t('exam.title')}</h1>
          <p className="mt-1 text-sm text-slate-500">
            {localized(meta?.organization_name, meta?.organization_name_ru) && <span className="font-medium text-slate-700">{localized(meta?.organization_name, meta?.organization_name_ru)} · </span>}
            {t('exam.subtitle')}
          </p>
          <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
            <Field label={t('exam.login')} htmlFor="exam-login">
              <Input id="exam-login" autoFocus autoComplete="off" autoCapitalize="none" spellCheck={false} placeholder="n-xxxxxx" {...register('login', { required: true })} />
            </Field>
            <Field label={t('auth.password')} htmlFor="exam-password">
              <Input id="exam-password" type="text" autoComplete="off" autoCapitalize="none" spellCheck={false} className="font-mono" {...register('password', { required: true })} />
            </Field>
            {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            <Button type="submit" className="w-full" loading={formState.isSubmitting} icon={<LogIn className="size-4" />}>{t('exam.enter')}</Button>
          </form>
          <p className="mt-6 text-center text-xs text-slate-500">
            {t('exam.employee_hint')} <Link to="/login" className="font-medium text-brand-700 hover:underline">{t('exam.employee_login')}</Link>
          </p>
        </div>
      </div>
    </div>
  )
}
