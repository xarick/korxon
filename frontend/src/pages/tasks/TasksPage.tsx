import { CalendarDays, FolderKanban, ListChecks, MessageSquare, Plus, Repeat, Search } from 'lucide-react'
import { useEffect, useMemo, useState, type DragEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { useMoveTask, useProjects, useTasks, type TaskFilters, type TaskScope } from '@/api/resources'
import { Avatar, Badge, Button, Card, ErrorState, Input, PageHeader, PageLoader, Select, Tabs } from '@/components/ui'
import { DepartmentSelect } from '@/features/employees/selects'
import { groupByStatus, isOverdue, PRIORITY_TONE, sortOrderBetween, STATUS_DOT, TASK_PRIORITIES, TASK_STATUSES } from '@/features/tasks/meta'
import { errorMessage } from '@/lib/api'
import { cn, formatDayMonth } from '@/lib/utils'
import type { Task, TaskPriority, TaskStatus } from '@/types/api'

import { ProjectsModal } from './ProjectsModal'
import { TaskModal } from './TaskModal'

/** Kartochka qayerga tashlanmoqda: ustun va qaysi kartochkadan oldin (null — oxiriga). */
interface DropTarget {
  status: TaskStatus
  beforeId: number | null
}

export default function TasksPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get('q') ?? '')
  const [creating, setCreating] = useState<TaskStatus | null>(null)
  const [dragId, setDragId] = useState<number | null>(null)
  const [drop, setDrop] = useState<DropTarget | null>(null)
  const move = useMoveTask()
  const [managing, setManaging] = useState(false)
  const { data: projects } = useProjects()

  const filters: TaskFilters = {
    scope: (params.get('scope') as TaskScope) || 'all',
    q: params.get('q') ?? '',
    priority: (params.get('priority') as TaskPriority) || '',
    department_id: Number(params.get('department_id')) || '',
    project_id: Number(params.get('project_id')) || '',
  }
  const openId = Number(params.get('open')) || null

  const update = (patch: Record<string, string | number | null>) => {
    const next = new URLSearchParams(params)
    Object.entries(patch).forEach(([key, value]) => {
      if (value === null || value === '' || value === 0) next.delete(key)
      else next.set(key, String(value))
    })
    setParams(next, { replace: true })
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      if (search !== (params.get('q') ?? '')) update({ q: search })
    }, 300)
    return () => clearTimeout(timer)
  })

  const { data, isLoading, error, refetch } = useTasks(filters)
  const columns = useMemo(() => groupByStatus(data ?? []), [data])

  const endDrag = () => {
    setDragId(null)
    setDrop(null)
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    const task = data?.find((x) => x.id === dragId)
    const target = drop
    endDrag()
    if (!task || !target || target.beforeId === task.id) return
    const column = columns[target.status].filter((x) => x.id !== task.id)
    const sort_order = sortOrderBetween(column, target.beforeId)
    if (target.status === task.status && sort_order === task.sort_order) return
    move.mutate(
      { id: task.id, status: target.status, sort_order },
      { onError: (err) => toast.error(errorMessage(err)) },
    )
  }

  /** Kartochka ustida: yuqori yarmida — undan oldin, pastki yarmida — keyingisidan oldin. */
  const overCard = (e: DragEvent<HTMLElement>, status: TaskStatus, index: number) => {
    if (dragId === null) return
    e.preventDefault()
    e.stopPropagation()
    const rect = e.currentTarget.getBoundingClientRect()
    const after = e.clientY > rect.top + rect.height / 2
    const list = columns[status]
    const beforeId = after ? (list[index + 1]?.id ?? null) : list[index].id
    if (drop?.status !== status || drop.beforeId !== beforeId) setDrop({ status, beforeId })
  }

  const overColumn = (e: DragEvent, status: TaskStatus) => {
    if (dragId === null) return
    e.preventDefault()
    if (drop?.status !== status) setDrop({ status, beforeId: null })
  }

  const hasFilters = !!(filters.q || filters.priority || filters.department_id || filters.project_id)

  return (
    <>
      <PageHeader
        title={t('tasks.title')}
        description={t('tasks.subtitle')}
        actions={
          <>
          {projects && (projects.can_create || projects.items.length > 0) && (
            <Button variant="secondary" icon={<FolderKanban className="size-4" />} onClick={() => setManaging(true)}>
              {t('tasks.projects')}
            </Button>
          )}
          <Button icon={<Plus className="size-4" />} onClick={() => setCreating('todo')}>
            {t('tasks.add')}
          </Button>
          </>
        }
      />

      <Tabs<TaskScope>
        value={filters.scope ?? 'all'}
        onChange={(scope) => update({ scope: scope === 'all' ? null : scope })}
        tabs={[
          { value: 'all', label: t('tasks.scope.all') },
          { value: 'assigned', label: t('tasks.scope.assigned') },
          { value: 'created', label: t('tasks.scope.created') },
          { value: 'watching', label: t('tasks.scope.watching') },
        ]}
      />

      <div className="mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1.6fr_1fr_1.2fr_1.2fr_auto]">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('tasks.search')} className="pl-9" />
        </div>
        <Select value={filters.priority} onChange={(e) => update({ priority: e.target.value })}>
          <option value="">{t('tasks.all_priorities')}</option>
          {TASK_PRIORITIES.map((p) => (
            <option key={p} value={p}>
              {t(`tasks.priority.${p}`)}
            </option>
          ))}
        </Select>
        <DepartmentSelect
          value={filters.department_id}
          onChange={(e) => update({ department_id: e.target.value })}
          placeholder={t('employees.all_departments')}
        />
        {!!projects?.items.length && (
          <Select value={filters.project_id} onChange={(e) => update({ project_id: e.target.value })} aria-label={t('tasks.project')}>
            <option value="">{t('tasks.all_projects')}</option>
            {projects.items.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
        )}
        {hasFilters && (
          <Button
            variant="ghost"
            onClick={() => {
              setSearch('')
              update({ q: null, priority: null, department_id: null, project_id: null })
            }}
          >
            {t('common.reset')}
          </Button>
        )}
      </div>

      {isLoading ? (
        <PageLoader />
      ) : error ? (
        <Card>
          <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
        </Card>
      ) : (
        <div className="-mx-4 flex snap-x scroll-px-4 gap-4 overflow-x-auto px-4 pb-4 sm:-mx-6 sm:scroll-px-6 sm:px-6 lg:mx-0 lg:grid lg:grid-cols-4 lg:overflow-visible lg:px-0">
          {TASK_STATUSES.map((status) => {
            const list = columns[status]
            const isTarget = drop?.status === status
            return (
              <section
                key={status}
                onDragOver={(e) => overColumn(e, status)}
                onDrop={onDrop}
                className={cn(
                  'flex w-72 shrink-0 snap-start flex-col rounded-xl bg-slate-100/80 p-2 transition-colors lg:w-auto',
                  isTarget && 'bg-brand-50 ring-2 ring-brand-200',
                )}
              >
                <header className="flex items-center gap-2 px-2 py-1.5">
                  <span className={cn('size-2.5 rounded-full', STATUS_DOT[status])} />
                  <h2 className="text-sm font-semibold text-slate-700">{t(`tasks.status.${status}`)}</h2>
                  <span className="text-xs text-slate-500 tabular-nums">{list.length}</span>
                  <button
                    type="button"
                    onClick={() => setCreating(status)}
                    className="ml-auto rounded-md p-1 text-slate-400 hover:bg-white hover:text-slate-700"
                    aria-label={t('tasks.add')}
                  >
                    <Plus className="size-4" />
                  </button>
                </header>
                {status === 'done' && <p className="px-2 pb-1 text-xs text-slate-400">{t('tasks.done_hint')}</p>}
                <div className="flex min-h-24 flex-1 flex-col gap-2 pt-1">
                  {list.map((task, index) => (
                    <div key={task.id} onDragOver={(e) => overCard(e, status, index)}>
                      {isTarget && drop.beforeId === task.id && <DropLine />}
                      <TaskCard
                        task={task}
                        dragging={dragId === task.id}
                        onOpen={() => update({ open: task.id })}
                        onDragStart={() => setDragId(task.id)}
                        onDragEnd={endDrag}
                      />
                    </div>
                  ))}
                  {isTarget && drop.beforeId === null && <DropLine />}
                  {!list.length && !isTarget && (
                    <p className="rounded-lg border border-dashed border-slate-300 px-3 py-6 text-center text-xs text-slate-400">
                      {t('tasks.empty_column')}
                    </p>
                  )}
                </div>
              </section>
            )
          })}
        </div>
      )}

      {managing && <ProjectsModal onClose={() => setManaging(false)} />}
      {creating && <TaskModal taskId={null} initialStatus={creating} initialProject={filters.project_id || undefined} onClose={() => setCreating(null)} />}
      {openId && <TaskModal taskId={openId} onClose={() => update({ open: null })} />}
    </>
  )
}

function DropLine() {
  return <div className="mb-2 h-1 rounded-full bg-brand-500" />
}

interface TaskCardProps {
  task: Task
  dragging: boolean
  onOpen: () => void
  onDragStart: () => void
  onDragEnd: () => void
}

function TaskCard({ task, dragging, onOpen, onDragStart, onDragEnd }: TaskCardProps) {
  const { t } = useTranslation()
  const overdue = isOverdue(task)
  return (
    <button
      type="button"
      draggable={task.can_move}
      onDragStart={(e) => {
        e.dataTransfer.effectAllowed = 'move'
        e.dataTransfer.setData('text/plain', String(task.id))
        onDragStart()
      }}
      onDragEnd={onDragEnd}
      onClick={onOpen}
      className={cn(
        'block w-full rounded-lg border border-slate-200 bg-white p-3 text-left shadow-sm transition hover:border-slate-300 hover:shadow',
        task.can_move && 'cursor-grab active:cursor-grabbing',
        dragging && 'opacity-40',
      )}
    >
      <div className="mb-1.5 flex items-center gap-1.5">
        <Badge tone={PRIORITY_TONE[task.priority]}>{t(`tasks.priority.${task.priority}`)}</Badge>
        {overdue && <Badge tone="red">{t('tasks.overdue')}</Badge>}
        <span className="ml-auto text-xs text-slate-400">#{task.id}</span>
      </div>
      <p className={cn('text-sm font-medium break-words text-slate-900', task.status === 'done' && 'text-slate-500 line-through')}>
        {task.title}
      </p>
      {task.project && <p className="mt-1 truncate text-xs text-slate-500">{task.project.name}</p>}
      <div className="mt-2.5 flex items-center gap-3 text-xs text-slate-500">
        {task.due_date && (
          <span className={cn('inline-flex items-center gap-1', overdue && 'font-medium text-red-600')}>
            <CalendarDays className="size-3.5" />
            {formatDayMonth(task.due_date)}
          </span>
        )}
        {task.recurrence && (
          <span title={t(`tasks.recurrences.${task.recurrence}`)}>
            <Repeat className="size-3.5" aria-label={t(`tasks.recurrences.${task.recurrence}`)} />
          </span>
        )}
        {task.checklist_total > 0 && (
          <span className={cn('inline-flex items-center gap-1', task.checklist_done === task.checklist_total && 'text-emerald-600')}>
            <ListChecks className="size-3.5" />
            {task.checklist_done}/{task.checklist_total}
          </span>
        )}
        {task.comments_count > 0 && (
          <span className="inline-flex items-center gap-1">
            <MessageSquare className="size-3.5" />
            {task.comments_count}
          </span>
        )}
        <span className="ml-auto">
          {task.assignee ? (
            <span title={task.assignee.full_name}>
              <Avatar name={task.assignee.full_name} size="sm" />
            </span>
          ) : (
            <span className="text-slate-400">{t('tasks.unassigned')}</span>
          )}
        </span>
      </div>
    </button>
  )
}
