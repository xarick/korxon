import {
  LogOut,
  Menu,
  Search,
  UserRound,
  X,
} from 'lucide-react'
import { Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, Outlet, useNavigate } from 'react-router'

import { logout, useMeta } from '@/api/auth'
import { useCounters } from '@/api/resources'
import { Avatar, ConfirmHost, PageLoader } from '@/components/ui'
import { cn, localized } from '@/lib/utils'
import { useRoleLabel } from '@/features/access/roles'
import { useAuth } from '@/stores/auth'

import { CommandPalette } from './CommandPalette'
import { LanguageSwitcher } from './LanguageSwitcher'
import { openPalette, useNav } from './nav'
import { NotificationBell } from './NotificationBell'

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { t } = useTranslation()
  const { data: meta } = useMeta()
  const { data: counters } = useCounters()
  const groups = useNav()
  const orgName = localized(meta?.organization_name, meta?.organization_name_ru) || meta?.app_name || 'Korxon'

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center gap-3 border-b border-slate-200 px-5">
        {meta?.logo_url ? (
          <img src={meta.logo_url} alt="" className="size-9 rounded-lg object-contain" />
        ) : (
          <img src="/favicon.svg" alt="" className="size-9" />
        )}
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-slate-900">{orgName}</p>
          <p className="truncate text-xs text-slate-500">{t('app.tagline')}</p>
        </div>
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
        {groups.map((group) => {
          const items = group.items.filter((item) => !(item.hideEmpty && item.counter && !counters?.[item.counter]))
          if (!items.length) return null
          return (
            <div key={group.title}>
              <p className="mb-2 px-3 text-xs font-semibold tracking-wider text-slate-400 uppercase">{group.title}</p>
              <ul className="space-y-0.5">
                {items.map(({ to, label, icon: Icon, counter }) => (
                  <li key={to}>
                    <NavLink
                      to={to}
                      end={to === '/'}
                      onClick={onNavigate}
                      className={({ isActive }) =>
                        cn(
                          'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                          isActive ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
                        )
                      }
                    >
                      <Icon className="size-5 shrink-0" />
                      <span className="flex-1 truncate">{label}</span>
                      {counter && !!counters?.[counter] && (
                        <span className="min-w-5 rounded-full bg-brand-600 px-1.5 text-center text-xs leading-5 font-semibold text-white tabular-nums">
                          {counters[counter] > 99 ? '99+' : counters[counter]}
                        </span>
                      )}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          )
        })}
      </nav>
      {meta && <p className="px-5 py-3 text-xs text-slate-400">Korxon v{meta.version}</p>}
    </div>
  )
}

function UserMenu() {
  const { t } = useTranslation()
  const roleLabel = useRoleLabel()
  const navigate = useNavigate()
  const me = useAuth((s) => s.me)
  const [open, setOpen] = useState(false)
  if (!me) return null

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2 rounded-lg p-1 pr-2 hover:bg-slate-100"
      >
        <Avatar name={me.user.full_name} src={me.employee?.photo_url} size="sm" />
        <span className="hidden text-left md:block">
          <span className="block max-w-40 truncate text-sm font-medium text-slate-900">{me.user.full_name}</span>
          <span className="block text-xs text-slate-500">{roleLabel(me.user.role)}</span>
        </span>
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
          <div className="absolute right-0 z-40 mt-2 w-52 rounded-xl border border-slate-200 bg-white p-1 shadow-lg">
            <button
              type="button"
              className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-700 hover:bg-slate-100"
              onClick={() => {
                setOpen(false)
                navigate('/profile')
              }}
            >
              <UserRound className="size-4" /> {t('nav.profile')}
            </button>
            <button
              type="button"
              className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-red-600 hover:bg-red-50"
              onClick={async () => {
                await logout()
                navigate('/login', { replace: true })
              }}
            >
              <LogOut className="size-4" /> {t('nav.logout')}
            </button>
          </div>
        </>
      )}
    </div>
  )
}

export function AppLayout() {
  const { t } = useTranslation()
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="min-h-dvh">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-slate-200 bg-white lg:block">
        <Sidebar />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-white shadow-xl">
            <button
              type="button"
              className="absolute top-4 right-3 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              onClick={() => setMobileOpen(false)}
              aria-label={t('common.close')}
            >
              <X className="size-5" />
            </button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
          <button
            type="button"
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label={t('nav.menu')}
          >
            <Menu className="size-5" />
          </button>
          <button
            type="button"
            onClick={openPalette}
            aria-label={t('palette.placeholder')}
            className="flex h-9 shrink-0 items-center gap-2 rounded-lg border-slate-200 px-2 text-sm text-slate-400 transition-colors hover:border-slate-300 hover:bg-white sm:w-full sm:max-w-xs sm:shrink sm:border sm:bg-slate-50 sm:px-3"
          >
            <Search className="size-5 sm:size-4" />
            <span className="hidden flex-1 truncate text-left sm:inline">{t('palette.placeholder')}</span>
            <kbd className="hidden rounded border border-slate-200 bg-white px-1.5 font-sans text-[11px] text-slate-500 sm:inline">Ctrl K</kbd>
          </button>
          <div className="flex-1" />
          <LanguageSwitcher />
          <NotificationBell />
          <UserMenu />
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
          <Suspense fallback={<PageLoader />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
      <ConfirmHost />
      <CommandPalette />
    </div>
  )
}
