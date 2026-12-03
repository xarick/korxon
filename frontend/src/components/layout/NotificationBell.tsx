import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCheck } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'

import { useNotifications } from '@/api/resources'
import { Spinner } from '@/components/ui'
import { api } from '@/lib/api'
import { cn, formatDateTime } from '@/lib/utils'
import type { Notification } from '@/types/api'

export function NotificationBell() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)

  const { data: unread } = useQuery({
    queryKey: ['notifications', 'unread'],
    queryFn: async () => (await api.get<{ count: number }>('/notifications/unread-count')).data.count,
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
  })
  const { data, isLoading } = useNotifications(open)

  const refresh = () => qc.invalidateQueries({ queryKey: ['notifications'] })

  const openItem = async (item: Notification) => {
    setOpen(false)
    if (!item.is_read) await api.post(`/notifications/${item.id}/read`).then(refresh)
    if (item.link) navigate(item.link)
  }

  const markAll = async () => {
    await api.post('/notifications/read-all')
    await refresh()
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100"
        aria-label={t('nav.notifications')}
      >
        <Bell className="size-5" />
        {!!unread && (
          <span className="absolute top-1 right-1 flex min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] leading-4 font-semibold text-white">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
          <div className="fixed inset-x-3 top-16 z-40 rounded-xl border border-slate-200 bg-white shadow-lg sm:absolute sm:inset-x-auto sm:top-auto sm:right-0 sm:mt-2 sm:w-96">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <p className="font-semibold text-slate-900">{t('notifications.title')}</p>
              {!!unread && (
                <button type="button" onClick={markAll} className="flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline">
                  <CheckCheck className="size-4" /> {t('notifications.mark_all')}
                </button>
              )}
            </div>
            <div className="max-h-96 overflow-y-auto">
              {isLoading ? (
                <div className="flex justify-center py-8">
                  <Spinner />
                </div>
              ) : !data?.items.length ? (
                <p className="px-4 py-10 text-center text-sm text-slate-500">{t('notifications.empty')}</p>
              ) : (
                data.items.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => openItem(item)}
                    className={cn(
                      'flex w-full gap-3 border-b border-slate-50 px-4 py-3 text-left hover:bg-slate-50',
                      !item.is_read && 'bg-brand-50/40',
                    )}
                  >
                    <span className={cn('mt-1.5 size-2 shrink-0 rounded-full', item.is_read ? 'bg-transparent' : 'bg-brand-600')} />
                    <span className="min-w-0">
                      <span className="block text-sm font-medium text-slate-900">{item.title}</span>
                      {item.message && <span className="mt-0.5 block text-sm text-slate-600">{item.message}</span>}
                      <span className="mt-1 block text-xs text-slate-400">{formatDateTime(item.created_at)}</span>
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
