import {
  AlertTriangle,
  BarChart3,
  Briefcase,
  Building,
  Cake,
  CalendarClock,
  CalendarDays,
  ChevronRight,
  ClipboardCheck,
  FileSignature,
  GraduationCap,
  ListChecks,
  Megaphone,
  Network,
  Plane,
  SquareKanban,
  UserPlus,
  Users,
  UserSearch,
} from 'lucide-react'
import type { ComponentType, ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { useDashboard, useMyDashboard } from '@/api/resources'
import { Avatar, Badge, Card, CardHeader, EmptyState, ErrorState, PageHeader, PageLoader } from '@/components/ui'
import { useModules } from '@/features/modules/modules'
import { TodayCard } from '@/features/attendance/TodayCard'
import { isOverdue, PRIORITY_TONE, STATUS_DOT } from '@/features/tasks/meta'
import { errorMessage } from '@/lib/api'
import { cn, deptName, formatDate, formatDayMonth, localized, positionTitle } from '@/lib/utils'
import { useAuth, useCan } from '@/stores/auth'
import type { EmployeeCard } from '@/types/api'

const TODO_META = {
  document: { icon: FileSignature, tone: 'bg-sky-50 text-sky-700' },
  onboarding: { icon: ListChecks, tone: 'bg-amber-50 text-amber-700' },
  course: { icon: GraduationCap, tone: 'bg-brand-50 text-brand-700' },
}

function Stat({
  label,
  value,
  icon: Icon,
  tone,
  to,
  alert,
}: {
  label: string
  value: number
  icon: ComponentType<{ className?: string }>
  tone: string
  to?: string
  alert?: boolean
}) {
  const body = (
    <Card className={cn('h-full p-4 transition-shadow sm:p-5', to && 'hover:shadow-md', alert && value > 0 && 'border-red-200 bg-red-50/40')}>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:gap-4">
        <div className={cn('w-fit rounded-xl p-2.5 sm:p-3', tone)}>
          <Icon className="size-5" />
        </div>
        <div className="min-w-0">
          <p className="text-2xl font-semibold text-slate-900 tabular-nums">{value}</p>
          <p className="text-sm leading-snug text-slate-500">{label}</p>
        </div>
      </div>
    </Card>
  )
  return to ? <Link to={to} className="block">{body}</Link> : body
}

function PeopleList({ items, empty, renderDate }: { items: EmployeeCard[]; empty: string; renderDate: (e: EmployeeCard) => ReactNode }) {
  if (!items.length) return <p className="px-5 py-8 text-center text-sm text-slate-500">{empty}</p>
  return (
    <ul className="divide-y divide-slate-100">
      {items.map((e) => (
        <li key={e.id}>
          <Link to={`/employees/${e.id}`} className="flex items-center gap-3 px-5 py-3 hover:bg-slate-50">
            <Avatar name={e.full_name} src={e.photo_url} size="sm" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-slate-900">{e.full_name}</p>
              <p className="truncate text-xs text-slate-500">{positionTitle(e.position) || deptName(e.department)}</p>
            </div>
            <div className="shrink-0 text-right text-xs text-slate-500">{renderDate(e)}</div>
          </Link>
        </li>
      ))}
    </ul>
  )
}

function MoreLink({ to }: { to: string }) {
  const { t } = useTranslation()
  return (
    <Link to={to} className="inline-flex items-center gap-0.5 text-sm font-medium text-brand-700 hover:underline">
      {t('dashboard.all')} <ChevronRight className="size-4" />
    </Link>
  )
}

function todayIso() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

export default function DashboardPage() {
  const { t } = useTranslation()
  const me = useAuth((s) => s.me)
  const can = useCan()
  const enabled = useModules()
  const { data, isLoading, error, refetch } = useMyDashboard()

  if (isLoading) return <PageLoader />
  if (error || !data) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const today = todayIso()
  const openTasks = Object.values(data.tasks_by_status).reduce((a, b) => a + (b ?? 0), 0)
  // Xodim ismi «Familiya Ism Otasining ismi» tartibida; xodimga bog'lanmagan hisobda ism erkin yoziladi
  const firstName = me?.employee?.full_name.split(' ')[1] ?? me?.user.full_name ?? ''
  const todo = data.assessments.length + data.surveys.length + data.todos.length

  return (
    <>
      <PageHeader title={t('dashboard.greeting', { name: firstName })} description={t('dashboard.subtitle')} />

      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        {enabled('tasks') && <Stat label={t('dashboard.my_open_tasks')} value={openTasks} icon={SquareKanban} tone="bg-brand-50 text-brand-700" to="/tasks?scope=assigned" />}
        {enabled('tasks') && <Stat label={t('dashboard.my_overdue')} value={data.tasks_overdue} icon={AlertTriangle} tone="bg-red-50 text-red-600" to="/tasks?scope=assigned" alert />}
        {enabled('announcements') && <Stat label={t('dashboard.unread_announcements')} value={data.announcements_unread} icon={Megaphone} tone="bg-amber-50 text-amber-700" to="/announcements" />}
        <Stat label={t('dashboard.waiting_for_me')} value={todo} icon={ClipboardCheck} tone="bg-emerald-50 text-emerald-700" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          {enabled('attendance') && <TodayCard className="lg:hidden" />}
          {enabled('tasks') && (
            <Card>
              <CardHeader title={t('dashboard.my_tasks')} actions={<MoreLink to="/tasks?scope=assigned" />} />
              {data.my_tasks.length ? (
                <ul className="divide-y divide-slate-100">
                  {data.my_tasks.map((task) => {
                    const overdue = isOverdue(task)
                    return (
                      <li key={task.id}>
                        <Link to={`/tasks?open=${task.id}`} className="flex items-center gap-3 px-5 py-3 hover:bg-slate-50">
                          <span className={cn('size-2.5 shrink-0 rounded-full', STATUS_DOT[task.status])} title={t(`tasks.status.${task.status}`)} />
                          <span className="min-w-0 flex-1 truncate text-sm font-medium text-slate-900">{task.title}</span>
                          <Badge tone={PRIORITY_TONE[task.priority]}>{t(`tasks.priority.${task.priority}`)}</Badge>
                          {task.due_date && (
                            <span className={cn('inline-flex shrink-0 items-center gap-1 text-xs', overdue ? 'font-medium text-red-600' : 'text-slate-500')}>
                              <CalendarDays className="size-3.5" />
                              {formatDayMonth(task.due_date)}
                            </span>
                          )}
                        </Link>
                      </li>
                    )
                  })}
                </ul>
              ) : (
                <EmptyState icon={<SquareKanban className="size-6" />} title={t('dashboard.no_tasks')} description={t('dashboard.no_tasks_hint')} />
              )}
            </Card>
          )}

          {enabled('announcements') && (
            <Card>
              <CardHeader title={t('nav.announcements')} actions={<MoreLink to="/announcements" />} />
              {data.announcements.length ? (
                <ul className="divide-y divide-slate-100">
                  {data.announcements.map((a) => (
                    <li key={a.id}>
                      <Link to={`/announcements?open=${a.id}`} className="flex items-center gap-3 px-5 py-3 hover:bg-slate-50">
                        <span className={cn('size-2 shrink-0 rounded-full', a.is_read ? 'bg-transparent' : 'bg-brand-600')} />
                        <span className={cn('min-w-0 flex-1 truncate text-sm', a.is_read ? 'text-slate-600' : 'font-semibold text-slate-900')}>{a.title}</span>
                        {a.is_important && <Badge tone="red">{t('announcements.important')}</Badge>}
                        <span className="shrink-0 text-xs text-slate-400">{formatDayMonth(a.created_at)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="px-5 py-8 text-center text-sm text-slate-500">{t('announcements.empty')}</p>
              )}
            </Card>
          )}
        </div>

        <div className="min-w-0 space-y-6">
          {enabled('attendance') && <TodayCard className="hidden lg:block" />}
          <Card>
            <CardHeader title={t('dashboard.waiting_for_me')} />
            {todo ? (
              <ul className="divide-y divide-slate-100">
                {data.todos.map((x) => {
                  const { icon: Icon, tone } = TODO_META[x.kind]
                  return (
                    <li key={`${x.kind}${x.id}`}>
                      <Link to={x.link} className="flex items-center gap-3 px-5 py-3 hover:bg-slate-50">
                        <span className={cn('rounded-lg p-2', tone)}><Icon className="size-4" /></span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-medium text-slate-900">{x.title}</span>
                          <span className={cn('block truncate text-xs', x.due_date && x.due_date < today ? 'text-red-600' : 'text-slate-500')}>
                            {[t(`dashboard.todo.${x.kind}`), x.subtitle, x.due_date && t('tests.due', { date: formatDate(x.due_date) })].filter(Boolean).join(' · ')}
                          </span>
                        </span>
                      </Link>
                    </li>
                  )
                })}
                {data.assessments.map((a) => (
                  <li key={`a${a.id}`}>
                    <Link to="/tests" className="flex items-center gap-3 px-5 py-3 hover:bg-slate-50">
                      <span className="rounded-lg bg-emerald-50 p-2 text-emerald-700"><ClipboardCheck className="size-4" /></span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium text-slate-900">{a.title}</span>
                        <span className="block text-xs text-slate-500">
                          {a.in_progress ? t('tests.continue') : t('tests.not_started')}
                          {a.due_date && ` · ${t('tests.due', { date: formatDate(a.due_date) })}`}
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
                {data.surveys.map((s) => (
                  <li key={`s${s.id}`}>
                    <Link to={`/surveys/${s.id}`} className="flex items-center gap-3 px-5 py-3 hover:bg-slate-50">
                      <span className="rounded-lg bg-violet-50 p-2 text-violet-700"><BarChart3 className="size-4" /></span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium text-slate-900">{s.title}</span>
                        <span className="block text-xs text-slate-500">
                          {s.ends_at ? t('surveys.until', { date: formatDate(s.ends_at) }) : t('surveys.open')}
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="px-5 py-8 text-center text-sm text-slate-500">{t('dashboard.nothing_waiting')}</p>
            )}
          </Card>

          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><Cake className="size-4 text-pink-500" />{t('dashboard.birthdays')}</span>} />
            <PeopleList
              items={data.birthdays}
              empty={t('dashboard.no_birthdays')}
              renderDate={(e) =>
                e.date === today ? <span className="font-semibold text-pink-600">{t('dashboard.today')}</span> : formatDayMonth(e.date)
              }
            />
          </Card>
        </div>
      </div>

      {can('dashboard.org') && <OrgSection />}
    </>
  )
}

function OrgSection() {
  const { t } = useTranslation()
  const enabled = useModules()
  const { data } = useDashboard()
  if (!data) return null
  const maxDept = Math.max(1, ...data.by_department.map((d) => d.count))

  return (
    <section className="mt-10">
      <h2 className="mb-4 text-lg font-semibold text-slate-900">{t('dashboard.organization')}</h2>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <Stat label={t('dashboard.employees_total')} value={data.employees_total} icon={Users} tone="bg-brand-50 text-brand-700" to="/employees" />
        <Stat label={t('dashboard.new_this_month')} value={data.new_this_month} icon={UserPlus} tone="bg-emerald-50 text-emerald-700" />
        <Stat label={t('dashboard.on_leave')} value={data.on_leave} icon={Plane} tone="bg-amber-50 text-amber-700" />
        <Stat label={t('dashboard.on_probation')} value={data.on_probation} icon={CalendarClock} tone="bg-violet-50 text-violet-700" />
        {enabled('tasks') && <Stat label={t('dashboard.tasks_open')} value={data.tasks_open} icon={SquareKanban} tone="bg-sky-50 text-sky-700" to="/tasks" />}
        {enabled('tasks') && <Stat label={t('dashboard.tasks_overdue')} value={data.tasks_overdue} icon={AlertTriangle} tone="bg-red-50 text-red-600" to="/tasks" alert />}
        {enabled('candidates') && <Stat label={t('dashboard.candidates_active')} value={data.candidates_active} icon={UserSearch} tone="bg-teal-50 text-teal-700" to="/candidates" />}
        {enabled('assessments') && <Stat label={t('dashboard.pending_review')} value={data.attempts_pending_review} icon={ClipboardCheck} tone="bg-orange-50 text-orange-700" to="/tests/manage" alert />}
      </div>
      <div className="mt-4 grid grid-cols-3 gap-3 sm:gap-4">
        <Stat label={t('dashboard.branches')} value={data.branches_total} icon={Building} tone="bg-slate-100 text-slate-700" to="/structure" />
        <Stat label={t('dashboard.departments')} value={data.departments_total} icon={Network} tone="bg-slate-100 text-slate-700" to="/structure" />
        <Stat label={t('dashboard.positions')} value={data.positions_total} icon={Briefcase} tone="bg-slate-100 text-slate-700" to="/structure" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="min-w-0 lg:col-span-2">
          <CardHeader title={t('dashboard.by_department')} />
          {data.by_department.length ? (
            <ul className="space-y-3 px-5 py-4">
              {data.by_department.map((d) => (
                <li key={d.id ?? 'none'}>
                  <div className="mb-1 flex justify-between gap-3 text-sm">
                    <span className="truncate text-slate-700">{d.id ? localized(d.name_uz, d.name_ru) : t('dashboard.no_department')}</span>
                    <span className="font-medium text-slate-900 tabular-nums">{d.count}</span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-100">
                    <div className="h-2 rounded-full bg-brand-600" style={{ width: `${(d.count / maxDept) * 100}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState title={t('common.empty')} />
          )}
        </Card>
        <Card className="min-w-0">
          <CardHeader title={t('dashboard.recent_hires')} />
          <PeopleList items={data.recent_hires} empty={t('common.empty')} renderDate={(e) => formatDate(e.date)} />
        </Card>
      </div>
    </section>
  )
}
