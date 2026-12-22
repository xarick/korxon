import { Archive, ArchiveRestore, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useDeleteProject, useProjects, useSaveProject } from '@/api/resources'
import { Button, Checkbox, confirm, EmptyState, Field, Input, Modal, Spinner, Textarea } from '@/components/ui'
import { MultiUserPicker } from '@/features/users/MultiUserPicker'
import { errorMessage } from '@/lib/api'
import type { Project, UserMini } from '@/types/api'

export function ProjectsModal({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation()
  const [archived, setArchived] = useState(false)
  const { data } = useProjects(archived)
  const save = useSaveProject()
  const remove = useDeleteProject()
  const [editing, setEditing] = useState<{ project?: Project } | null>(null)
  const fail = (e: unknown) => toast.error(errorMessage(e))

  if (editing) return <ProjectForm project={editing.project} onClose={() => setEditing(null)} />

  const onDelete = async (p: Project) => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('tasks.project_delete', { name: p.name }), danger: true }))) return
    remove.mutate(p.id, { onError: fail })
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t('tasks.projects')}
      description={t('tasks.projects_hint')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>
          {data?.can_create && <Button icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('tasks.project_new')}</Button>}
        </>
      }
    >
      <Checkbox label={t('tasks.show_archived')} checked={archived} onChange={(e) => setArchived(e.target.checked)} />
      {!data ? (
        <div className="flex justify-center py-10"><Spinner /></div>
      ) : !data.items.length ? (
        <EmptyState title={t('tasks.no_projects')} />
      ) : (
        <ul className="mt-3 divide-y divide-slate-100">
          {data.items.map((p) => (
            <li key={p.id} className="flex items-center gap-3 py-3">
              <div className="min-w-0 flex-1">
                <p className="font-medium text-slate-900">{p.name}{p.is_archived && <span className="ml-2 text-xs font-normal text-slate-400">{t('tasks.archived')}</span>}</p>
                <p className="truncate text-xs text-slate-500">
                  {[p.owner?.full_name, t('tasks.members_count', { count: p.members.length }), t('tasks.project_progress', { done: p.tasks_done, total: p.tasks_total })].filter(Boolean).join(' · ')}
                </p>
                <div className="mt-1.5 h-1.5 max-w-64 overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full rounded-full bg-emerald-500" style={{ width: `${p.tasks_total ? (100 * p.tasks_done) / p.tasks_total : 0}%` }} />
                </div>
              </div>
              {p.can_edit && (
                <div className="flex">
                  <Button variant="ghost" size="icon" aria-label={t('common.edit')} onClick={() => setEditing({ project: p })}><Pencil className="size-4" /></Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    title={t(p.is_archived ? 'tasks.unarchive' : 'tasks.archive')}
                    aria-label={t(p.is_archived ? 'tasks.unarchive' : 'tasks.archive')}
                    onClick={() => save.mutate({ id: p.id, data: { is_archived: !p.is_archived } }, { onError: fail })}
                  >
                    {p.is_archived ? <ArchiveRestore className="size-4" /> : <Archive className="size-4" />}
                  </Button>
                  <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('common.delete')} onClick={() => onDelete(p)}><Trash2 className="size-4" /></Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </Modal>
  )
}

function ProjectForm({ project, onClose }: { project?: Project; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveProject()
  const [name, setName] = useState(project?.name ?? '')
  const [description, setDescription] = useState(project?.description ?? '')
  const [members, setMembers] = useState<UserMini[]>(project?.members ?? [])

  const submit = async () => {
    try {
      await save.mutateAsync({ id: project?.id, data: { name, description: description || null, member_ids: members.map((m) => m.id) } })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={project ? project.name : t('tasks.project_new')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.back')}</Button>
          <Button loading={save.isPending} disabled={!name.trim()} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="min-h-80 space-y-4">
        <Field label={t('common.name')} required><Input autoFocus maxLength={255} value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label={t('common.description')}><Textarea maxLength={5000} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        <Field label={t('tasks.members')} hint={t('tasks.members_hint')}><MultiUserPicker value={members} onChange={setMembers} /></Field>
      </div>
    </Modal>
  )
}
