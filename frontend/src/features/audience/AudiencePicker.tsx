import { Building2, Globe2, Shield, Users, UserRound } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { useGroups, useRoles } from '@/api/resources'
import { useRoleLabel } from '@/features/access/roles'
import { MultiUserPicker } from '@/features/users/MultiUserPicker'

import { DepartmentChecklist } from './DepartmentChecklist'
import { cn, localized } from '@/lib/utils'
import type { AudienceValue } from './audience'

function toggle<T>(list: T[], item: T) {
  return list.includes(item) ? list.filter((x) => x !== item) : [...list, item]
}

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'rounded-full border px-3 py-1 text-sm transition-colors',
        active ? 'border-brand-600 bg-brand-600 text-white' : 'border-slate-300 bg-white text-slate-700 hover:border-slate-400',
      )}
    >
      {children}
    </button>
  )
}

/** E'lon / so'rovnoma kimga mo'ljallangan: hamma yoki bo'lim, rol, guruh, alohida xodimlar. */
export function AudiencePicker({ value, onChange }: { value: AudienceValue; onChange: (v: AudienceValue) => void }) {
  const { t } = useTranslation()
  const roleLabel = useRoleLabel()
  const { data: roles = [] } = useRoles()
  const { data: groups = [] } = useGroups()
  const set = (patch: Partial<AudienceValue>) => onChange({ ...value, ...patch })

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2">
        {[true, false].map((all) => (
          <button
            key={String(all)}
            type="button"
            onClick={() => set({ all })}
            className={cn(
              'flex items-center gap-2 rounded-lg border px-3 py-2.5 text-left text-sm font-medium transition-colors',
              value.all === all ? 'border-brand-500 bg-brand-50 text-brand-800 ring-1 ring-brand-500' : 'border-slate-300 text-slate-700 hover:bg-slate-50',
            )}
          >
            {all ? <Globe2 className="size-4" /> : <Users className="size-4" />}
            {all ? t('audience.all') : t('audience.selected')}
          </button>
        ))}
      </div>

      {!value.all && (
        <div className="space-y-4 rounded-lg border border-slate-200 bg-slate-50/50 p-4">
          <section>
            <h4 className="mb-2 flex items-center gap-1.5 text-sm font-medium text-slate-700">
              <Building2 className="size-4 text-slate-400" /> {t('audience.departments')}
              <span className="text-xs font-normal text-slate-400">{t('audience.departments_hint')}</span>
            </h4>
            <DepartmentChecklist value={value.departments} onChange={(departments) => set({ departments })} />
          </section>

          <section>
            <h4 className="mb-2 flex items-center gap-1.5 text-sm font-medium text-slate-700">
              <Shield className="size-4 text-slate-400" /> {t('audience.roles')}
            </h4>
            <div className="flex flex-wrap gap-1.5">
              {roles.map((r) => (
                <Chip key={r.code} active={value.roles.includes(r.code)} onClick={() => set({ roles: toggle(value.roles, r.code) })}>
                  {roleLabel(r.code)}
                </Chip>
              ))}
            </div>
          </section>

          {groups.length > 0 && (
            <section>
              <h4 className="mb-2 flex items-center gap-1.5 text-sm font-medium text-slate-700">
                <Users className="size-4 text-slate-400" /> {t('audience.groups')}
              </h4>
              <div className="flex flex-wrap gap-1.5">
                {groups.map((g) => (
                  <Chip key={g.id} active={value.groups.includes(g.id)} onClick={() => set({ groups: toggle(value.groups, g.id) })}>
                    {localized(g.name_uz, g.name_ru)}
                  </Chip>
                ))}
              </div>
            </section>
          )}

          <section>
            <h4 className="mb-2 flex items-center gap-1.5 text-sm font-medium text-slate-700">
              <UserRound className="size-4 text-slate-400" /> {t('audience.users')}
            </h4>
            <MultiUserPicker value={value.users} onChange={(users) => set({ users })} placeholder={t('audience.users_search')} />
          </section>
        </div>
      )}
    </div>
  )
}
