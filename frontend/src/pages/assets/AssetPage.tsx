import { ArrowLeft, ArrowRightLeft, Pencil, Printer, RefreshCcw, Trash2, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'

import { useAsset, useAssetLabels, useAssetStatus, useAssignAsset, useDeleteAsset } from '@/api/resources'
import { Badge, Button, Card, CardHeader, confirm, ErrorState, Field, InfoItem, Modal, PageHeader, PageLoader, Select, Textarea } from '@/components/ui'
import { EmployeePicker } from '@/features/employees/selects'
import { errorMessage } from '@/lib/api'
import { deptName, formatDate, formatDateTime, formatMoney, localized } from '@/lib/utils'
import type { AssetDetail, AssetStatus } from '@/types/api'

import { AssetForm } from './AssetForm'
import { ASSET_STATUS_TONE, TRANSITIONS } from './meta'

/** Aktiv kartasi. QR kod shu sahifaga olib keladi: istalgan xodim ko'ra oladi,
 * narx, izoh va amallar — faqat aktivlarni boshqaradiganlarga. */
export default function AssetPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const id = Number(useParams().id)
  const { data: a, isLoading, error, refetch } = useAsset(id)
  const [editing, setEditing] = useState(false)
  const [action, setAction] = useState<'assign' | 'status' | null>(null)
  const remove = useDeleteAsset()

  if (isLoading) return <PageLoader />
  if (error || !a) return <ErrorState message={errorMessage(error)} onRetry={() => refetch()} />

  const del = async () => {
    if (!(await confirm({ title: t('assets.delete'), message: t('common.confirm_delete'), danger: true }))) return
    try {
      await remove.mutateAsync(a.id)
      toast.success(t('common.deleted'))
      navigate('/assets')
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const canAssign = a.status === 'in_stock' || a.status === 'in_use'
  return (
    <>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            {a.can_manage && (
              <Link to="/assets" className="text-slate-400 hover:text-slate-600" aria-label={t('common.back')}><ArrowLeft className="size-5" /></Link>
            )}
            {a.name}
            <Badge tone={ASSET_STATUS_TONE[a.status]}>{t(`assets.statuses.${a.status}`)}</Badge>
          </span>
        }
        description={`${a.inventory_number} · ${t(`assets.categories.${a.category}`)}`}
        actions={
          a.can_manage && (
            <>
              {canAssign && (
                <Button icon={a.holder ? <ArrowRightLeft className="size-4" /> : <UserPlus className="size-4" />} onClick={() => setAction('assign')}>
                  {a.holder ? t('assets.transfer') : t('assets.assign')}
                </Button>
              )}
              {TRANSITIONS[a.status].length > 0 && (
                <Button variant="secondary" icon={<RefreshCcw className="size-4" />} onClick={() => setAction('status')}>{t('assets.change_status')}</Button>
              )}
              <Button variant="secondary" icon={<Pencil className="size-4" />} onClick={() => setEditing(true)}>{t('common.edit')}</Button>
              <Button variant="ghost" className="text-red-600" icon={<Trash2 className="size-4" />} onClick={del} aria-label={t('assets.delete')} />
            </>
          )
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title={t('assets.details')} />
            <dl className="grid gap-x-6 gap-y-4 px-5 py-4 sm:grid-cols-2 xl:grid-cols-3">
              <InfoItem label={t('assets.holder')} value={a.holder ? <Link to={`/employees/${a.holder.id}`} className="text-brand-700 hover:underline">{a.holder.full_name}</Link> : '—'} />
              <InfoItem label={t('assets.assigned_at')} value={formatDate(a.assigned_at)} />
              <InfoItem label={t('assets.fields.location')} value={a.location} />
              <InfoItem label={t('assets.fields.brand')} value={[a.brand, a.model].filter(Boolean).join(' ')} />
              <InfoItem label={t('assets.fields.serial_number')} value={a.serial_number} />
              <InfoItem label={t('assets.fields.purchase_date')} value={formatDate(a.purchase_date)} />
              {a.can_manage && <InfoItem label={t('assets.fields.purchase_price')} value={formatMoney(a.purchase_price, a.currency)} />}
              <InfoItem label={t('assets.fields.warranty_until')} value={formatDate(a.warranty_until)} />
              <InfoItem label={t('assets.fields.branch')} value={a.branch ? localized(a.branch.name_uz, a.branch.name_ru) : null} />
              <InfoItem label={t('assets.fields.department')} value={a.department ? deptName(a.department) : null} />
              {a.notes && (
                <div className="sm:col-span-2 xl:col-span-3">
                  <InfoItem label={t('assets.fields.notes')} value={<span className="whitespace-pre-line">{a.notes}</span>} />
                </div>
              )}
            </dl>
          </Card>

          {a.events.length > 0 && (
            <Card>
              <CardHeader title={t('assets.history')} />
              <ol className="divide-y divide-slate-100">
                {a.events.map((e) => (
                  <li key={e.id} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-5 py-3 text-sm">
                    <span className="font-medium text-slate-900">{t(`assets.events.${e.kind}`)}</span>
                    {e.employee && <Link to={`/employees/${e.employee.id}`} className="text-brand-700 hover:underline">{e.employee.full_name}</Link>}
                    {e.note && <span className="text-slate-600">— {e.note}</span>}
                    <span className="ml-auto text-xs text-slate-500">{formatDateTime(e.created_at)}{e.actor ? ` · ${e.actor.full_name}` : ''}</span>
                  </li>
                ))}
              </ol>
            </Card>
          )}
        </div>

        {a.can_manage && <QrCard id={a.id} />}
      </div>

      {editing && <AssetForm item={a} onClose={() => setEditing(false)} onSaved={() => setEditing(false)} />}
      {action === 'assign' && <AssignModal asset={a} onClose={() => setAction(null)} />}
      {action === 'status' && <StatusModal asset={a} onClose={() => setAction(null)} />}
    </>
  )
}

function QrCard({ id }: { id: number }) {
  const { t } = useTranslation()
  const { data } = useAssetLabels([id])
  const label = data?.[0]
  return (
    <Card className="h-fit">
      <CardHeader title={t('assets.qr')} />
      <div className="flex flex-col items-center gap-3 p-5">
        {/* SVG server tomonida yaratiladi (segno) — ichida faqat QR chiziqlari bor */}
        {label && <div className="size-44 [&>svg]:size-full" dangerouslySetInnerHTML={{ __html: label.svg }} />}
        <p className="text-center text-xs text-slate-500">{t('assets.qr_hint')}</p>
        <Button variant="secondary" icon={<Printer className="size-4" />} onClick={() => window.open(`/assets/labels?ids=${id}`, '_blank')}>
          {t('assets.print_label')}
        </Button>
      </div>
    </Card>
  )
}

function AssignModal({ asset, onClose }: { asset: AssetDetail; onClose: () => void }) {
  const { t } = useTranslation()
  const assign = useAssignAsset(asset.id)
  const [employee, setEmployee] = useState<number | null>(null)
  const [note, setNote] = useState('')
  const submit = async () => {
    if (!employee) return
    try {
      await assign.mutateAsync({ employee_id: employee, note: note.trim() || null })
      toast.success(t('assets.assigned_toast'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={asset.holder ? t('assets.transfer') : t('assets.assign')}
      description={asset.holder ? t('assets.transfer_hint', { name: asset.holder.full_name }) : undefined}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={assign.isPending} disabled={!employee} onClick={submit}>{t('assets.assign')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('assets.employee')} required>
          <EmployeePicker value={employee} onChange={(id) => setEmployee(id)} excludeId={asset.holder?.id} />
        </Field>
        <Field label={t('assets.note')}>
          <Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
        </Field>
      </div>
    </Modal>
  )
}

function StatusModal({ asset, onClose }: { asset: AssetDetail; onClose: () => void }) {
  const { t } = useTranslation()
  const change = useAssetStatus(asset.id)
  const options = TRANSITIONS[asset.status]
  const [status, setStatus] = useState<AssetStatus>(options[0])
  const [note, setNote] = useState('')
  const submit = async () => {
    try {
      await change.mutateAsync({ status, note: note.trim() || null })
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
      title={t('assets.change_status')}
      description={asset.holder ? t('assets.status_hint', { name: asset.holder.full_name }) : undefined}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button variant={status === 'written_off' || status === 'lost' ? 'danger' : 'primary'} loading={change.isPending} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('common.status')}>
          <Select value={status} onChange={(e) => setStatus(e.target.value as AssetStatus)}>
            {options.map((s) => <option key={s} value={s}>{t(`assets.status_actions.${s}`)}</option>)}
          </Select>
        </Field>
        <Field label={t('assets.note')}>
          <Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
        </Field>
      </div>
    </Modal>
  )
}
