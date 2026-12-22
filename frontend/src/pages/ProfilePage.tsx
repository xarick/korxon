import { useQueryClient } from '@tanstack/react-query'
import { BellRing, CheckCircle2, ExternalLink, Send } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { changePassword, loadMe, useMeta } from '@/api/auth'
import { LanguageSwitcher } from '@/components/layout/LanguageSwitcher'
import { Avatar, Badge, Button, Card, CardHeader, Checkbox, Field, InfoItem, Input, PageHeader } from '@/components/ui'
import { api, errorMessage } from '@/lib/api'
import type { Me } from '@/types/api'
import { ROLE_TONE } from '@/lib/constants'
import { formatDateTime } from '@/lib/utils'
import { useAuth } from '@/stores/auth'
import { useModules } from '@/features/modules/modules'
import { MyAssetsCard } from '@/features/assets/HeldAssets'
import { PhotoEditor } from '@/features/employees/PhotoEditor'
import { SessionsCard, TwoFactorCard } from '@/features/auth/SecurityCards'

function PasswordCard() {
  const { t } = useTranslation()
  const { register, handleSubmit, reset, setError, formState } = useForm({
    defaultValues: { current: '', next: '', confirm: '' },
  })

  const submit = handleSubmit(async ({ current, next, confirm }) => {
    if (next !== confirm) {
      setError('confirm', { message: t('profile.password_mismatch') })
      return
    }
    try {
      await changePassword(current, next)
      toast.success(t('profile.password_changed'))
      reset()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  })

  return (
    <Card>
      <CardHeader title={t('profile.security')} />
      <form onSubmit={submit} className="space-y-4 px-5 py-5">
        <Field label={t('profile.current_password')}>
          <Input type="password" autoComplete="current-password" {...register('current', { required: true })} />
        </Field>
        <Field label={t('profile.new_password')} hint={t('users.password_hint').split('.')[0]}>
          <Input type="password" autoComplete="new-password" {...register('next', { required: true, minLength: 8 })} aria-invalid={!!formState.errors.next} />
        </Field>
        <Field label={t('profile.confirm_password')} error={formState.errors.confirm?.message}>
          <Input type="password" autoComplete="new-password" {...register('confirm', { required: true })} />
        </Field>
        <Button type="submit" loading={formState.isSubmitting}>{t('profile.change_password')}</Button>
      </form>
    </Card>
  )
}

function TelegramCard() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const me = useAuth((s) => s.me)
  const { data: meta } = useMeta()
  const [waiting, setWaiting] = useState(false)
  const [busy, setBusy] = useState(false)
  if (!me) return null
  const linked = me.user.telegram_linked

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    try {
      await action()
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const connect = () =>
    run(async () => {
      const { data } = await api.post<{ url: string }>('/telegram/link')
      window.open(data.url, '_blank', 'noopener')
      setWaiting(true)
    })

  const check = () =>
    run(async () => {
      const fresh = await loadMe()
      if (fresh.user.telegram_linked) {
        setWaiting(false)
        void qc.invalidateQueries({ queryKey: ['notifications'] })
      }
    })

  const disconnect = () => run(async () => {
    await api.delete('/telegram/link')
    await loadMe()
  })

  const toggleEmail = (value: boolean) =>
    run(async () => {
      const { data } = await api.patch<Me>('/auth/me', { email_notifications: value })
      useAuth.getState().setMe(data)
    })

  const sendTest = () =>
    run(async () => {
      await api.post('/notifications/test')
      void qc.invalidateQueries({ queryKey: ['notifications'] })
      toast.success(t('profile.test_sent'))
    })

  return (
    <Card>
      <CardHeader title={<span className="flex items-center gap-2"><Send className="size-4 text-sky-500" />{t('profile.telegram_title')}</span>} />
      <div className="space-y-4 px-5 py-5">
        <p className="text-sm text-slate-600">{t('profile.telegram_desc')}</p>
        {!meta?.telegram_enabled ? (
          <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">{t('profile.telegram_disabled')}</p>
        ) : linked ? (
          <div className="flex flex-wrap items-center gap-3">
            <Badge tone="green"><CheckCircle2 className="mr-1 size-3.5" />{t('profile.telegram_connected')}</Badge>
            {me.user.telegram_username && <span className="text-sm text-slate-600">@{me.user.telegram_username}</span>}
            <Button variant="ghost" size="sm" className="text-red-600" loading={busy} onClick={disconnect}>{t('profile.telegram_disconnect')}</Button>
          </div>
        ) : (
          <div className="space-y-3">
            <Button icon={<ExternalLink className="size-4" />} loading={busy && !waiting} onClick={connect}>{t('profile.telegram_connect')}</Button>
            {waiting && (
              <div className="flex flex-wrap items-center gap-3 rounded-lg bg-sky-50 px-3 py-2 text-sm text-sky-800">
                {t('profile.telegram_waiting')}
                <Button variant="secondary" size="sm" loading={busy} onClick={check}>{t('profile.telegram_check')}</Button>
              </div>
            )}
          </div>
        )}
        {meta?.email_enabled && (
          <div className="border-t border-slate-100 pt-4">
            <Checkbox
              label={me.user.email ? t('profile.email_notifications', { email: me.user.email }) : t('profile.email_no_address')}
              checked={!!me.user.email && me.user.email_notifications}
              disabled={!me.user.email || busy}
              onChange={(e) => toggleEmail(e.target.checked)}
            />
          </div>
        )}
        <div className="border-t border-slate-100 pt-4">
          <Button variant="secondary" size="sm" icon={<BellRing className="size-4" />} onClick={sendTest}>{t('profile.send_test')}</Button>
        </div>
      </div>
    </Card>
  )
}

export default function ProfilePage() {
  const { t } = useTranslation()
  const me = useAuth((s) => s.me)
  const enabled = useModules()
  if (!me) return null
  const { user, employee } = me

  return (
    <>
      <PageHeader title={t('profile.title')} description={t('profile.subtitle')} />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:row-span-2">
          <div className="flex flex-col items-center text-center">
            {employee ? (
              <PhotoEditor employeeId={employee.id} name={user.full_name} src={employee.photo_url} />
            ) : (
              <Avatar name={user.full_name} size="xl" />
            )}
            <p className="mt-3 text-lg font-semibold text-slate-900">{user.full_name}</p>
            <Badge tone={ROLE_TONE[user.role]} className="mt-2">{t(`roles.${user.role}`)}</Badge>
          </div>
          <dl className="mt-6 space-y-4">
            <InfoItem label={t('common.email')} value={user.email} />
            <InfoItem label={t('common.phone')} value={user.phone} />
            <InfoItem label={t('users.last_login')} value={formatDateTime(user.last_login_at)} />
            <div>
              <dt className="mb-1.5 text-xs font-medium text-slate-500">{t('profile.language')}</dt>
              <LanguageSwitcher />
            </div>
          </dl>
          {employee && (
            <Link to={`/employees/${employee.id}`} className="mt-6 block rounded-lg border border-slate-200 px-4 py-2.5 text-center text-sm font-medium text-brand-700 hover:bg-brand-50">
              {t('profile.my_card')}
            </Link>
          )}
        </Card>
        <div className="space-y-6 lg:col-span-2">
          {enabled('assets') && <MyAssetsCard />}
          <TelegramCard />
          <PasswordCard />
          <TwoFactorCard />
          <SessionsCard />
        </div>
      </div>
    </>
  )
}
