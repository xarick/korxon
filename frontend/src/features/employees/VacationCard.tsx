import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useEmployeeVacation, useSaveEmployeeVacation } from '@/api/resources'
import { Button, Card, CardHeader, Field, InfoItem, Input, Modal, Select } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import type { EmployeeVacation } from '@/types/api'

/** HR uchun: xodimning ta'til hisobi va uni tuzatish. */
export function VacationCard({ employeeId }: { employeeId: number }) {
  const { t } = useTranslation()
  const thisYear = new Date().getFullYear()
  const [year, setYear] = useState(thisYear)
  const [editing, setEditing] = useState(false)
  const { data } = useEmployeeVacation(employeeId, year)
  if (!data) return null
  const days = (count: number) => t('requests.days_count', { count })

  return (
    <Card>
      <CardHeader
        title={t('requests.vacation_account')}
        actions={
          <>
            <Select className="h-8 w-auto py-0" value={year} onChange={(e) => setYear(Number(e.target.value))} aria-label={t('requests.year')}>
              {[thisYear - 1, thisYear, thisYear + 1].map((y) => <option key={y} value={y}>{y}</option>)}
            </Select>
            <Button size="sm" variant="secondary" disabled={data.year !== year} onClick={() => setEditing(true)}>{t('common.edit')}</Button>
          </>
        }
      />
      <dl className="grid grid-cols-2 gap-4 px-5 py-4 sm:grid-cols-3">
        <InfoItem label={t('requests.vacation_norm')} value={days(data.base)} />
        <InfoItem label={t('requests.carried')} value={days(data.carried)} />
        <InfoItem label={t('requests.balance.used')} value={days(data.used)} />
        <InfoItem label={t('requests.balance.pending')} value={days(data.pending)} />
        <InfoItem label={t('requests.balance.remaining')} value={<b className="font-semibold">{days(data.remaining)}</b>} />
        {data.note && <InfoItem label={t('requests.reason')} value={data.note} />}
      </dl>
      {editing && <VacationForm employeeId={employeeId} data={data} onClose={() => setEditing(false)} />}
    </Card>
  )
}

function VacationForm({ employeeId, data, onClose }: { employeeId: number; data: EmployeeVacation; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveEmployeeVacation(employeeId)
  const [norm, setNorm] = useState(data.vacation_days ? String(data.vacation_days) : '')
  const [carried, setCarried] = useState(String(data.carried))
  const [note, setNote] = useState(data.note ?? '')

  const submit = async () => {
    try {
      await save.mutateAsync({ year: data.year, vacation_days: norm ? Number(norm) : null, carried: Number(carried) || 0, note: note.trim() || null })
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
      title={`${t('requests.vacation_account')} · ${data.year}`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('requests.vacation_norm')} hint={t('requests.vacation_norm_hint', { count: data.default_days })}>
          <Input type="number" min={1} max={366} value={norm} placeholder={String(data.default_days)} onChange={(e) => setNorm(e.target.value)} />
        </Field>
        <Field label={t('requests.carried')} hint={t('requests.carried_hint', { year: data.year - 1, count: data.previous_remaining })}>
          <div className="flex gap-2">
            <Input type="number" min={-366} max={366} value={carried} onChange={(e) => setCarried(e.target.value)} />
            {data.previous_remaining > 0 && (
              <Button variant="secondary" onClick={() => setCarried(String(data.previous_remaining))}>{t('requests.carry_over')}</Button>
            )}
          </div>
        </Field>
        <Field label={t('requests.reason')}><Input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} /></Field>
      </div>
    </Modal>
  )
}
