import { useTranslation } from 'react-i18next'

import { useDepartments, useGroups } from '@/api/resources'
import { useRoleLabel } from '@/features/access/roles'
import { localized } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Audience, AudienceIn, UserMini } from '@/types/api'

export interface AudienceValue {
  all: boolean
  departments: number[]
  roles: string[]
  groups: number[]
  users: UserMini[]
}

export const EMPTY_AUDIENCE: AudienceValue = { all: true, departments: [], roles: [], groups: [], users: [] }

export function audienceFrom(a: Audience | null | undefined): AudienceValue {
  return a ? { ...a } : EMPTY_AUDIENCE
}

export function audiencePayload(v: AudienceValue): AudienceIn {
  return { ...v, users: v.users.map((u) => u.id) }
}

/** Auditoriyaning qisqa matni: "Hamma" yoki "Savdo bo'limi, Menejer, +2". */
export function useAudienceSummary() {
  const { t } = useTranslation()
  const roleLabel = useRoleLabel()
  const can = useCan()
  // Auditoriya faqat boshqaruvchilarga ko'rsatiladi — boshqalar uchun ro'yxatlar so'ralmaydi
  const manager = can('announcements.manage') || can('surveys.manage') || can('documents.manage') || can('knowledge.manage')
  const { data: departments = [] } = useDepartments(manager)
  const { data: groups = [] } = useGroups(manager)
  return (a: Audience | null | undefined) => {
    if (!a || a.all) return t('audience.all')
    const parts = [
      ...a.departments.map((id) => {
        const d = departments.find((x) => x.id === id)
        return d ? localized(d.name_uz, d.name_ru) : `#${id}`
      }),
      ...a.roles.map(roleLabel),
      ...a.groups.map((id) => {
        const g = groups.find((x) => x.id === id)
        return g ? localized(g.name_uz, g.name_ru) : `#${id}`
      }),
      ...a.users.map((u) => u.full_name),
    ]
    return parts.length > 3 ? `${parts.slice(0, 3).join(', ')} +${parts.length - 3}` : parts.join(', ')
  }
}
