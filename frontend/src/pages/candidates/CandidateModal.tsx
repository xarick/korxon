import { useQueryClient } from '@tanstack/react-query'
import { Check, ClipboardCheck, Copy, KeyRound, Lock, Mail, Pencil, Phone, Plus, Trash2, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { useAssessments, useCandidate, useDeleteCandidate, useIssueAccess, useRevokeAccess, useSaveCandidate } from '@/api/resources'
import { Badge, Button, Card, confirm, ErrorState, Field, Modal, Select, Spinner } from '@/components/ui'
import { AttemptsTable } from '@/features/assessments/AttemptsTable'
import { ReviewModal } from '@/features/assessments/ReviewModal'
import { api, errorMessage } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import { useCan } from '@/stores/auth'
import type { AccessCredentials, CandidateDetail, CandidateStatus } from '@/types/api'

import { CandidateForm } from './CandidateForm'
import { HireModal } from './HireModal'
import { Interviews } from './Interviews'
import { CANDIDATE_STATUSES, CANDIDATE_TONE } from './meta'

export function CandidateModal({ id, onClose }: { id: number; onClose: () => void }) {
  const { t } = useTranslation()
  const { data, isLoading, error } = useCandidate(id)
  return (
    <Modal open onClose={onClose} size="xl" title={data?.full_name ?? t('common.loading')}>
      {isLoading ? <div className="flex justify-center py-10"><Spinner /></div> : error || !data ? <ErrorState message={errorMessage(error)} /> : <Body c={data} onClose={onClose} />}
    </Modal>
  )
}

function Body({ c, onClose }: { c: CandidateDetail; onClose: () => void }) {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const save = useSaveCandidate()
  const remove = useDeleteCandidate()
  const issue = useIssueAccess(c.id)
  const revoke = useRevokeAccess(c.id)
  const { data: published = [] } = useAssessments({ status: 'published' })
  const [days, setDays] = useState('7')
  const [creds, setCreds] = useState<AccessCredentials | null>(null)
  const can = useCan()
  const [hiring, setHiring] = useState(false)
  const [editing, setEditing] = useState(false)
  const [review, setReview] = useState<number | null>(null)
  const [adding, setAdding] = useState('')
  const closed = c.status === 'hired' || c.status === 'rejected'
  const assignedIds = new Set(c.assessments.map((a) => a.assessment_id))
  const available = published.filter((a) => !assignedIds.has(a.id))

  const setStatus = async (status: CandidateStatus) => {
    try {
      await save.mutateAsync({ id: c.id, data: { status } })
      toast.success(t('common.saved'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const giveAccess = async () => {
    if (c.access_active && !(await confirm({ title: t('candidates.new_password'), message: t('candidates.new_password_confirm') }))) return
    try {
      setCreds(await issue.mutateAsync(Number(days)))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const closeAccess = async () => {
    if (!(await confirm({ title: t('candidates.revoke'), message: t('candidates.revoke_confirm'), danger: true }))) return
    await revoke.mutateAsync(undefined)
    toast.success(t('candidates.revoked'))
  }

  const addTest = async () => {
    if (!adding) return
    try {
      await api.post(`/assessments/${adding}/assign`, { candidate_ids: [c.id] })
      setAdding('')
      await Promise.all([qc.invalidateQueries({ queryKey: ['candidates'] }), qc.invalidateQueries({ queryKey: ['assessments'] })])
      toast.success(t('candidates.test_added'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const del = async () => {
    if (!(await confirm({ title: t('candidates.delete'), message: t('candidates.delete_confirm'), danger: true }))) return
    await remove.mutateAsync(c.id)
    toast.success(t('common.deleted'))
    onClose()
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Badge tone={CANDIDATE_TONE[c.status]}>{t(`candidates.status.${c.status}`)}</Badge>
        {(c.vacancy || c.position_title) && <span className="text-sm text-slate-600">{c.vacancy?.title ?? c.position_title}</span>}
        {c.phone && <a href={`tel:${c.phone}`} className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-brand-700"><Phone className="size-3.5" />{c.phone}</a>}
        {c.email && <a href={`mailto:${c.email}`} className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-brand-700"><Mail className="size-3.5" />{c.email}</a>}
        <div className="ml-auto flex items-center gap-1">
          {c.employee_id ? (
            <Link to={`/employees/${c.employee_id}`} className="px-2 text-sm font-medium text-brand-700 hover:underline">{t('candidates.employee_card')}</Link>
          ) : (
            can('employees.write') && c.status !== 'rejected' && (
              <Button size="sm" icon={<UserPlus className="size-4" />} onClick={() => setHiring(true)}>{t('candidates.hire')}</Button>
            )
          )}
          <Select className="h-8 w-auto py-0 text-sm" value={c.status} disabled={!!c.employee_id} onChange={(e) => setStatus(e.target.value as CandidateStatus)} aria-label={t('common.status')}>
            {CANDIDATE_STATUSES.map((s) => <option key={s} value={s}>{t(`candidates.status.${s}`)}</option>)}
          </Select>
          <Button variant="ghost" size="icon" onClick={() => setEditing(true)} aria-label={t('common.edit')}><Pencil className="size-4" /></Button>
          <Button variant="ghost" size="icon" className="hover:text-red-600" onClick={del} aria-label={t('common.delete')}><Trash2 className="size-4" /></Button>
        </div>
      </div>
      {c.notes && <p className="rounded-lg bg-slate-50 p-3 text-sm whitespace-pre-wrap text-slate-700">{c.notes}</p>}

      <Interviews candidate={c} closed={closed} />

      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <span className={c.access_active ? 'rounded-lg bg-emerald-50 p-2 text-emerald-700' : 'rounded-lg bg-slate-100 p-2 text-slate-500'}>
            {c.access_active ? <KeyRound className="size-5" /> : <Lock className="size-5" />}
          </span>
          <div className="min-w-0 flex-1 text-sm">
            <p className="font-medium text-slate-900">{c.access_active ? t('candidates.access_active') : t('candidates.access_none')}</p>
            <p className="text-slate-500">
              {c.login && <>{t('candidates.login')}: <code className="text-slate-700">{c.login}</code> · </>}
              {c.access_active
                ? t('candidates.until', { date: formatDateTime(c.access_expires_at) })
                : c.access_closed_at
                  ? t('candidates.closed_at', { date: formatDateTime(c.access_closed_at) })
                  : t('candidates.access_hint')}
            </p>
            {c.last_login_at && <p className="text-xs text-slate-400">{t('candidates.last_login', { date: formatDateTime(c.last_login_at) })}</p>}
          </div>
          {!closed && (
            <div className="flex items-center gap-2">
              <Select className="h-8 w-auto py-0 text-sm" value={days} onChange={(e) => setDays(e.target.value)} aria-label={t('candidates.days')}>
                {[1, 3, 7, 14, 30].map((d) => <option key={d} value={d}>{t('candidates.days_n', { count: d })}</option>)}
              </Select>
              <Button size="sm" loading={issue.isPending} disabled={!c.assessments.length} icon={<KeyRound className="size-4" />} onClick={giveAccess}>
                {c.access_active ? t('candidates.new_password') : t('candidates.give_access')}
              </Button>
              {c.access_active && <Button size="sm" variant="secondary" onClick={closeAccess}>{t('candidates.revoke')}</Button>}
            </div>
          )}
        </div>
      </Card>

      <section>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <h4 className="flex-1 text-sm font-semibold text-slate-800">{t('candidates.tests')}</h4>
          {!closed && available.length > 0 && (
            <>
              <Select className="h-8 w-auto max-w-56 py-0 text-sm" value={adding} onChange={(e) => setAdding(e.target.value)} aria-label={t('candidates.add_test')}>
                <option value="">{t('candidates.choose_test')}</option>
                {available.map((a) => <option key={a.id} value={a.id}>{a.title}</option>)}
              </Select>
              <Button size="sm" variant="secondary" disabled={!adding} icon={<Plus className="size-4" />} onClick={addTest}>{t('common.add')}</Button>
            </>
          )}
        </div>
        {c.assessments.length ? (
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {c.assessments.map((a) => (
              <li key={a.assessment_id} className="flex items-center gap-3 px-4 py-2.5 text-sm">
                <ClipboardCheck className="size-4 text-slate-400" />
                <span className="flex-1 text-slate-800">{a.title}</span>
                {a.last_status ? <Badge tone={a.last_status === 'graded' ? 'green' : a.last_status === 'pending_review' ? 'amber' : 'blue'}>{t(`tests.attempt_status.${a.last_status}`)}</Badge> : <Badge tone="gray">{t('tests.not_started')}</Badge>}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-500">{t('candidates.no_tests')}</p>
        )}
      </section>

      {c.attempts.length > 0 && (
        <section>
          <h4 className="mb-2 text-sm font-semibold text-slate-800">{t('candidates.results')}</h4>
          <div className="rounded-lg border border-slate-200"><AttemptsTable rows={c.attempts} onOpen={setReview} showTest /></div>
        </section>
      )}

      {creds && <CredentialsModal creds={creds} name={c.full_name} onClose={() => setCreds(null)} />}
      {hiring && <HireModal candidate={c} onClose={() => setHiring(false)} />}
      {editing && <CandidateForm candidate={c} onClose={() => setEditing(false)} />}
      {review && <ReviewModal attemptId={review} onClose={() => setReview(null)} />}
    </div>
  )
}

function CopyRow({ label, value }: { label: string; value: string }) {
  const { t } = useTranslation()
  const [copied, setCopied] = useState(false)
  return (
    <Field label={label}>
      <div className="flex items-center gap-2">
        <code className="flex-1 truncate rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-base text-slate-900 select-all">{value}</code>
        <Button
          variant="secondary"
          size="icon"
          aria-label={t('common.copy')}
          onClick={() => {
            void navigator.clipboard.writeText(value)
            setCopied(true)
            setTimeout(() => setCopied(false), 1500)
          }}
        >
          {copied ? <Check className="size-4 text-emerald-600" /> : <Copy className="size-4" />}
        </Button>
      </div>
    </Field>
  )
}

/** Login va parol faqat shu yerda, bir marta ko'rsatiladi. */
function CredentialsModal({ creds, name, onClose }: { creds: AccessCredentials; name: string; onClose: () => void }) {
  const { t } = useTranslation()
  const text = t('candidates.creds_text', { name, url: creds.url, login: creds.login, password: creds.password, date: formatDateTime(creds.expires_at) })
  return (
    <Modal
      open
      onClose={onClose}
      title={t('candidates.creds_title')}
      description={t('candidates.creds_hint')}
      footer={
        <>
          <Button
            variant="secondary"
            icon={<Copy className="size-4" />}
            onClick={() => {
              void navigator.clipboard.writeText(text)
              toast.success(t('candidates.copied'))
            }}
          >
            {t('candidates.copy_all')}
          </Button>
          <Button onClick={onClose}>{t('common.close')}</Button>
        </>
      }
    >
      <div className="space-y-3">
        <CopyRow label={t('candidates.exam_url')} value={creds.url} />
        <CopyRow label={t('candidates.login')} value={creds.login} />
        <CopyRow label={t('candidates.password')} value={creds.password} />
        <p className="text-sm text-slate-500">{t('candidates.until', { date: formatDateTime(creds.expires_at) })}</p>
      </div>
    </Modal>
  )
}
