import { Eye, EyeOff, LogIn } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'

import { bootstrapSession, login, useMeta } from '@/api/auth'
import { LanguageSwitcher } from '@/components/layout/LanguageSwitcher'
import { Button, Field, Input, PageLoader } from '@/components/ui'
import { errorCode, errorMessage } from '@/lib/api'
import { localized } from '@/lib/utils'
import { useAuth } from '@/stores/auth'

interface FormValues {
  login: string
  password: string
  code: string
}

export default function LoginPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const location = useLocation()
  const status = useAuth((s) => s.status)
  const { data: meta } = useMeta()
  const [error, setError] = useState<string | null>(null)
  const [showPassword, setShowPassword] = useState(false)
  // Parol to'g'ri, lekin ikki bosqichli kirish kodi kerak
  const [needCode, setNeedCode] = useState(false)
  const { register, handleSubmit, setValue, formState } = useForm<FormValues>({ defaultValues: { login: '', password: '', code: '' } })

  useEffect(() => {
    if (status === 'unknown') void bootstrapSession()
  }, [status])

  const from = (location.state as { from?: { pathname: string } } | null)?.from?.pathname ?? '/'
  if (status === 'unknown') return <PageLoader />
  if (status === 'authenticated') return <Navigate to={from} replace />

  const onSubmit = async (values: FormValues) => {
    setError(null)
    try {
      await login(values.login.trim(), values.password, needCode ? values.code.trim() : undefined)
      navigate(from, { replace: true })
    } catch (e) {
      if (errorCode(e) === 'auth.totp_required') {
        setNeedCode(true)
        return
      }
      setError(errorMessage(e))
    }
  }

  const orgName = localized(meta?.organization_name, meta?.organization_name_ru)

  return (
    <div className="flex min-h-dvh">
      <div className="relative hidden w-1/2 flex-col justify-between overflow-hidden bg-brand-700 p-12 text-white lg:flex">
        <div className="absolute -top-24 -right-24 size-96 rounded-full bg-white/5" />
        <div className="absolute -bottom-32 -left-16 size-[28rem] rounded-full bg-white/5" />
        <div className="relative flex items-center gap-3">
          <img src="/favicon.svg" alt="" className="size-10 rounded-xl ring-2 ring-white/20" />
          <span className="text-xl font-semibold">Korxon</span>
        </div>
        <div className="relative max-w-md">
          <h2 className="text-3xl leading-tight font-semibold">{orgName || t('app.tagline')}</h2>
          <p className="mt-4 text-brand-100">{t('app.tagline')}</p>
        </div>
        <p className="relative text-sm text-brand-200">Open source · AGPL-3.0</p>
      </div>

      <div className="flex flex-1 flex-col">
        <div className="flex justify-end p-4">
          <LanguageSwitcher />
        </div>
        <div className="flex flex-1 items-center justify-center px-4 pb-12">
          <div className="w-full max-w-sm">
            <div className="mb-8 lg:hidden">
              <img src="/favicon.svg" alt="" className="size-12 rounded-xl" />
            </div>
            <h1 className="text-2xl font-semibold text-slate-900">{t('auth.title')}</h1>
            <p className="mt-1 text-sm text-slate-500">{t('auth.subtitle')}</p>

            <form onSubmit={handleSubmit(onSubmit)} className="mt-8 space-y-4" noValidate>
              {needCode && (
                <Field label={t('auth.code')} htmlFor="code" hint={t('auth.code_hint')}>
                  <Input id="code" autoComplete="one-time-code" autoFocus maxLength={32} className="text-center text-lg tracking-widest" {...register('code', { required: needCode })} />
                </Field>
              )}
              <div className={needCode ? 'hidden' : 'space-y-4'}>
              <Field label={t('auth.login')} htmlFor="login">
                <Input
                  id="login"
                  autoComplete="username"
                  autoFocus
                  placeholder={t('auth.login_placeholder')}
                  {...register('login', { required: true })}
                />
              </Field>
              <Field label={t('auth.password')} htmlFor="password">
                <div className="relative">
                  <Input
                    id="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    className="pr-10"
                    {...register('password', { required: true })}
                  />
                  <button
                    type="button"
                    tabIndex={-1}
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-600"
                  >
                    {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </button>
                </div>
              </Field>
              </div>
              {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
              <Button type="submit" className="w-full" loading={formState.isSubmitting} icon={<LogIn className="size-4" />}>
                {t('auth.submit')}
              </Button>
              {needCode ? (
                <Button
                  variant="ghost"
                  className="w-full"
                  onClick={() => {
                    setNeedCode(false)
                    setError(null)
                    setValue('code', '')
                    setValue('password', '')
                  }}
                >
                  {t('common.back')}
                </Button>
              ) : (
                meta?.password_reset_enabled && (
                  <p className="text-center text-sm">
                    <Link to="/forgot-password" className="font-medium text-brand-700 hover:underline">{t('auth.forgot')}</Link>
                  </p>
                )
              )}
            </form>

            <p className="mt-6 text-center text-sm text-slate-500">
              {t('auth.candidate_hint')}{' '}
              <Link to="/exam/login" className="font-medium text-brand-700 hover:underline">{t('auth.candidate_link')}</Link>
            </p>

            {meta?.demo_mode && meta.demo_accounts.length > 0 && (
              <div className="mt-8 rounded-xl border border-dashed border-amber-300 bg-amber-50/60 p-4">
                <p className="text-sm font-semibold text-amber-900">{t('auth.demo_title')}</p>
                <p className="mb-3 text-xs text-amber-800">{t('auth.demo_hint')}</p>
                <div className="grid grid-cols-2 gap-2">
                  {meta.demo_accounts.map((account) => (
                    <button
                      key={account.login}
                      type="button"
                      onClick={() => {
                        setValue('login', account.login)
                        setValue('password', account.password)
                      }}
                      className="rounded-lg border border-amber-200 bg-white px-2.5 py-1.5 text-left text-xs hover:border-amber-400"
                    >
                      <span className="block font-medium text-slate-900">{t(`roles.${account.role}`)}</span>
                      <span className="block truncate text-slate-500">{account.login}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
