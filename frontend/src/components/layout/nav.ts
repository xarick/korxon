import {
  BarChart3,
  CalendarClock,
  Clock,
  Building2,
  ClipboardCheck,
  FileText,
  History,
  KeyRound,
  LayoutDashboard,
  Megaphone,
  Network,
  Package,
  ShieldCheck,
  SquareKanban,
  UserSearch,
  Users,
} from 'lucide-react'
import type { ComponentType } from 'react'
import { useTranslation } from 'react-i18next'
import { create } from 'zustand'

import type { Counters, Permission } from '@/types/api'

export interface NavItem {
  to: string
  label: string
  icon: ComponentType<{ className?: string }>
  perm?: Permission
  /** Menyu yonidagi raqam (`/dashboard/counters` dan) */
  counter?: keyof Counters
}

export function useNav(): { title: string; items: NavItem[] }[] {
  const { t } = useTranslation()
  return [
    {
      title: t('nav.main'),
      items: [
        { to: '/', label: t('nav.dashboard'), icon: LayoutDashboard },
        { to: '/tasks', label: t('nav.tasks'), icon: SquareKanban, counter: 'tasks' },
        { to: '/requests', label: t('nav.requests'), icon: FileText, counter: 'requests' },
        { to: '/attendance', label: t('nav.attendance'), icon: Clock },
        { to: '/bookings', label: t('nav.bookings'), icon: CalendarClock },
        { to: '/announcements', label: t('nav.announcements'), icon: Megaphone, counter: 'announcements' },
        { to: '/tests', label: t('nav.tests'), icon: ClipboardCheck, counter: 'assessments' },
        { to: '/surveys', label: t('nav.surveys'), icon: BarChart3, counter: 'surveys' },
      ],
    },
    {
      title: t('nav.people'),
      items: [
        { to: '/employees', label: t('nav.employees'), icon: Users },
        { to: '/structure', label: t('nav.structure'), icon: Network },
        { to: '/candidates', label: t('nav.candidates'), icon: UserSearch, perm: 'candidates.manage' },
      ],
    },
    {
      title: t('nav.management'),
      items: [
        { to: '/organization', label: t('nav.organization'), icon: Building2 },
        { to: '/assets', label: t('nav.assets'), icon: Package, perm: 'assets.manage' },
        { to: '/users', label: t('nav.users'), icon: ShieldCheck, perm: 'users.manage' },
        { to: '/access', label: t('nav.access'), icon: KeyRound, perm: 'access.manage' },
        { to: '/audit', label: t('nav.audit'), icon: History, perm: 'audit.read' },
      ],
    },
  ]
}


export const usePalette = create<{ open: boolean }>(() => ({ open: false }))

export const openPalette = () => usePalette.setState({ open: true })
