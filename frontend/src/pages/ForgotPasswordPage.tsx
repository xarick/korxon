import { MailCheck } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { forgotPassword } from '@/api/auth'
import { AuthShell } from '@/components/auth/AuthShell'
import { Button, Field, Input } from '@/components/ui'
import { errorMessage } from '@/lib/api'

export default function ForgotPasswordPage() {
  const { t } = useTranslation()
  const [sent, setSent] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const { register, handleSubmit, formState } = useForm({ defaultValues: { login: '' } })

  const submit = handleSubmit(async ({ login }) => {
    setError(null)
    try {
      await forgotPassword(login.trim())
      setSent(true)
    } catch (e) {
      setError(errorMessage(e))
    }
  })

  return (
    <AuthShell title={t('auth.forgot_title')} description={sent ? undefined : t('auth.forgot_hint')}>
      {sent ? (
        // Hisob bor-yo'qligi oshkor qilinmaydi
        <div className="flex gap-3 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <MailCheck className="size-5 shrink-0" />
          <p>{t('auth.forgot_sent')}</p>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          <Field label={t('auth.login')} htmlFor="login">
            <Input id="login" autoComplete="username" autoFocus placeholder={t('auth.login_placeholder')} {...register('login', { required: true, minLength: 3 })} />
          </Field>
          {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <Button type="submit" className="w-full" loading={formState.isSubmitting}>{t('auth.forgot_submit')}</Button>
        </form>
      )}
      <p className="mt-6 text-center text-sm">
        <Link to="/login" className="font-medium text-brand-700 hover:underline">{t('auth.back_to_login')}</Link>
      </p>
    </AuthShell>
  )
}
