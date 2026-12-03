import { Plus, Trash2, Users } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDeleteGroup, useGroup, useGroups, useSaveGroup } from '@/api/resources'
import { Button, Card, confirm, EmptyState, ErrorState, Field, Input, Modal, Spinner, Textarea } from '@/components/ui'
import { PermissionChecklist } from '@/features/access/PermissionChecklist'
import { MultiUserPicker } from '@/features/users/MultiUserPicker'
import { errorMessage } from '@/lib/api'
import { localized } from '@/lib/utils'
import type { Permission, UserGroupDetail, UserMini } from '@/types/api'

export function GroupsTab() {
  const { t } = useTranslation()
  const { data: groups, isLoading, error, refetch } = useGroups()
  const [editing, setEditing] = useState<{ id?: number } | null>(null)

  if (isLoading) return <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
  if (error || !groups) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  return (
    <>
      <div className="mb-4 flex items-center justify-between gap-3">
        <p className="text-sm text-slate-500">{t('access.groups_hint')}</p>
        <Button size="sm" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('access.add_group')}</Button>
      </div>
      {groups.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {groups.map((g) => (
            <button key={g.id} type="button" onClick={() => setEditing({ id: g.id })} className="text-left">
              <Card className="h-full p-5 transition-shadow hover:shadow-md">
                <div className="flex items-start gap-3">
                  <span className="rounded-xl bg-brand-50 p-2.5 text-brand-700"><Users className="size-5" /></span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-slate-900">{localized(g.name_uz, g.name_ru)}</p>
                    <p className="text-sm text-slate-500">
                      {t('access.members_count', { count: g.members_count })} · {t('access.perms_count', { count: g.permissions.length })}
                    </p>
                    {g.description && <p className="mt-2 line-clamp-2 text-sm text-slate-600">{g.description}</p>}
                  </div>
                </div>
              </Card>
            </button>
          ))}
        </div>
      ) : (
        <Card>
          <EmptyState icon={<Users className="size-6" />} title={t('access.no_groups')} description={t('access.no_groups_hint')} />
        </Card>
      )}
      {editing && (editing.id ? <LoadGroup id={editing.id} onClose={() => setEditing(null)} /> : <GroupForm onClose={() => setEditing(null)} />)}
    </>
  )
}

function LoadGroup({ id, onClose }: { id: number; onClose: () => void }) {
  const { data } = useGroup(id)
  if (!data) return null
  return <GroupForm group={data} onClose={onClose} />
}

function GroupForm({ group, onClose }: { group?: UserGroupDetail; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveGroup()
  const remove = useDeleteGroup()
  const [nameUz, setNameUz] = useState(group?.name_uz ?? '')
  const [nameRu, setNameRu] = useState(group?.name_ru ?? '')
  const [description, setDescription] = useState(group?.description ?? '')
  const [members, setMembers] = useState<UserMini[]>(group?.members ?? [])
  const [permissions, setPermissions] = useState<Permission[]>(group?.permissions ?? [])

  const submit = async () => {
    try {
      await save.mutateAsync({
        id: group?.id,
        data: { name_uz: nameUz, name_ru: nameRu || null, description: description || null, permissions, user_ids: members.map((m) => m.id) },
      })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const del = async () => {
    if (!group || !(await confirm({ title: t('access.delete_group'), message: t('access.delete_group_confirm'), danger: true }))) return
    await remove.mutateAsync(group.id)
    toast.success(t('common.deleted'))
    onClose()
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={group ? localized(group.name_uz, group.name_ru) : t('access.add_group')}
      footer={
        <>
          {group && (
            <Button variant="ghost" className="mr-auto text-red-600" icon={<Trash2 className="size-4" />} onClick={del}>{t('common.delete')}</Button>
          )}
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!nameUz.trim()} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('common.name_uz')} required><Input value={nameUz} onChange={(e) => setNameUz(e.target.value)} /></Field>
          <Field label={t('common.name_ru')}><Input value={nameRu} onChange={(e) => setNameRu(e.target.value)} /></Field>
          <Field label={t('common.description')} className="sm:col-span-2"><Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        </div>
        <Field label={t('access.members')}>
          <MultiUserPicker value={members} onChange={setMembers} />
        </Field>
        <div>
          <h4 className="mb-2 text-sm font-medium text-slate-700">{t('access.group_permissions')}</h4>
          <PermissionChecklist value={permissions} onChange={setPermissions} />
        </div>
      </div>
    </Modal>
  )
}
