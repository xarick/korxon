import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useCreateRequest, useDayCount, useVacationBalance } from '@/api/resources'
import { Button, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatDayMonth, localized } from '@/lib/utils'
import type { RequestType } from '@/types/api'

import { DATE_TYPES, daysBetween, MONEY_TYPES, REQUEST_TYPES } from './meta'

/** Yangi ariza: turiga qarab sanalar yoki summa so'raladi. */
export function RequestForm({ onClose, onCreated }: { onClose: () => void; onCreated: (id: number) => void }) {
  const { t } = useTranslation()
  const create = useCreateRequest()
  const [type, setType] = useState<RequestType>('vacation')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [amount, setAmount] = useState('')
  const [currency, setCurrency] = useState('UZS')
  const [reason, setReason] = useState('')
  const year = start ? Number(start.slice(0, 4)) : new Date().getFullYear()
  const { data: balance } = useVacationBalance(year)

  const dated = DATE_TYPES.has(type)
  const money = MONEY_TYPES.has(type)
  const calendarDays = dated && start && end && end >= start ? daysBetween(start, end) : 0
  // Ta'til kunlariga bayramlar kirmaydi — server ish kalendari bo'yicha hisoblaydi
  const leave = type === 'vacation' || type === 'unpaid_leave'
  const { data: count } = useDayCount(start, end, leave && calendarDays > 0 && calendarDays <= 366)
  const days = leave && calendarDays > 0 && count ? count.leave_days : calendarDays
  const valid = dated ? days > 0 : money ? Number(amount) > 0 : type !== 'other' || reason.trim().length > 0

  const submit = async () => {
    try {
      const created = await create.mutateAsync({
        type,
        start_date: dated ? start : null,
        end_date: dated ? end : null,
        amount: money ? amount : null,
        currency,
        reason,
      })
      toast.success(t('requests.sent'))
      onCreated(created.id)
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t('requests.new')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={create.isPending} disabled={!valid} onClick={submit}>{t('requests.send')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('requests.type')} required>
          <Select value={type} onChange={(e) => setType(e.target.value as RequestType)} autoFocus>
            {REQUEST_TYPES.map((value) => (
              <option key={value} value={value}>{t(`requests.types.${value}`)}</option>
            ))}
          </Select>
        </Field>

        {dated && (
          <>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t('requests.start_date')} required>
                <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} />
              </Field>
              <Field label={t('requests.end_date')} required>
                <Input type="date" value={end} min={start || undefined} onChange={(e) => setEnd(e.target.value)} />
              </Field>
            </div>
            <p className="text-sm text-slate-600">
              {days > 0 && <span className="font-medium text-slate-900">{t('requests.days_count', { count: days })}. </span>}
              {leave && count && count.holidays.length > 0 && calendarDays > 0 && (
                <span className="block text-xs text-slate-500">
                  {t('requests.holidays_excluded', {
                    list: count.holidays.map((h) => `${formatDayMonth(h.date)} — ${localized(h.name_uz, h.name_ru)}`).join('; '),
                  })}
                </span>
              )}
              {type === 'vacation' && balance && (
                <span className={days > balance.remaining ? 'text-red-600' : undefined}>
                  {t('requests.balance_hint', { year: balance.year, remaining: balance.remaining, entitled: balance.entitled })}
                </span>
              )}
            </p>
          </>
        )}

        {money && (
          <div className="grid gap-4 sm:grid-cols-[1fr_8rem]">
            <Field label={t('requests.amount')} required>
              <Input type="number" min="0" step="0.01" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} />
            </Field>
            <Field label={t('requests.currency')}>
              <Select value={currency} onChange={(e) => setCurrency(e.target.value)}>
                {['UZS', 'USD', 'EUR', 'RUB'].map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            </Field>
          </div>
        )}

        <Field label={type === 'other' ? t('requests.content') : t('requests.reason')} required={type === 'other'}>
          <Textarea rows={4} value={reason} maxLength={5000} onChange={(e) => setReason(e.target.value)} placeholder={t(`requests.reason_placeholder.${money ? 'money' : 'default'}`)} />
        </Field>
        <p className="text-xs text-slate-500">{t(money ? 'requests.route_finance' : 'requests.route_hr')}</p>
      </div>
    </Modal>
  )
}
