import type { Tone } from '@/components/ui'
import type { Task, TaskPriority, TaskStatus } from '@/types/api'

/** Doska ustunlari tartibi. */
export const TASK_STATUSES: TaskStatus[] = ['todo', 'in_progress', 'review', 'done']

export const TASK_PRIORITIES: TaskPriority[] = ['low', 'medium', 'high', 'urgent']

export const STATUS_DOT: Record<TaskStatus, string> = {
  todo: 'bg-slate-400',
  in_progress: 'bg-blue-500',
  review: 'bg-amber-500',
  done: 'bg-emerald-500',
}

export const PRIORITY_TONE: Record<TaskPriority, Tone> = {
  low: 'gray',
  medium: 'blue',
  high: 'amber',
  urgent: 'red',
}

function today() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** Muddati o'tgan (va hali bajarilmagan) vazifa. */
export function isOverdue(task: Pick<Task, 'status' | 'due_date'>) {
  return task.status !== 'done' && !!task.due_date && task.due_date < today()
}

/** Ustun ichidagi tartib: kartochka `before` dan oldinga (yoki oxiriga) qo'yilganda yangi qiymat. */
export function sortOrderBetween(column: Task[], beforeId: number | null): number {
  if (!column.length) return 0
  const found = beforeId === null ? -1 : column.findIndex((t) => t.id === beforeId)
  const index = found < 0 ? column.length : found
  if (index === 0) return column[0].sort_order - 1
  if (index >= column.length) return column[column.length - 1].sort_order + 1
  return (column[index - 1].sort_order + column[index].sort_order) / 2
}

/** Vazifalarni ustunlarga ajratib, har birini tartiblaydi (server bilan bir xil: sort_order, keyin yangilari). */
export function groupByStatus(tasks: Task[]): Record<TaskStatus, Task[]> {
  const columns = Object.fromEntries(TASK_STATUSES.map((s) => [s, [] as Task[]])) as Record<TaskStatus, Task[]>
  tasks.forEach((task) => columns[task.status].push(task))
  TASK_STATUSES.forEach((s) => columns[s].sort((a, b) => a.sort_order - b.sort_order || b.id - a.id))
  return columns
}
