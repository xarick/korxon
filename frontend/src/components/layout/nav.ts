import {
  BarChart3,
  BookOpen,
  Boxes,
  CalendarClock,
  Clock,
  Building2,
  ClipboardCheck,
  Handshake,
  FileText,
  FileSignature,
  GraduationCap,
  History,
  KeyRound,
  LifeBuoy,
  ListChecks,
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

import { useModules } from '@/features/modules/modules'
import { useCan } from '@/stores/auth'
import type { Counters, Permission } from '@/types/api'
import type { ModuleCode } from '@/types/modules'

export interface NavItem {
  to: string
  label: string
  icon: ComponentType<{ className?: string }>
  perm?: Permission
  /** Modul o'chirilgan bo'lsa ko'rinmaydi */
  module?: ModuleCode
  /** Menyu yonidagi raqam (`/dashboard/counters` dan) */
  counter?: keyof Counters
  /** Raqam nol bo'lsa menyuda ko'rinmaydi */
  hideEmpty?: boolean
}

/** Joriy foydalanuvchiga ko'rinadigan menyu (ruxsat va yoqilgan modullar bo'yicha). */
export function useNav(): { title: string; items: NavItem[] }[] {
  const { t } = useTranslation()
  const can = useCan()
  const enabled = useModules()
  const groups: { title: string; items: NavItem[] }[] = [
    {
      title: t('nav.main'),
      items: [
        { to: '/', label: t('nav.dashboard'), icon: LayoutDashboard },
        { to: '/tasks', label: t('nav.tasks'), icon: SquareKanban, counter: 'tasks', module: 'tasks' },
        { to: '/requests', label: t('nav.requests'), icon: FileText, counter: 'requests', module: 'requests' },
        { to: '/attendance', label: t('nav.attendance'), icon: Clock, module: 'attendance' },
        { to: '/bookings', label: t('nav.bookings'), icon: CalendarClock, module: 'bookings' },
        { to: '/announcements', label: t('nav.announcements'), icon: Megaphone, counter: 'announcements', module: 'announcements' },
        { to: '/documents', label: t('nav.documents'), icon: FileSignature, counter: 'documents', module: 'documents' },
        { to: '/knowledge', label: t('nav.knowledge'), icon: BookOpen, module: 'knowledge' },
        { to: '/helpdesk', label: t('nav.helpdesk'), icon: LifeBuoy, counter: 'helpdesk', module: 'helpdesk' },
        { to: '/courses', label: t('nav.courses'), icon: GraduationCap, counter: 'courses', module: 'courses' },
        { to: '/tests', label: t('nav.tests'), icon: ClipboardCheck, counter: 'assessments', module: 'assessments' },
        { to: '/surveys', label: t('nav.surveys'), icon: BarChart3, counter: 'surveys', module: 'surveys' },
      ],
    },
    {
      title: t('nav.people'),
      items: [
        { to: '/employees', label: t('nav.employees'), icon: Users },
        { to: '/structure', label: t('nav.structure'), icon: Network },
        { to: '/onboarding', label: t('nav.onboarding'), icon: ListChecks, counter: 'onboarding', hideEmpty: !can('onboarding.manage'), module: 'onboarding' },
        { to: '/candidates', label: t('nav.candidates'), icon: UserSearch, perm: 'candidates.manage', module: 'candidates' },
        { to: '/interviews', label: t('nav.interviews'), icon: Handshake, counter: 'interviews', hideEmpty: true, module: 'candidates' },
      ],
    },
    {
      title: t('nav.management'),
      items: [
        { to: '/organization', label: t('nav.organization'), icon: Building2 },
        { to: '/assets', label: t('nav.assets'), icon: Package, perm: 'assets.manage', module: 'assets' },
        { to: '/warehouse', label: t('nav.warehouse'), icon: Boxes, perm: 'warehouse.manage', module: 'warehouse' },
        { to: '/users', label: t('nav.users'), icon: ShieldCheck, perm: 'users.manage' },
        { to: '/access', label: t('nav.access'), icon: KeyRound, perm: 'access.manage' },
        { to: '/audit', label: t('nav.audit'), icon: History, perm: 'audit.read' },
      ],
    },
  ]
  return groups.map((group) => ({
    ...group,
    items: group.items.filter((i) => (!i.perm || can(i.perm)) && (!i.module || enabled(i.module))),
  }))
}


export const usePalette = create<{ open: boolean }>(() => ({ open: false }))

export const openPalette = () => usePalette.setState({ open: true })
