import { Award, CheckCircle2, Circle, ClipboardCheck, Clock, ExternalLink, Lock, Settings2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'

import { useCompleteLesson, useCourse, useEnrollSelf } from '@/api/modules'
import { BackLink } from '@/components/content/BackLink'
import { Markdown } from '@/components/content/Markdown'
import { QueryState } from '@/components/content/QueryState'
import { Button, Card, EmptyState, PageHeader } from '@/components/ui'
import { Attachments } from '@/features/attachments/Attachments'
import { videoEmbed } from '@/features/courses'
import { downloadFile } from '@/lib/api'
import { attempt } from '@/lib/attempt'
import { cn, formatDate } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { CourseDetail } from '@/types/modules'

export default function CoursePage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const query = useCourse(id)
  return (
    <>
      <BackLink to="/courses" label={t('courses.title')} />
      <QueryState query={query}>{query.data && <Body key={query.data.id} course={query.data} />}</QueryState>
    </>
  )
}

function Body({ course }: { course: CourseDetail }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const manager = useCan()('courses.manage')
  const enroll = useEnrollSelf(course.id)
  const complete = useCompleteLesson(course.id)
  const [selected, setSelected] = useState<number | null>(null)
  // Tanlanmagan bo'lsa — birinchi tugallanmagan dars
  const lesson = course.lessons.find((l) => l.id === selected) ?? course.lessons.find((l) => !l.done && !l.locked) ?? course.lessons[0]
  const embed = lesson?.video_url ? videoEmbed(lesson.video_url) : null

  const finish = async () => {
    const done = await attempt(() => complete.mutateAsync(lesson.id))
    if (!done) return
    const next = done.data.lessons.find((l) => !l.done && !l.locked)
    if (next) setSelected(next.id)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <>
      <PageHeader
        title={course.title}
        description={course.description}
        actions={
          <>
            {manager && <Button variant="secondary" size="sm" icon={<Settings2 className="size-4" />} onClick={() => navigate(`/courses/${course.id}/manage`)}>{t('courses.tabs.manage')}</Button>}
            {!course.enrolled && course.is_open && course.status === 'published' && <Button loading={enroll.isPending} onClick={() => attempt(() => enroll.mutateAsync(), t('courses.enrolled'))}>{t('courses.enroll')}</Button>}
          </>
        }
      />
      {course.completed_at && (
        <Card className="mb-6 flex flex-wrap items-center gap-3 border-emerald-200 bg-emerald-50/50 p-5">
          <Award className="size-6 text-emerald-600" />
          <p className="flex-1 text-sm font-medium text-emerald-900">{t('courses.completed_at', { date: formatDate(course.completed_at) })}</p>
          {course.certificate_code && <Button size="sm" onClick={() => attempt(() => downloadFile(`/courses/certificates/${course.certificate_code}/pdf`))}>{t('courses.certificate')}</Button>}
        </Card>
      )}
      {course.test_pending && (
        <Card className="mb-6 flex flex-wrap items-center gap-3 border-brand-200 bg-brand-50/50 p-5">
          <ClipboardCheck className="size-6 text-brand-600" />
          <p className="flex-1 text-sm text-slate-800">{t('courses.test_pending', { name: course.assessment?.title })}</p>
          <Link to="/tests" className="inline-flex h-8 items-center rounded-lg bg-brand-600 px-3 text-sm font-medium text-white hover:bg-brand-700">{t('courses.go_test')}</Link>
        </Card>
      )}
      {!lesson ? (
        <Card><EmptyState title={t('courses.no_lessons')} /></Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
          <Card className="h-fit">
            <ol className="divide-y divide-slate-100">
              {course.lessons.map((l, i) => (
                <li key={l.id}>
                  <button type="button" disabled={l.locked} onClick={() => setSelected(l.id)} className={cn('flex w-full items-start gap-3 px-4 py-3 text-left text-sm disabled:cursor-not-allowed', l.id === lesson.id ? 'bg-brand-50' : 'enabled:hover:bg-slate-50')}>
                    {l.done ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" /> : l.locked ? <Lock className="mt-0.5 size-4 shrink-0 text-slate-300" /> : <Circle className="mt-0.5 size-4 shrink-0 text-slate-300" />}
                    <span className={cn('min-w-0 flex-1', l.locked ? 'text-slate-400' : 'text-slate-800')}>
                      {i + 1}. {l.title}
                      {l.duration_minutes && <span className="mt-0.5 flex items-center gap-1 text-xs text-slate-400"><Clock className="size-3" />{t('courses.minutes', { count: l.duration_minutes })}</span>}
                    </span>
                  </button>
                </li>
              ))}
              {course.assessment && (
                <li className="flex items-center gap-3 px-4 py-3 text-sm text-slate-600">
                  <ClipboardCheck className={cn('size-4 shrink-0', course.completed_at ? 'text-emerald-600' : 'text-slate-300')} />
                  {t('courses.final_test', { name: course.assessment.title })}
                </li>
              )}
            </ol>
          </Card>
          <Card className="min-w-0 space-y-5 p-6">
            <h2 className="text-lg font-semibold text-slate-900">{lesson.title}</h2>
            {lesson.locked && <p className="text-sm text-slate-500">{course.enrolled ? t('courses.locked') : t('courses.enroll_first')}</p>}
            {embed ? (
              <iframe src={embed} title={lesson.title} className="aspect-video w-full rounded-lg" allow="fullscreen; picture-in-picture" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
            ) : lesson.video_url ? (
              <a href={lesson.video_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-700 hover:underline"><ExternalLink className="size-4" />{t('courses.open_video')}</a>
            ) : null}
            {lesson.body && <Markdown>{lesson.body}</Markdown>}
            {!lesson.locked && <Attachments owner="lesson" ownerId={lesson.id} />}
            {course.enrolled && !lesson.done && !lesson.locked && (
              <div className="border-t border-slate-100 pt-5"><Button icon={<CheckCircle2 className="size-4" />} loading={complete.isPending} onClick={finish}>{t('courses.lesson_done')}</Button></div>
            )}
          </Card>
        </div>
      )}
    </>
  )
}
