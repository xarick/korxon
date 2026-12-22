import { Copy, MonitorSmartphone, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDisableTotp, useEnableTotp, useLoginSessions, useRevokeSession, useSetupTotp } from '@/api/resources'
import { Badge, Button, Card, CardHeader, Field, Input, Modal } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import { useAuth } from '@/stores/auth'

export function TwoFactorCard() {
  const { t } = useTranslation()
  const enabled = useAuth((s) => s.me?.user.totp_enabled)
  const [open, setOpen] = useState<'enable' | 'disable' | null>(null)
  return (
    <Card>
      <CardHeader
        title={<span className="flex items-center gap-2"><ShieldCheck className="size-4 text-emerald-600" />{t('profile.two_factor')}</span>}
        description={t('profile.two_factor_hint')}
        actions={<Badge tone={enabled ? 'green' : 'gray'}>{t(enabled ? 'profile.two_factor_on' : 'profile.two_factor_off')}</Badge>}
      />
      <div className="px-5 py-5">
        {enabled ? (
          <Button variant="secondary" onClick={() => setOpen('disable')}>{t('profile.two_factor_disable')}</Button>
        ) : (
          <Button onClick={() => setOpen('enable')}>{t('profile.two_factor_enable')}</Button>
        )}
      </div>
      {open === 'enable' && <EnableModal onClose={() => setOpen(null)} />}
      {open === 'disable' && <DisableModal onClose={() => setOpen(null)} />}
    </Card>
  )
}

/** Uch qadam: parol → QR kod va ilovadagi kod → tiklash kodlari. */
function EnableModal({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation()
  const setup = useSetupTotp()
  const enable = useEnableTotp()
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const codes = enable.data?.codes
  const fail = (e: unknown) => toast.error(errorMessage(e))
  const next = () => {
    if (!setup.data) setup.mutate(password, { onError: fail })
    else enable.mutate(code.trim(), { onError: fail })
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={t('profile.two_factor')}
      footer={
        codes ? (
          <>
            <Button
              variant="secondary"
              icon={<Copy className="size-4" />}
              onClick={() => {
                void navigator.clipboard.writeText(codes.join('\n'))
                toast.success(t('candidates.copied'))
              }}
            >
              {t('common.copy')}
            </Button>
            <Button onClick={onClose}>{t('profile.codes_saved')}</Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
            <Button loading={setup.isPending || enable.isPending} disabled={setup.data ? !code.trim() : !password} onClick={next}>
              {t(setup.data ? 'common.confirm' : 'profile.continue')}
            </Button>
          </>
        )
      }
    >
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (!codes) next()
        }}
      >
        {codes ? (
          <div className="space-y-3">
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">{t('profile.recovery_hint')}</p>
            <ul className="grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-4 text-center font-mono text-sm">
              {codes.map((c) => <li key={c}>{c}</li>)}
            </ul>
          </div>
        ) : setup.data ? (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">{t('profile.scan_qr')}</p>
            <img src={setup.data.qr} alt="QR" className="mx-auto size-48" />
            <p className="text-center text-xs text-slate-500">
              {t('profile.manual_key')}<br />
              <code className="text-sm break-all text-slate-800 select-all">{setup.data.secret}</code>
            </p>
            <Field label={t('auth.code')}>
              <Input autoFocus inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} className="text-center text-lg tracking-widest" />
            </Field>
          </div>
        ) : (
          <Field label={t('profile.current_password')}>
            <Input type="password" autoFocus autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
        )}
      </form>
    </Modal>
  )
}

function DisableModal({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation()
  const disable = useDisableTotp()
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const submit = async () => {
    try {
      await disable.mutateAsync({ password, code: code.trim() })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={t('profile.two_factor')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button variant="danger" loading={disable.isPending} disabled={!password || !code.trim()} onClick={submit}>{t('profile.two_factor_disable')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('profile.current_password')}>
          <Input type="password" autoFocus autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Field label={t('auth.code')} hint={t('auth.code_hint')}>
          <Input autoComplete="one-time-code" maxLength={32} value={code} onChange={(e) => setCode(e.target.value)} />
        </Field>
      </div>
    </Modal>
  )
}

/** User-Agent'dan o'qiladigan nom: «Chrome · Windows». */
function deviceName(agent: string | null): string | null {
  if (!agent) return null
  const find = (list: [RegExp, string][]) => list.find(([re]) => re.test(agent))?.[1]
  const browser = find([[/Edg\//, 'Edge'], [/OPR\//, 'Opera'], [/YaBrowser/, 'Yandex'], [/Firefox\//, 'Firefox'], [/Chrome\//, 'Chrome'], [/Safari\//, 'Safari']])
  const os = find([[/iPhone|iPad/, 'iOS'], [/Android/, 'Android'], [/Windows/, 'Windows'], [/Mac OS X/, 'macOS'], [/Linux/, 'Linux']])
  return [browser, os].filter(Boolean).join(' · ') || agent.slice(0, 60)
}

export function SessionsCard() {
  const { t } = useTranslation()
  const { data = [] } = useLoginSessions()
  const revoke = useRevokeSession()
  return (
    <Card>
      <CardHeader title={t('profile.sessions')} description={t('profile.sessions_hint')} />
      <ul className="divide-y divide-slate-100">
        {data.map((s) => (
          <li key={s.id} className="flex items-center gap-3 px-5 py-3">
            <MonitorSmartphone className="size-5 shrink-0 text-slate-400" />
            <div className="min-w-0 flex-1">
              <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-slate-900">
                {deviceName(s.user_agent) ?? t('profile.unknown_device')}
                {s.is_current && <Badge tone="green">{t('profile.this_device')}</Badge>}
              </p>
              <p className="text-xs text-slate-500">
                {[s.ip_address, t('profile.last_used', { date: formatDateTime(s.last_used_at) })].filter(Boolean).join(' · ')}
              </p>
            </div>
            {!s.is_current && (
              <Button
                variant="ghost"
                size="sm"
                className="text-red-600"
                disabled={revoke.isPending}
                onClick={() => revoke.mutate(s.id, { onSuccess: () => toast.success(t('profile.session_closed')), onError: (e) => toast.error(errorMessage(e)) })}
              >
                {t('profile.session_close')}
              </Button>
            )}
          </li>
        ))}
      </ul>
    </Card>
  )
}
