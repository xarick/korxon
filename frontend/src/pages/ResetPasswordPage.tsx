import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { toast } from 'sonner'

import { resetPassword } from '@/api/auth'
import { AuthShell } from '@/components/auth/AuthShell'
import { Button, Field, Input } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { useAuth } from '@/stores/auth'

export default function ResetPasswordPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  // Token manzilning # qismida: server loglariga tushmaydi
  const [token] = useState(() => window.location.hash.slice(1))
  const [error, setError] = useState<string | null>(null)
  const { register, handleSubmit, setError: setFieldError, formState } = useForm({ defaultValues: { next: '', confirm: '' } })

  // Brauzer tarixida ham qolmasin
  useEffect(() => {
    if (token) window.history.replaceState(window.history.state, '', window.location.pathname)
  }, [token])

  const submit = handleSubmit(async ({ next, confirm }) => {
    if (next !== confirm) {
      setFieldError('confirm', { message: t('profile.password_mismatch') })
      return
    }
    setError(null)
    try {
      await resetPassword(token, next)
      // Barcha sessiyalar yopildi
      useAuth.getState().clear()
      toast.success(t('auth.reset_done'))
      navigate('/login', { replace: true })
    } catch (e) {
      setError(errorMessage(e))
    }
  })

  return (
    <AuthShell title={t('auth.reset_title')}>
      {!token ? (
        <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">{t('auth.reset_no_token')}</p>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          <Field label={t('profile.new_password')} error={formState.errors.next && t('auth.password_min')} hint={t('auth.password_min')}>
            <Input type="password" autoComplete="new-password" autoFocus {...register('next', { required: true, minLength: 8 })} />
          </Field>
          <Field label={t('profile.confirm_password')} error={formState.errors.confirm?.message}>
            <Input type="password" autoComplete="new-password" {...register('confirm', { required: true })} />
          </Field>
          {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <Button type="submit" className="w-full" loading={formState.isSubmitting}>{t('auth.reset_submit')}</Button>
        </form>
      )}
      <p className="mt-6 flex justify-center gap-4 text-sm font-medium text-brand-700">
        <Link to="/login" className="hover:underline">{t('auth.back_to_login')}</Link>
        <Link to="/forgot-password" className="hover:underline">{t('auth.request_again')}</Link>
      </p>
    </AuthShell>
  )
}
