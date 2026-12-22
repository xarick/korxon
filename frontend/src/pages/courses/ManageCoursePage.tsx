import { ArrowDown, ArrowUp, Eye, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'

import { useCourse, useCourseStatus, useDeleteCourse, useEnroll, useEnrollments, useSaveCourse, useUnenroll } from '@/api/modules'
import { useAssessments } from '@/api/resources'
import { BackLink } from '@/components/content/BackLink'
import { MarkdownEditor } from '@/components/content/MarkdownEditor'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, CardHeader, Checkbox, confirm, EmptyState, Field, Input, PageHeader, Select, Tabs, Textarea } from '@/components/ui'
import { Attachments } from '@/features/attachments/Attachments'
import { DepartmentChecklist } from '@/features/audience/DepartmentChecklist'
import { COURSE_TONE } from '@/features/courses'
import { MultiUserPicker } from '@/features/users/MultiUserPicker'
import { attempt } from '@/lib/attempt'
import { cn, formatDate } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { UserMini } from '@/types/api'
import type { CourseDetail, CourseStatus } from '@/types/modules'

export default function ManageCoursePage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const query = useCourse(id)
  return (
    <>
      <BackLink to="/courses?tab=manage" label={t('courses.title')} />
      <QueryState query={query}>{query.data && <Body key={query.data.id} course={query.data} />}</QueryState>
    </>
  )
}

function Body({ course }: { course: CourseDetail }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const status = useCourseStatus(course.id)
  const remove = useDeleteCourse()
  const [tab, setTab] = useState<'content' | 'students'>('content')
  const setStatus = (value: CourseStatus) => attempt(() => status.mutateAsync(value), t('common.saved'))
  const onDelete = async () => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name: course.title }), confirmText: t('common.delete'), danger: true }))) return
    if (await attempt(() => remove.mutateAsync(course.id), t('common.deleted'))) navigate('/courses?tab=manage', { replace: true })
  }

  return (
    <>
      <PageHeader
        title={course.title}
        description={<Badge tone={COURSE_TONE[course.status]}>{t(`courses.status.${course.status}`)}</Badge>}
        actions={
          <>
            <Button variant="ghost" size="sm" icon={<Eye className="size-4" />} onClick={() => navigate(`/courses/${course.id}`)}>{t('editor.preview')}</Button>
            <Button variant="ghost" size="sm" className="hover:text-red-600" icon={<Trash2 className="size-4" />} onClick={onDelete}>{t('common.delete')}</Button>
            {course.status === 'published' ? (
              <Button variant="secondary" size="sm" loading={status.isPending} onClick={() => setStatus('archived')}>{t('courses.archive')}</Button>
            ) : (
              <Button size="sm" loading={status.isPending} onClick={() => setStatus('published')}>{t('courses.publish')}</Button>
            )}
          </>
        }
      />
      <div className="mb-4">
        <Tabs value={tab} onChange={setTab} tabs={[{ value: 'content', label: t('courses.content') }, { value: 'students', label: t('courses.students') }]} />
      </div>
      {/* Yashiriladi, lekin o'chirilmaydi: saqlanmagan o'zgarishlar yo'qolmasin */}
      <div className={cn(tab !== 'content' && 'hidden')}><ContentTab course={course} /></div>
      {tab === 'students' && <StudentsTab course={course} />}
    </>
  )
}

interface DraftLesson {
  key: number
  id: number | null
  title: string
  body: string
  video: string
  minutes: string
}
let nextKey = 0
const draftLessons = (course: CourseDetail): DraftLesson[] =>
  course.lessons.map((l) => ({ key: nextKey++, id: l.id, title: l.title, body: l.body ?? '', video: l.video_url ?? '', minutes: String(l.duration_minutes ?? '') }))

function ContentTab({ course }: { course: CourseDetail }) {
  const { t } = useTranslation()
  const save = useSaveCourse()
  const canTests = useCan()('assessments.manage')
  const { data: tests = [] } = useAssessments({ status: 'published' }, canTests)
  const [form, setForm] = useState({
    title: course.title,
    description: course.description ?? '',
    is_open: course.is_open,
    is_sequential: course.is_sequential,
    has_certificate: course.has_certificate,
    assessment: String(course.assessment?.id ?? ''),
  })
  const [lessons, setLessons] = useState(() => draftLessons(course))
  const [openKey, setOpenKey] = useState<number | null>(null)
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }))
  const update = (key: number, patch: Partial<DraftLesson>) => setLessons(lessons.map((l) => (l.key === key ? { ...l, ...patch } : l)))
  const move = (index: number, by: number) => {
    const next = [...lessons]
    const [row] = next.splice(index, 1)
    next.splice(index + by, 0, row)
    setLessons(next)
  }
  const removeLesson = async (l: DraftLesson) => {
    if ((l.id || l.body) && !(await confirm({ title: t('common.confirm_delete_title'), message: t('courses.delete_lesson', { name: l.title }), confirmText: t('common.delete'), danger: true }))) return
    setLessons(lessons.filter((x) => x.key !== l.key))
  }

  const submit = async () => {
    const { assessment, description, ...rest } = form
    const done = await attempt(
      () =>
        save.mutateAsync({
          id: course.id,
          data: {
            ...rest,
            description: description || null,
            assessment_id: Number(assessment) || null,
            lessons: lessons.map((l) => ({ id: l.id, title: l.title, body: l.body || null, video_url: l.video || null, duration_minutes: Number(l.minutes) || null })),
          },
        }),
      t('common.saved'),
    )
    if (done) {
      // Yangi darslar endi id oldi — qayta saqlashda nusxa yaratilmasin
      const opened = lessons.findIndex((l) => l.key === openKey)
      const fresh = draftLessons(done.data)
      setLessons(fresh)
      setOpenKey(fresh[opened]?.key ?? null)
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="min-w-0 space-y-3 lg:col-span-2">
        {lessons.map((l, i) => (
          <Card key={l.key} className="p-4">
            <div className="flex items-center gap-2">
              <span className="w-5 text-sm font-medium text-slate-400">{i + 1}</span>
              <Input value={l.title} onChange={(e) => update(l.key, { title: e.target.value })} placeholder={t('courses.lesson_title')} aria-label={t('courses.lesson_title')} maxLength={255} />
              <Button variant="ghost" size="icon" disabled={i === 0} aria-label={t('editor.up')} onClick={() => move(i, -1)}><ArrowUp className="size-4" /></Button>
              <Button variant="ghost" size="icon" disabled={i === lessons.length - 1} aria-label={t('editor.down')} onClick={() => move(i, 1)}><ArrowDown className="size-4" /></Button>
              <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('common.delete')} onClick={() => removeLesson(l)}><Trash2 className="size-4" /></Button>
              <Button variant="secondary" size="sm" aria-expanded={openKey === l.key} onClick={() => setOpenKey(openKey === l.key ? null : l.key)}>{openKey === l.key ? t('common.close') : t('common.edit')}</Button>
            </div>
            {openKey === l.key && (
              <div className="mt-4 space-y-4 pl-7">
                <div className="grid gap-4 sm:grid-cols-[1fr_9rem]">
                  <Field label={t('courses.video')} hint={t('courses.video_hint')}><Input type="url" value={l.video} onChange={(e) => update(l.key, { video: e.target.value })} placeholder="https://" maxLength={512} /></Field>
                  <Field label={t('courses.duration')}><Input type="number" min={1} max={1000} value={l.minutes} onChange={(e) => update(l.key, { minutes: e.target.value })} /></Field>
                </div>
                <MarkdownEditor value={l.body} onChange={(body) => update(l.key, { body })} />
                {l.id ? <Attachments owner="lesson" ownerId={l.id} /> : <p className="text-xs text-slate-500">{t('courses.save_for_files')}</p>}
              </div>
            )}
          </Card>
        ))}
        {!lessons.length && <Card><EmptyState title={t('courses.no_lessons')} /></Card>}
        <Button
          variant="secondary"
          icon={<Plus className="size-4" />}
          onClick={() => {
            const lesson = { key: nextKey++, id: null, title: '', body: '', video: '', minutes: '' }
            setLessons([...lessons, lesson])
            setOpenKey(lesson.key)
          }}
        >
          {t('courses.add_lesson')}
        </Button>
      </div>
      <Card className="h-fit space-y-4 p-5 lg:sticky lg:top-20">
        <Field label={t('common.name')} required><Input value={form.title} onChange={(e) => set({ title: e.target.value })} maxLength={255} /></Field>
        <Field label={t('common.description')}><Textarea value={form.description} onChange={(e) => set({ description: e.target.value })} maxLength={5000} /></Field>
        <Field label={t('courses.assessment')} hint={t('courses.assessment_hint')}>
          <Select value={form.assessment} disabled={!canTests} onChange={(e) => set({ assessment: e.target.value })}>
            <option value="">{t('courses.no_test')}</option>
            {course.assessment && !tests.some((x) => x.id === course.assessment?.id) && <option value={course.assessment.id}>{course.assessment.title}</option>}
            {tests.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}
          </Select>
        </Field>
        <Checkbox label={t('courses.is_open')} checked={form.is_open} onChange={(e) => set({ is_open: e.target.checked })} />
        <Checkbox label={t('courses.is_sequential')} checked={form.is_sequential} onChange={(e) => set({ is_sequential: e.target.checked })} />
        <Checkbox label={t('courses.has_certificate')} checked={form.has_certificate} onChange={(e) => set({ has_certificate: e.target.checked })} />
        <Button className="w-full" loading={save.isPending} disabled={!form.title.trim() || lessons.some((l) => !l.title.trim())} onClick={submit}>{t('common.save')}</Button>
      </Card>
    </div>
  )
}

function StudentsTab({ course }: { course: CourseDetail }) {
  const { t } = useTranslation()
  const { data: rows = [] } = useEnrollments(course.id)
  const enroll = useEnroll(course.id)
  const unenroll = useUnenroll(course.id)
  const [users, setUsers] = useState<UserMini[]>([])
  const [departments, setDepartments] = useState<number[]>([])
  const [due, setDue] = useState('')

  const submit = async () => {
    const done = await attempt(() => enroll.mutateAsync({ user_ids: users.map((u) => u.id), department_ids: departments, due_date: due || null }))
    if (!done) return
    toast.success(t('tests.assigned', done.data))
    setUsers([])
    setDepartments([])
  }
  const onRemove = async (id: number, name: string) => {
    if (await confirm({ title: t('courses.unenroll'), message: t('courses.unenroll_confirm', { name }), danger: true })) await attempt(() => unenroll.mutateAsync(id))
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <Card className="h-fit space-y-4 p-5 lg:col-span-2">
        <h3 className="font-semibold text-slate-900">{t('courses.assign')}</h3>
        {course.status !== 'published' ? (
          <p className="text-sm text-slate-500">{t('courses.publish_first')}</p>
        ) : (
          <>
            <Field label={t('tests.employees')}><MultiUserPicker value={users} onChange={setUsers} /></Field>
            <Field label={t('tests.departments')} hint={t('tests.departments_hint')}><DepartmentChecklist value={departments} onChange={setDepartments} /></Field>
            <Field label={t('tests.due_date')}><Input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></Field>
            <Button className="w-full" loading={enroll.isPending} disabled={!users.length && !departments.length} onClick={submit}>{t('tests.assign')}</Button>
          </>
        )}
      </Card>
      <Card className="lg:col-span-3">
        <CardHeader title={`${t('courses.students')} (${rows.length})`} />
        {rows.length ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm">
                <div className="min-w-0 flex-1 basis-44">
                  <p className="truncate font-medium text-slate-900">{r.user.full_name}</p>
                  <p className="text-xs text-slate-500">{r.due_date ? t('tests.due', { date: formatDate(r.due_date) }) : t('tests.no_due')}</p>
                </div>
                <span className="text-xs text-slate-500 tabular-nums">{r.lessons_done}/{course.lessons.length}</span>
                {r.test_percent !== null && <span className="text-xs text-slate-500 tabular-nums">{t('courses.test_result', { percent: Math.round(r.test_percent) })}</span>}
                {r.completed_at ? <Badge tone="green">{t('courses.completed_at', { date: formatDate(r.completed_at) })}</Badge> : <Badge tone="blue">{t('courses.in_progress')}</Badge>}
                {!r.completed_at && <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('courses.unenroll')} onClick={() => onRemove(r.id, r.user.full_name)}><Trash2 className="size-4" /></Button>}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title={t('courses.no_students')} />
        )}
      </Card>
    </div>
  )
}
