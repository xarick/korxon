import { useEffect, type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { bootstrapSession } from '@/api/auth'
import { PageLoader } from '@/components/ui'
import { useAuth, useCan } from '@/stores/auth'
import type { Permission } from '@/types/api'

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
