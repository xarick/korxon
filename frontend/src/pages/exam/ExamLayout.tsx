import { useQuery } from '@tanstack/react-query'
import { CheckCircle2, LogOut } from 'lucide-react'
import axios from 'axios'
import { useTranslation } from 'react-i18next'
import { Navigate, Outlet, useNavigate } from 'react-router'

import { useMeta } from '@/api/auth'
import { LanguageSwitcher } from '@/components/layout/LanguageSwitcher'
import { Button, Card, ConfirmHost, ErrorState, PageLoader } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { examApi, examToken } from '@/lib/examApi'
import { localized } from '@/lib/utils'

export interface CandidateMe {
  id: number
  full_name: string
  position_title: string | null
  access_expires_at: string | null
}

/** Nomzod interfeysi: xodim menyusisiz, o'z tokeni bilan. */
export default function ExamLayout() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: meta } = useMeta()
  const token = examToken.get()
  const { data: me, isLoading, error } = useQuery({
    queryKey: ['exam', 'me'],
    queryFn: async () => (await examApi.get<CandidateMe>('/exam/me')).data,
    enabled: !!token,
    retry: false,
  })

  if (!token) return <Navigate to="/exam/login" replace />
  // Hamma test topshirilgach yoki muddat tugagach kirish yopiladi
  const closed = axios.isAxiosError(error) && error.response?.data?.detail?.code === 'candidate.access_closed'
  if (isLoading) return <PageLoader />

  const logout = () => {
    examToken.clear()
    navigate('/exam/login', { replace: true })
  }

  return (
    <div className="min-h-dvh bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-14 max-w-5xl items-center gap-3 px-4">
          <img src={meta?.logo_url || '/favicon.svg'} alt="" className="size-8 rounded-lg" />
          <span className="truncate font-semibold text-slate-900">{localized(meta?.organization_name, meta?.organization_name_ru) || 'Korxon'}</span>
          <div className="flex-1" />
          {me && <span className="hidden text-sm text-slate-600 sm:inline">{me.full_name}</span>}
          <LanguageSwitcher />
          <Button variant="ghost" size="icon" onClick={logout} aria-label={t('nav.logout')} title={t('nav.logout')}>
            <LogOut className="size-4" />
          </Button>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8">
        {closed ? (
          <Card className="mx-auto max-w-md p-8 text-center">
            <CheckCircle2 className="mx-auto size-14 text-emerald-500" />
            <h2 className="mt-4 text-xl font-semibold text-slate-900">{t('exam.thanks')}</h2>
            <p className="mt-2 text-sm text-slate-600">{t('exam.thanks_hint')}</p>
            <Button className="mt-6" variant="secondary" onClick={logout}>{t('nav.logout')}</Button>
          </Card>
        ) : error || !me ? (
          <div className="mx-auto max-w-md">
            <ErrorState message={errorMessage(error)} />
            <div className="mt-4 text-center"><Button variant="secondary" onClick={logout}>{t('exam.back_to_login')}</Button></div>
          </div>
        ) : (
          <Outlet context={me} />
        )}
      </main>
      <ConfirmHost />
    </div>
  )
}
