import { ArrowDown, ArrowUp, ListChecks, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useAddDefaultOnboardingTemplates, useCourses, useDeleteOnboardingTemplate, useOnboardingTemplates, useSaveOnboardingTemplate } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, Checkbox, confirm, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { useModules } from '@/features/modules/modules'
import { UserPicker } from '@/features/users/UserPicker'
import { attempt } from '@/lib/attempt'
import { useCan } from '@/stores/auth'
import type { AssigneeKind, OnboardingTemplate, ProcessKind, StepAction, TemplateStepIn } from '@/types/modules'

export function TemplatesTab() {
  const { t } = useTranslation()
  const query = useOnboardingTemplates()
  const remove = useDeleteOnboardingTemplate()
  const defaults = useAddDefaultOnboardingTemplates()
  const [editing, setEditing] = useState<{ item?: OnboardingTemplate } | null>(null)

  const onDelete = async (item: OnboardingTemplate) => {
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name: item.name }), confirmText: t('common.delete'), danger: true }))) return
    await attempt(() => remove.mutateAsync(item.id), t('common.deleted'))
  }

  return (
    <>
      <div className="mb-4 flex flex-wrap gap-2">
        <Button icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('onboarding.add_template')}</Button>
        <Button variant="secondary" loading={defaults.isPending} onClick={() => attempt(() => defaults.mutateAsync(), t('documents.defaults_added'))}>{t('documents.add_defaults')}</Button>
      </div>
      <QueryState query={query} empty={!query.data?.length && t('onboarding.templates_empty')} icon={<ListChecks className="size-6" />}>
        <div className="grid gap-4 md:grid-cols-2">
          {query.data?.map((x) => (
            <Card key={x.id} className="p-5">
              <div className="flex flex-wrap items-start gap-2">
                <h3 className="min-w-0 flex-1 font-medium text-slate-900">{x.name}</h3>
                {!x.is_active && <Badge>{t('common.inactive')}</Badge>}
                {x.auto_start && <Badge tone="purple">{t('onboarding.auto')}</Badge>}
                <Badge tone={x.kind === 'onboarding' ? 'green' : 'amber'}>{t(`onboarding.kinds.${x.kind}`)}</Badge>
              </div>
              <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm text-slate-600">
                {x.steps.map((s, i) => <li key={i}>{s.title}</li>)}
              </ol>
              <div className="mt-4 flex gap-2">
                <Button size="sm" variant="secondary" icon={<Pencil className="size-4" />} onClick={() => setEditing({ item: x })}>{t('common.edit')}</Button>
                <Button size="sm" variant="ghost" className="hover:text-red-600" icon={<Trash2 className="size-4" />} onClick={() => onDelete(x)}>{t('common.delete')}</Button>
              </div>
            </Card>
          ))}
        </div>
      </QueryState>
      {editing && <Editor item={editing.item} onClose={() => setEditing(null)} />}
    </>
  )
}

type DraftStep = TemplateStepIn & { key: number; assignee_name: string | null }
let nextKey = 0
const emptyStep = (): DraftStep => ({
  key: nextKey++, title: '', description: null, action: 'none', course_id: null, assignee_kind: 'initiator', assignee_id: null, assignee_name: null, due_days: 0,
})

function Editor({ item, onClose }: { item?: OnboardingTemplate; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveOnboardingTemplate()
  const enabled = useModules()
  const canCourses = useCan()('courses.manage') && enabled('courses')
  const { data: courses = [] } = useCourses(canCourses, enabled('courses'))
  const [kind, setKind] = useState<ProcessKind>(item?.kind ?? 'onboarding')
  const [name, setName] = useState(item?.name ?? '')
  const [description, setDescription] = useState(item?.description ?? '')
  const [active, setActive] = useState(item?.is_active ?? true)
  const [auto, setAuto] = useState(item?.auto_start ?? false)
  const [steps, setSteps] = useState<DraftStep[]>(() =>
    item ? item.steps.map(({ assignee, ...s }) => ({ ...s, key: nextKey++, assignee_id: assignee?.id ?? null, assignee_name: assignee?.full_name ?? null })) : [emptyStep()],
  )
  const actions: StepAction[] = kind === 'onboarding' ? ['none', 'course'] : ['none', 'return_assets', 'close_account']
  const update = (key: number, patch: Partial<DraftStep>) => setSteps(steps.map((s) => (s.key === key ? { ...s, ...patch } : s)))
  const move = (index: number, by: number) => {
    const next = [...steps]
    const [row] = next.splice(index, 1)
    next.splice(index + by, 0, row)
    setSteps(next)
  }
  const valid = !!name.trim() && steps.length > 0 && steps.every((s) => s.title.trim() && (s.assignee_kind !== 'user' || s.assignee_id) && (s.action !== 'course' || s.course_id))

  const submit = async () => {
    const data = {
      kind, name, description: description || null, is_active: active, auto_start: auto,
      steps: steps.map((s) => ({
        title: s.title,
        description: s.description,
        action: s.action,
        assignee_kind: s.assignee_kind,
        assignee_id: s.assignee_kind === 'user' ? s.assignee_id : null,
        course_id: s.action === 'course' ? s.course_id : null,
        due_days: s.due_days,
      })),
    }
    if (await attempt(() => save.mutateAsync({ id: item?.id, data }), t('common.saved'))) onClose()
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={item ? t('onboarding.edit_template') : t('onboarding.add_template')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!valid} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('common.name')} required><Input value={name} onChange={(e) => setName(e.target.value)} maxLength={255} /></Field>
          <Field label={t('onboarding.kind')}>
            <Select
              value={kind}
              onChange={(e) => {
                setKind(e.target.value as ProcessKind)
                setSteps(steps.map((s) => ({ ...s, action: 'none' })))
              }}
            >
              {(['onboarding', 'offboarding'] as const).map((k) => <option key={k} value={k}>{t(`onboarding.kinds.${k}`)}</option>)}
            </Select>
          </Field>
        </div>
        <Field label={t('common.description')}><Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          <Checkbox label={t(`onboarding.auto_${kind}`)} checked={auto} onChange={(e) => setAuto(e.target.checked)} />
          <Checkbox label={t('common.active')} checked={active} onChange={(e) => setActive(e.target.checked)} />
        </div>
        <div className="space-y-3">
          {steps.map((s, i) => (
            <div key={s.key} className="space-y-3 rounded-lg border border-slate-200 p-4">
              <div className="flex items-center gap-2">
                <span className="w-5 text-sm font-medium text-slate-400">{i + 1}</span>
                <Input value={s.title} onChange={(e) => update(s.key, { title: e.target.value })} placeholder={t('onboarding.step_title')} aria-label={t('onboarding.step_title')} maxLength={255} />
                <Button variant="ghost" size="icon" disabled={i === 0} aria-label={t('editor.up')} onClick={() => move(i, -1)}><ArrowUp className="size-4" /></Button>
                <Button variant="ghost" size="icon" disabled={i === steps.length - 1} aria-label={t('editor.down')} onClick={() => move(i, 1)}><ArrowDown className="size-4" /></Button>
                <Button variant="ghost" size="icon" className="hover:text-red-600" disabled={steps.length === 1} aria-label={t('common.delete')} onClick={() => setSteps(steps.filter((x) => x.key !== s.key))}><Trash2 className="size-4" /></Button>
              </div>
              <Textarea rows={2} value={s.description ?? ''} onChange={(e) => update(s.key, { description: e.target.value || null })} placeholder={t('common.description')} aria-label={t('common.description')} />
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label={t('onboarding.assignee')}>
                  <Select value={s.assignee_kind} onChange={(e) => update(s.key, { assignee_kind: e.target.value as AssigneeKind })}>
                    {(['employee', 'manager', 'initiator', 'user'] as const).map((k) => <option key={k} value={k}>{t(`onboarding.assignees.${k}`)}</option>)}
                  </Select>
                </Field>
                <Field label={t('onboarding.due_days')} hint={t('onboarding.due_days_hint')}>
                  <Input type="number" min={-365} max={365} value={s.due_days} onChange={(e) => update(s.key, { due_days: Number(e.target.value) })} />
                </Field>
                <Field label={t('onboarding.action')}>
                  <Select value={s.action} onChange={(e) => update(s.key, { action: e.target.value as StepAction })}>
                    {actions.filter((a) => a !== 'course' || enabled('courses')).map((a) => <option key={a} value={a}>{t(`onboarding.actions.${a}`)}</option>)}
                  </Select>
                </Field>
              </div>
              {s.assignee_kind === 'user' && <UserPicker value={s.assignee_id} label={s.assignee_name} onChange={(id, n) => update(s.key, { assignee_id: id, assignee_name: n })} />}
              {s.action === 'course' && (
                <Select value={s.course_id ?? ''} onChange={(e) => update(s.key, { course_id: Number(e.target.value) || null })} aria-label={t('onboarding.actions.course')}>
                  <option value="">{t('onboarding.choose_course')}</option>
                  {courses.filter((c) => c.status === 'published' || c.id === s.course_id).map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
                </Select>
              )}
            </div>
          ))}
          <Button variant="secondary" size="sm" icon={<Plus className="size-4" />} onClick={() => setSteps([...steps, emptyStep()])}>{t('onboarding.add_step')}</Button>
        </div>
      </div>
    </Modal>
  )
}
