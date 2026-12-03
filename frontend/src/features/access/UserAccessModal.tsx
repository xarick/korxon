import { Ban, Check, Minus } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useGroups, usePermissionCatalog, useSaveUserAccess, useUserAccess } from '@/api/resources'
import { Badge, Button, Modal, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn, localized } from '@/lib/utils'
import type { Effect, Permission, User, UserAccess } from '@/types/api'

import { useRoleLabel } from './roles'

type Overrides = Partial<Record<Permission, Effect>>

/** Bitta xodimning ruxsatlari: rol + guruhlar + shaxsiy ruxsat/taqiq. */
export function UserAccessModal({ user, onClose }: { user: User; onClose: () => void }) {
  const { t } = useTranslation()
  const { data, isLoading } = useUserAccess(user.id)
  return (
    <Modal open onClose={onClose} size="xl" title={t('access.user_title', { name: user.full_name })} description={t('access.user_hint')}>
      {isLoading || !data ? <div className="flex justify-center py-10"><Spinner /></div> : <Editor user={user} access={data} onClose={onClose} />}
    </Modal>
  )
}

function Editor({ user, access, onClose }: { user: User; access: UserAccess; onClose: () => void }) {
  const { t } = useTranslation()
  const roleLabel = useRoleLabel()
  const { data: catalog = [] } = usePermissionCatalog()
  const { data: allGroups = [] } = useGroups()
  const save = useSaveUserAccess(user.id)
  const [groupIds, setGroupIds] = useState(access.groups.map((g) => g.id))
  const [overrides, setOverrides] = useState<Overrides>(() => Object.fromEntries(access.overrides.map((o) => [o.permission, o.effect])))
  const superAdmin = access.role === 'super_admin'

  const inherited = useMemo(() => {
    const sources = new Map<Permission, string[]>()
    const add = (p: Permission, src: string) => sources.set(p, [...(sources.get(p) ?? []), src])
    access.role_permissions.forEach((p) => add(p, roleLabel(access.role)))
    allGroups.filter((g) => groupIds.includes(g.id)).forEach((g) => g.permissions.forEach((p) => add(p, localized(g.name_uz, g.name_ru))))
    return sources
  }, [access, allGroups, groupIds, roleLabel])

  const cycle = (p: Permission) =>
    setOverrides((o) => {
      const next = { ...o }
      // bo'sh → ruxsat → taqiq → bo'sh
      if (!o[p]) next[p] = 'allow'
      else if (o[p] === 'allow') next[p] = 'deny'
      else delete next[p]
      return next
    })

  const submit = async () => {
    try {
      await save.mutateAsync({
        group_ids: groupIds,
        overrides: Object.entries(overrides).map(([permission, effect]) => ({ permission, effect })),
      })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-slate-500">{t('users.role')}:</span>
        <Badge tone="blue">{roleLabel(access.role)}</Badge>
        {superAdmin && <span className="text-slate-500">— {t('access.super_admin_all')}</span>}
      </div>

      {allGroups.length > 0 && (
        <section>
          <h4 className="mb-2 text-sm font-medium text-slate-700">{t('access.groups')}</h4>
          <div className="flex flex-wrap gap-1.5">
            {allGroups.map((g) => {
              const on = groupIds.includes(g.id)
              return (
                <button
                  key={g.id}
                  type="button"
                  onClick={() => setGroupIds(on ? groupIds.filter((x) => x !== g.id) : [...groupIds, g.id])}
                  className={cn('rounded-full border px-3 py-1 text-sm', on ? 'border-brand-600 bg-brand-600 text-white' : 'border-slate-300 text-slate-700 hover:border-slate-400')}
                >
                  {localized(g.name_uz, g.name_ru)}
                </button>
              )
            })}
          </div>
        </section>
      )}

      <section>
        <h4 className="mb-1 text-sm font-medium text-slate-700">{t('access.overrides')}</h4>
        <p className="mb-3 text-xs text-slate-500">{t('access.overrides_hint')}</p>
        <div className="overflow-hidden rounded-lg border border-slate-200">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs text-slate-500">
              <tr>
                <th className="px-3 py-2 font-medium">{t('access.permission')}</th>
                <th className="hidden px-3 py-2 font-medium sm:table-cell">{t('access.source')}</th>
                <th className="px-3 py-2 text-center font-medium">{t('access.personal')}</th>
                <th className="px-3 py-2 text-center font-medium">{t('access.result')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {catalog.map((group) => [
                <tr key={group.module} className="bg-slate-50/60">
                  <td colSpan={4} className="px-3 py-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">{t(`access.modules.${group.module}`)}</td>
                </tr>,
                ...group.permissions.map((p) => {
                  const from = inherited.get(p)
                  const effect = overrides[p]
                  const result = superAdmin || (effect !== 'deny' && (effect === 'allow' || !!from))
                  return (
                    <tr key={p}>
                      <td className="px-3 py-2 text-slate-800">{t(`access.perms.${p}`)}</td>
                      <td className="hidden px-3 py-2 text-xs text-slate-500 sm:table-cell">{from?.join(', ') ?? '—'}</td>
                      <td className="px-3 py-2 text-center">
                        <button
                          type="button"
                          disabled={superAdmin}
                          onClick={() => cycle(p)}
                          title={t(`access.effect.${effect ?? 'inherit'}`)}
                          className={cn(
                            'inline-flex h-7 min-w-24 items-center justify-center gap-1 rounded-md border px-2 text-xs font-medium',
                            effect === 'allow' && 'border-emerald-300 bg-emerald-50 text-emerald-700',
                            effect === 'deny' && 'border-red-300 bg-red-50 text-red-700',
                            !effect && 'border-slate-200 text-slate-500 hover:bg-slate-50',
                          )}
                        >
                          {effect === 'allow' ? <Check className="size-3.5" /> : effect === 'deny' ? <Ban className="size-3.5" /> : <Minus className="size-3.5" />}
                          {t(`access.effect.${effect ?? 'inherit'}`)}
                        </button>
                      </td>
                      <td className="px-3 py-2 text-center">
                        {result ? <Check className="mx-auto size-4 text-emerald-600" /> : <Minus className="mx-auto size-4 text-slate-300" />}
                      </td>
                    </tr>
                  )
                }),
              ])}
            </tbody>
          </table>
        </div>
      </section>

      <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button loading={save.isPending} onClick={submit} disabled={superAdmin}>{t('common.save')}</Button>
      </div>
    </div>
  )
}
