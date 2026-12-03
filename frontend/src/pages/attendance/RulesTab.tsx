import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useSaveWorkRules, useWorkRules } from '@/api/resources'
import { Button, Card, Checkbox, ErrorState, Field, Input, Select, Spinner, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import type { WorkRules } from '@/types/api'

/** Ish tartibi: ish haftasi va vaqti, kechikish chegarasi, belgilash cheklovlari, ta'til kunlari. */
export function RulesTab() {
  const { data, isLoading, error, refetch } = useWorkRules()
  if (isLoading) return <div className="flex justify-center py-16"><Spinner className="size-7" /></div>
  if (error || !data) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />
  return <RulesForm key={JSON.stringify(data)} initial={data} />
}

function RulesForm({ initial }: { initial: WorkRules }) {
  const { t } = useTranslation()
  const save = useSaveWorkRules()
  const [form, setForm] = useState<WorkRules>(initial)
  const [networks, setNetworks] = useState(initial.attendance_networks.join('\n'))

  const set = <K extends keyof WorkRules>(key: K, value: WorkRules[K]) => setForm({ ...form, [key]: value })
  const submit = async () => {
    try {
      await save.mutateAsync({
        ...form,
        work_start: form.work_start.slice(0, 5),
        work_end: form.work_end.slice(0, 5),
        attendance_networks: networks.split(/[\s,]+/).filter(Boolean),
      })
      toast.success(t('common.saved'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Card className="max-w-2xl space-y-5 p-5">
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label={t('attendance.rules.work_week')}>
          <Select value={form.work_week} onChange={(e) => set('work_week', e.target.value as WorkRules['work_week'])}>
            <option value="5/2">{t('attendance.rules.week_5')}</option>
            <option value="6/1">{t('attendance.rules.week_6')}</option>
          </Select>
        </Field>
        <Field label={t('attendance.rules.work_start')}>
          <Input type="time" value={form.work_start.slice(0, 5)} onChange={(e) => set('work_start', e.target.value)} />
        </Field>
        <Field label={t('attendance.rules.work_end')}>
          <Input type="time" value={form.work_end.slice(0, 5)} onChange={(e) => set('work_end', e.target.value)} />
        </Field>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('attendance.rules.grace')} hint={t('attendance.rules.grace_hint')}>
          <Input type="number" min={0} max={240} value={form.late_grace_minutes} onChange={(e) => set('late_grace_minutes', Number(e.target.value))} />
        </Field>
        <Field label={t('attendance.rules.vacation_days')} hint={t('attendance.rules.vacation_hint')}>
          <Input type="number" min={1} max={366} value={form.vacation_days_per_year} onChange={(e) => set('vacation_days_per_year', Number(e.target.value))} />
        </Field>
      </div>
      <Field label={t('attendance.rules.networks')} hint={t('attendance.rules.networks_hint')}>
        <Textarea rows={3} value={networks} placeholder="192.168.1.0/24" onChange={(e) => setNetworks(e.target.value)} />
      </Field>
      <Checkbox
        label={t('attendance.rules.telegram')}
        checked={form.attendance_telegram}
        onChange={(e) => set('attendance_telegram', e.target.checked)}
      />
      <div className="flex justify-end">
        <Button loading={save.isPending} onClick={submit}>{t('common.save')}</Button>
      </div>
    </Card>
  )
}
