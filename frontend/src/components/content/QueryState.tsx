import type { ReactNode } from 'react'

import { Card, EmptyState, ErrorState, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'

interface QueryLike {
  isLoading: boolean
  error: unknown
  refetch: () => unknown
}

/** So'rov holati: yuklanmoqda, xato, bo'sh yoki tayyor. */
export function QueryState({ query, empty, icon, action, children }: { query: QueryLike; empty?: string | false; icon?: ReactNode; action?: ReactNode; children: ReactNode }) {
  if (query.isLoading) return <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
  if (query.error) return <ErrorState message={errorMessage(query.error)} onRetry={() => query.refetch()} />
  if (empty) return <Card><EmptyState icon={icon} title={empty} action={action} /></Card>
  return children
}
