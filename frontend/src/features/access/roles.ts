import { useTranslation } from 'react-i18next'

import { useRoles } from '@/api/resources'
import { localized } from '@/lib/utils'
import { useAuth, useCan } from '@/stores/auth'

/** Rol kodi → nomi. Tizim rollari tarjimadan, admin yaratgan rollar — bazadagi nomidan. */
export function useRoleLabel() {
  const { t, i18n } = useTranslation()
  const can = useCan()
  const me = useAuth((s) => s.me)
  const canList = can('access.manage') || can('users.manage') || can('announcements.manage') || can('surveys.manage')
  const { data: roles } = useRoles(canList)
  return (code: string) => {
    if (i18n.exists(`roles.${code}`)) return t(`roles.${code}`)
    const role = roles?.find((r) => r.code === code) ?? (me?.role?.code === code ? me.role : null)
    return role ? localized(role.name_uz, role.name_ru) : code
  }
}
