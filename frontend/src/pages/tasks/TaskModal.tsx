import { EyeOff, Send, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useAddComment, useDeleteComment, useDeleteTask, useMoveTask, useProjects, useSaveTask, useTask, useUnwatchTask } from '@/api/resources'
import { Avatar, Badge, Button, confirm, ErrorState, Field, Input, Modal, PageLoader, Select, Textarea } from '@/components/ui'
import { DepartmentSelect } from '@/features/employees/selects'
import { isOverdue, PRIORITY_TONE, STATUS_DOT, TASK_PRIORITIES, TASK_STATUSES } from '@/features/tasks/meta'
import { MultiUserPicker } from '@/features/users/MultiUserPicker'
import { UserPicker } from '@/features/users/UserPicker'
import { errorMessage } from '@/lib/api'
import { toPayload } from '@/lib/forms'
import { cn, formatDate, formatDateTime } from '@/lib/utils'
import { useAuth, useCan } from '@/stores/auth'
import type { TaskDetail, TaskStatus, UserMini } from '@/types/api'
import { Attachments } from '@/features/attachments/Attachments'

import { Checklist, TaskChecklist } from './Checklist'

interface TaskModalProps {
  /** Mavjud vazifa; berilmasa — yangi vazifa yaratiladi */
  taskId: number | null
  initialStatus?: TaskStatus
  /** Yangi vazifa shu loyihada ochiladi */
  initialProject?: number
  onClose: () => void
}

export function TaskModal({ taskId, initialStatus = 'todo', initialProject, onClose }: TaskModalProps) {
  const { t } = useTranslation()
  const { data, isLoading, error, refetch } = useTask(taskId)

  if (taskId && !data) {
    return (
      <Modal open onClose={onClose} title={t('tasks.task')} size="xl">
        {isLoading ? <PageLoader /> : <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />}
      </Modal>
    )
  }
  return <TaskEditor key={data?.id ?? 'new'} task={data} initialStatus={initialStatus} initialProject={initialProject} onClose={onClose} />
}

interface TaskEditorProps {
  task?: TaskDetail
  initialStatus: TaskStatus
  initialProject?: number
  onClose: () => void
}

function TaskEditor({ task, initialStatus, initialProject, onClose }: TaskEditorProps) {
  const { t } = useTranslation()
  const save = useSaveTask()
  const remove = useDeleteTask()
  const move = useMoveTask()
  const editable = !task || task.can_edit
  const unwatch = useUnwatchTask()
  const myId = useAuth((s) => s.me?.user.id)
  const { data: projectList } = useProjects()
  const projects = (projectList?.items ?? []).map(({ id, name }) => ({ id, name }))
  // Arxivlangan yoki ko'rinmaydigan loyiha ham ro'yxatda tursin
  if (task?.project && !projects.some((p) => p.id === task.project?.id)) projects.unshift(task.project)
  const [watchers, setWatchers] = useState<UserMini[]>(task?.watchers ?? [])
  const [steps, setSteps] = useState<string[]>([])
  const [assigneeName, setAssigneeName] = useState(task?.assignee?.full_name ?? null)

  const { register, handleSubmit, control, formState } = useForm({
    defaultValues: {
      title: task?.title ?? '',
      description: task?.description ?? '',
      priority: task?.priority ?? 'medium',
      due_date: task?.due_date ?? '',
      assignee_id: task?.assignee?.id ?? null,
      department_id: String(task?.department?.id ?? ''),
      project_id: String(task?.project?.id ?? initialProject ?? ''),
      recurrence: task?.recurrence ?? '',
    },
  })
  const [projectId, recurrence] = useWatch({ control, name: ['project_id', 'recurrence'] })

  const submit = handleSubmit(async (values) => {
    const data = toPayload(values, ['department_id', 'project_id'])
    data.watcher_ids = watchers.map((w) => w.id)
    // Yangi vazifada bo'lim tanlanmasa — server ijrochining bo'limini qo'yadi
    if (!task) Object.assign(data, { status: initialStatus, checklist: steps })
    try {
      await save.mutateAsync({ id: task?.id, data })
      toast.success(task ? t('common.saved') : t('tasks.created'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  })

  const stopWatching = async () => {
    if (!task) return
    try {
      await unwatch.mutateAsync(task.id)
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const changeStatus = async (status: TaskStatus) => {
    if (!task || status === task.status) return
    try {
      await move.mutateAsync({ id: task.id, status, sort_order: task.sort_order })
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const onDelete = async () => {
    if (!task) return
    const ok = await confirm({
      title: t('common.confirm_delete_title'),
      message: t('common.confirm_delete', { name: task.title }),
      confirmText: t('common.delete'),
      danger: true,
    })
    if (!ok) return
    try {
      await remove.mutateAsync(task.id)
      toast.success(t('common.deleted'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={task ? t('tasks.task_number', { id: task.id }) : t('tasks.new')}
      footer={
        <>
          {task?.can_edit && (
            <Button variant="ghost" className="mr-auto text-red-600 hover:bg-red-50" icon={<Trash2 className="size-4" />} onClick={onDelete}>
              {t('common.delete')}
            </Button>
          )}
          {task && !task.can_edit && task.watchers.some((w) => w.id === myId) && (
            <Button variant="ghost" className="mr-auto" icon={<EyeOff className="size-4" />} loading={unwatch.isPending} onClick={stopWatching}>
              {t('tasks.unwatch')}
            </Button>
          )}
          <Button variant="secondary" onClick={onClose}>
            {editable ? t('common.cancel') : t('common.close')}
          </Button>
          {editable && (
            <Button loading={save.isPending} onClick={submit}>
              {task ? t('common.save') : t('common.create')}
            </Button>
          )}
        </>
      }
    >
      <div className="grid gap-6 md:grid-cols-[1fr_15rem]">
        <form onSubmit={submit} className="min-w-0 space-y-4">
          <Field label={t('tasks.fields.title')} required error={formState.errors.title && t('common.required')}>
            <Input {...register('title', { required: true, validate: (v) => !!v.trim() })} disabled={!editable} autoFocus={!task} />
          </Field>
          <Field label={t('tasks.fields.description')}>
            <Textarea {...register('description')} rows={5} disabled={!editable} placeholder={t('tasks.description_hint')} />
          </Field>
          {task ? (
            <TaskChecklist task={task} />
          ) : (
            <Checklist
              editable
              rows={steps.map((text, key) => ({ key, text, done: false }))}
              onRemove={(row) => setSteps(steps.filter((_, i) => i !== row.key))}
              onAdd={async (text) => {
                setSteps([...steps, text])
                return true
              }}
            />
          )}
          {task && <Attachments owner="task" ownerId={task.id} className="border-t border-slate-100 pt-4" />}
          {task && <Comments task={task} />}
        </form>

        <aside className="space-y-4 md:border-l md:border-slate-100 md:pl-6">
          {task && (
            <Field label={t('common.status')}>
              <Select value={task.status} disabled={!task.can_move || move.isPending} onChange={(e) => changeStatus(e.target.value as TaskStatus)}>
                {TASK_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {t(`tasks.status.${s}`)}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Field label={t('tasks.fields.assignee')}>
            <Controller
              control={control}
              name="assignee_id"
              render={({ field }) => (
                <UserPicker
                  value={field.value}
                  label={assigneeName}
                  disabled={!editable}
                  placeholder={t('tasks.assignee_search')}
                  onChange={(id, name) => {
                    field.onChange(id)
                    setAssigneeName(name)
                  }}
                />
              )}
            />
          </Field>
          <Field label={t('tasks.fields.priority')}>
            <Select {...register('priority')} disabled={!editable}>
              {TASK_PRIORITIES.map((p) => (
                <option key={p} value={p}>
                  {t(`tasks.priority.${p}`)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t('tasks.fields.due_date')}>
            <Input type="date" {...register('due_date', { validate: (v, all) => !all.recurrence || !!v })} disabled={!editable} />
          </Field>
          <Field label={t('tasks.recurrence')} hint={recurrence ? t('tasks.recurrence_hint') : undefined} error={formState.errors.due_date && t('tasks.recurrence_needs_due')}>
            <Select {...register('recurrence')} disabled={!editable}>
              <option value="">{t('tasks.recurrences.none')}</option>
              {(['daily', 'weekly', 'monthly'] as const).map((r) => (
                <option key={r} value={r}>
                  {t(`tasks.recurrences.${r}`)}
                </option>
              ))}
            </Select>
          </Field>
          {(projects.length > 0 || projectId) && (
            <Field label={t('tasks.project')}>
              {/* Loyihalar kechroq yuklanadi: qiymat yo'qolmasin uchun boshqariladigan select */}
              <Controller
                control={control}
                name="project_id"
                render={({ field }) => (
                  <Select {...field} disabled={!editable}>
                    <option value="">{t('common.not_selected')}</option>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                )}
              />
            </Field>
          )}
          <Field label={t('tasks.fields.department')} hint={task ? undefined : t('tasks.department_hint')}>
            <DepartmentSelect {...register('department_id')} disabled={!editable} />
          </Field>
          <Field label={t('tasks.watchers')} hint={editable ? t('tasks.watchers_hint') : undefined}>
            {editable ? (
              <MultiUserPicker value={watchers} onChange={setWatchers} />
            ) : (
              <p className="text-sm text-slate-700">{watchers.map((w) => w.full_name).join(', ') || '—'}</p>
            )}
          </Field>
          {task && (
            <dl className="space-y-2 border-t border-slate-100 pt-4 text-xs text-slate-500">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={PRIORITY_TONE[task.priority]}>{t(`tasks.priority.${task.priority}`)}</Badge>
                <span className="inline-flex items-center gap-1.5">
                  <span className={cn('size-2 rounded-full', STATUS_DOT[task.status])} />
                  {t(`tasks.status.${task.status}`)}
                </span>
                {isOverdue(task) && <Badge tone="red">{t('tasks.overdue')}</Badge>}
              </div>
              <p>
                {t('tasks.created_by', { name: task.creator?.full_name ?? '—', date: formatDateTime(task.created_at) })}
              </p>
              {task.completed_at && <p>{t('tasks.completed_on', { date: formatDate(task.completed_at) })}</p>}
            </dl>
          )}
        </aside>
      </div>
    </Modal>
  )
}

function Comments({ task }: { task: TaskDetail }) {
  const { t } = useTranslation()
  const can = useCan()
  const myId = useAuth((s) => s.me?.user.id)
  const add = useAddComment(task.id)
  const remove = useDeleteComment(task.id)
  const [body, setBody] = useState('')

  const send = async () => {
    if (!body.trim()) return
    try {
      await add.mutateAsync(body.trim())
      setBody('')
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <section className="border-t border-slate-100 pt-4">
      <h4 className="mb-3 text-sm font-semibold text-slate-900">
        {t('tasks.comments')} <span className="font-normal text-slate-400">{task.comments.length || ''}</span>
      </h4>
      <ul className="mb-4 space-y-3">
        {task.comments.map((c) => (
          <li key={c.id} className="group flex gap-3">
            <Avatar name={c.author?.full_name ?? '?'} size="sm" />
            <div className="min-w-0 flex-1 rounded-lg bg-slate-50 px-3 py-2">
              <div className="flex items-center justify-between gap-2">
                <p className="truncate text-sm font-medium text-slate-900">{c.author?.full_name ?? '—'}</p>
                <div className="flex shrink-0 items-center gap-1">
                  <span className="text-xs text-slate-400">{formatDateTime(c.created_at)}</span>
                  {(c.author?.id === myId || can('tasks.manage_all')) && (
                    <button
                      type="button"
                      onClick={() => remove.mutate(c.id, { onError: (e) => toast.error(errorMessage(e)) })}
                      className="rounded p-0.5 text-slate-400 opacity-0 group-hover:opacity-100 hover:text-red-600 focus:opacity-100"
                      aria-label={t('common.delete')}
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  )}
                </div>
              </div>
              <p className="mt-0.5 text-sm break-words whitespace-pre-wrap text-slate-700">{c.body}</p>
            </div>
          </li>
        ))}
      </ul>
      <div className="flex items-end gap-2">
        <Textarea
          value={body}
          rows={2}
          maxLength={5000}
          placeholder={t('tasks.comment_placeholder')}
          onChange={(e) => setBody(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
              e.preventDefault()
              void send()
            }
          }}
        />
        <Button size="icon" loading={add.isPending} disabled={!body.trim()} onClick={send} aria-label={t('tasks.send')}>
          {!add.isPending && <Send className="size-4" />}
        </Button>
      </div>
    </section>
  )
}
