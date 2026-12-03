import { useTranslation } from 'react-i18next'

import { usePermissionCatalog } from '@/api/resources'
import { Spinner } from '@/components/ui'
import { cn } from '@/lib/utils'
import { useAuth } from '@/stores/auth'
import type { Permission } from '@/types/api'

/** Ruxsatlar modul bo'yicha guruhlangan ro'yxati (rol va guruh uchun). */
export function PermissionChecklist({ value, onChange, disabled }: { value: Permission[]; onChange: (v: Permission[]) => void; disabled?: boolean }) {
  const { t } = useTranslation()
  const { data: catalog, isLoading } = usePermissionCatalog()
  const mine = useAuth((s) => s.me?.permissions ?? [])
  if (isLoading || !catalog) return <div className="flex justify-center py-6"><Spinner /></div>
  const toggle = (p: Permission) => onChange(value.includes(p) ? value.filter((x) => x !== p) : [...value, p])

  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {catalog.map((group) => {
        const all = group.permissions.every((p) => value.includes(p))
        return (
          <fieldset key={group.module} className="rounded-lg border border-slate-200 p-3">
            <legend className="flex w-full items-center justify-between px-1 text-sm font-medium text-slate-800">
              {t(`access.modules.${group.module}`)}
              {!disabled && (
                <button
                  type="button"
                  className="ml-2 text-xs font-normal text-brand-700 hover:underline"
                  onClick={() =>
                    onChange(all ? value.filter((p) => !group.permissions.includes(p)) : [...new Set([...value, ...group.permissions.filter((p) => mine.includes(p))])])
                  }
                >
                  {all ? t('access.none') : t('access.all')}
                </button>
              )}
            </legend>
            <div className="space-y-1">
              {group.permissions.map((p) => {
                // O'zida yo'q ruxsatni boshqaga berib bo'lmaydi (server ham tekshiradi)
                const locked = disabled || (!mine.includes(p) && !value.includes(p))
                return (
                  <label key={p} className={cn('flex items-start gap-2 rounded px-1 py-1 text-sm', locked ? 'opacity-60' : 'cursor-pointer hover:bg-slate-50')}>
                    <input type="checkbox" className="mt-0.5 size-4 rounded border-slate-300 text-brand-600" checked={value.includes(p)} disabled={locked} onChange={() => toggle(p)} />
                    <span>
                      <span className="block text-slate-800">{t(`access.perms.${p}`)}</span>
                      <code className="text-[11px] text-slate-400">{p}</code>
                    </span>
                  </label>
                )
              })}
            </div>
          </fieldset>
        )
      })}
    </div>
  )
}
