import { Award, Clock, GraduationCap, Plus, Users } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { useCourses, useSaveCourse } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, Field, Input, Modal, PageHeader, Tabs } from '@/components/ui'
import { COURSE_TONE } from '@/features/courses'
import { attempt } from '@/lib/attempt'
import { cn, formatDate, localDay } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { Course } from '@/types/modules'

export default function CoursesPage() {
  const { t } = useTranslation()
  const manager = useCan()('courses.manage')
  const [params, setParams] = useSearchParams()
  const manage = manager && params.get('tab') === 'manage'
  const [creating, setCreating] = useState(false)
  const query = useCourses(manage)

  return (
    <>
      <PageHeader
        title={t('courses.title')}
        description={t('courses.subtitle')}
        actions={manager && <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>{t('courses.add')}</Button>}
      />
      {manager && (
        <div className="mb-4">
          <Tabs
            value={manage ? 'manage' : 'my'}
            onChange={(v) => setParams(v === 'manage' ? { tab: v } : {}, { replace: true })}
            tabs={[{ value: 'my', label: t('courses.tabs.my') }, { value: 'manage', label: t('courses.tabs.manage') }]}
          />
        </div>
      )}
      <QueryState query={query} empty={!query.data?.length && t('courses.empty')} icon={<GraduationCap className="size-6" />}>
        <div className={cn('grid gap-4 md:grid-cols-2 xl:grid-cols-3', query.isFetching && 'opacity-60')}>
          {query.data?.map((c) => <CourseCard key={c.id} course={c} manage={manage} />)}
        </div>
      </QueryState>
      {creating && <CreateModal onClose={() => setCreating(false)} />}
    </>
  )
}

function CourseCard({ course: c, manage }: { course: Course; manage: boolean }) {
  const { t } = useTranslation()
  const progress = c.lessons_count ? (c.lessons_done / c.lessons_count) * 100 : 0
  return (
    <Link to={manage ? `/courses/${c.id}/manage` : `/courses/${c.id}`}>
      <Card className="flex h-full flex-col p-5 transition-shadow hover:shadow-md">
        <div className="flex items-start gap-2">
          <h3 className="min-w-0 flex-1 font-medium text-slate-900">{c.title}</h3>
          {manage ? <Badge tone={COURSE_TONE[c.status]}>{t(`courses.status.${c.status}`)}</Badge> : c.completed_at ? <Badge tone="green"><Award className="mr-1 inline size-3" />{t('courses.completed')}</Badge> : !c.enrolled && <Badge tone="blue">{t('courses.open')}</Badge>}
        </div>
        <p className="mt-1 line-clamp-3 flex-1 text-sm text-slate-600">{c.description}</p>
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
          <span>{t('courses.lessons_count', { count: c.lessons_count })}</span>
          {c.duration_minutes > 0 && <span className="inline-flex items-center gap-1"><Clock className="size-3.5" />{t('courses.minutes', { count: c.duration_minutes })}</span>}
          {manage && <span className="inline-flex items-center gap-1"><Users className="size-3.5" />{t('courses.students_count', { done: c.completed_count ?? 0, total: c.enrolled_count ?? 0 })}</span>}
          {!manage && c.enrolled && !c.completed_at && c.due_date && <span className={cn(c.due_date < localDay() && 'font-medium text-red-600')}>{t('tests.due', { date: formatDate(c.due_date) })}</span>}
        </div>
        {!manage && c.enrolled && !c.completed_at && (
          <div className="mt-3 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${progress}%` }} /></div>
        )}
      </Card>
    </Link>
  )
}

function CreateModal({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const save = useSaveCourse()
  const [title, setTitle] = useState('')
  const submit = async () => {
    const data = { title, description: null, is_open: false, is_sequential: true, has_certificate: true, assessment_id: null, lessons: [] }
    const done = await attempt(() => save.mutateAsync({ data }))
    if (done) navigate(`/courses/${done.data.id}/manage`)
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={t('courses.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!title.trim()} onClick={submit}>{t('common.create')}</Button>
        </>
      }
    >
      <Field label={t('common.name')} required><Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} autoFocus /></Field>
    </Modal>
  )
}
