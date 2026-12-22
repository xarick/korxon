import { useEffect, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useLocation } from 'react-router'

import { bootstrapSession } from '@/api/auth'
import { EmptyState, PageLoader } from '@/components/ui'
import { useModules } from '@/features/modules/modules'
import { useAuth, useCan } from '@/stores/auth'
import type { Permission } from '@/types/api'
import type { ModuleCode } from '@/types/modules'

/** Kirmagan foydalanuvchini /login ga yo'naltiradi. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status)
  const location = useLocation()

  useEffect(() => {
    if (status === 'unknown') void bootstrapSession()
  }, [status])

  if (status === 'unknown') {
    return (
      <div className="flex min-h-dvh items-center justify-center">
        <PageLoader />
      </div>
    )
  }
  if (status === 'anonymous') return <Navigate to="/login" replace state={{ from: location }} />
  return children
}

/** Ruxsati yo'q foydalanuvchini bosh sahifaga qaytaradi. */
export function RequirePermission({ perm, children }: { perm: Permission; children: ReactNode }) {
  const can = useCan()
  if (!can(perm)) return <Navigate to="/" replace />
  return children
}

/** O'chirilgan modul sahifasi o'rniga tushuntirish ko'rsatadi. */
export function RequireModule({ module, children }: { module: ModuleCode; children: ReactNode }) {
  const { t } = useTranslation()
  const enabled = useModules()
  if (!enabled(module)) return <EmptyState title={t('modules.disabled')} description={t('modules.disabled_hint')} />
  return children
}
