import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useSaveAsset } from '@/api/resources'
import { Button, Field, Input, Modal, Select, Textarea } from '@/components/ui'
import { BranchSelect, DepartmentSelect, EmployeePicker } from '@/features/employees/selects'
import { errorMessage, fieldErrors } from '@/lib/api'
import type { AssetCategory, AssetDetail } from '@/types/api'

import { ASSET_CATEGORIES } from './meta'

type Values = Record<string, string>

const TEXT_FIELDS = ['name', 'inventory_number', 'brand', 'model', 'serial_number', 'location'] as const

/** Aktiv qo'shish yoki tahrirlash. Yangi aktivni darhol xodimga berish mumkin. */
export function AssetForm({ item, onClose, onSaved }: { item?: AssetDetail; onClose: () => void; onSaved: (a: AssetDetail) => void }) {
  const { t } = useTranslation()
  const save = useSaveAsset()
  const [values, setValues] = useState<Values>(() => ({
    name: item?.name ?? '',
    inventory_number: item?.inventory_number ?? '',
    category: item?.category ?? 'computer',
    brand: item?.brand ?? '',
    model: item?.model ?? '',
    serial_number: item?.serial_number ?? '',
    purchase_date: item?.purchase_date ?? '',
    purchase_price: item?.purchase_price ?? '',
    currency: item?.currency ?? 'UZS',
    warranty_until: item?.warranty_until ?? '',
    branch_id: item?.branch ? String(item.branch.id) : '',
    department_id: item?.department ? String(item.department.id) : '',
    location: item?.location ?? '',
    notes: item?.notes ?? '',
  }))
  const [holder, setHolder] = useState<number | null>(null)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const set = (name: string) => (e: { target: { value: string } }) => setValues((v) => ({ ...v, [name]: e.target.value }))

  const submit = async () => {
    const data: Record<string, unknown> = {
      ...values,
      category: values.category as AssetCategory,
      branch_id: values.branch_id ? Number(values.branch_id) : null,
      department_id: values.department_id ? Number(values.department_id) : null,
    }
    if (!item) data.holder_id = holder
    try {
      const saved = await save.mutateAsync({ id: item?.id, data })
      toast.success(t('common.saved'))
      onSaved(saved)
    } catch (e) {
      setErrors(fieldErrors(e))
      toast.error(errorMessage(e))
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={item ? t('assets.edit') : t('assets.add')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!values.name.trim()} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('assets.fields.name')} required error={errors.name} className="sm:col-span-2">
          <Input value={values.name} onChange={set('name')} maxLength={255} autoFocus placeholder={t('assets.name_placeholder')} />
        </Field>
        <Field label={t('assets.fields.category')} required>
          <Select value={values.category} onChange={set('category')}>
            {ASSET_CATEGORIES.map((c) => <option key={c} value={c}>{t(`assets.categories.${c}`)}</option>)}
          </Select>
        </Field>
        <Field label={t('assets.fields.inventory_number')} hint={item ? undefined : t('assets.number_hint')} error={errors.inventory_number}>
          <Input value={values.inventory_number} onChange={set('inventory_number')} maxLength={32} />
        </Field>
        {TEXT_FIELDS.slice(2, 5).map((name) => (
          <Field key={name} label={t(`assets.fields.${name}`)}>
            <Input value={values[name]} onChange={set(name)} maxLength={100} />
          </Field>
        ))}
        <Field label={t('assets.fields.purchase_date')}>
          <Input type="date" value={values.purchase_date} onChange={set('purchase_date')} />
        </Field>
        <div className="grid grid-cols-[1fr_6rem] gap-2">
          <Field label={t('assets.fields.purchase_price')} error={errors.purchase_price}>
            <Input type="number" min="0" step="0.01" value={values.purchase_price} onChange={set('purchase_price')} />
          </Field>
          <Field label={t('assets.fields.currency')}>
            <Select value={values.currency} onChange={set('currency')}>
              {['UZS', 'USD', 'EUR', 'RUB'].map((c) => <option key={c} value={c}>{c}</option>)}
            </Select>
          </Field>
        </div>
        <Field label={t('assets.fields.warranty_until')}>
          <Input type="date" value={values.warranty_until} onChange={set('warranty_until')} />
        </Field>
        <Field label={t('assets.fields.branch')}>
          <BranchSelect value={values.branch_id} onChange={set('branch_id')} />
        </Field>
        <Field label={t('assets.fields.department')}>
          <DepartmentSelect value={values.department_id} onChange={set('department_id')} />
        </Field>
        <Field label={t('assets.fields.location')}>
          <Input value={values.location} onChange={set('location')} maxLength={255} placeholder={t('assets.location_placeholder')} />
        </Field>
        {!item && (
          <Field label={t('assets.give_now')} className="sm:col-span-2">
            <EmployeePicker value={holder} onChange={(id) => setHolder(id)} placeholder={t('assets.give_now_placeholder')} />
          </Field>
        )}
        <Field label={t('assets.fields.notes')} className="sm:col-span-2">
          <Textarea rows={3} value={values.notes} onChange={set('notes')} maxLength={5000} />
        </Field>
      </div>
    </Modal>
  )
}
