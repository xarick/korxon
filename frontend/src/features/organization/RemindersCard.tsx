import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useReminderSettings, useSaveReminderSettings } from '@/api/resources'
import { Card, CardHeader, Checkbox, Field, Select } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import type { ReminderSettings } from '@/types/api'

/** Kunlik avtomatik eslatmalar: yoqish va soati. Darhol saqlanadi. */
export function RemindersCard() {
  const { t } = useTranslation()
  const { data } = useReminderSettings()
  const save = useSaveReminderSettings()
  if (!data) return null
  const change = (patch: Partial<ReminderSettings>) =>
    save.mutate({ ...data, ...patch }, { onSuccess: () => toast.success(t('common.saved')), onError: (e) => toast.error(errorMessage(e)) })

  return (
    <Card>
      <CardHeader title={t('organization.reminders')} description={t('organization.reminders_hint')} />
      <div className="space-y-4 px-5 py-5">
        <Checkbox label={t('organization.reminders_on')} checked={data.enabled} disabled={save.isPending} onChange={(e) => change({ enabled: e.target.checked })} />
        {data.enabled && (
          <Field label={t('organization.reminders_hour')}>
            <Select className="w-32" value={data.hour} disabled={save.isPending} onChange={(e) => change({ hour: Number(e.target.value) })}>
              {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{String(h).padStart(2, '0')}:00</option>)}
            </Select>
          </Field>
        )}
      </div>
    </Card>
  )
}
