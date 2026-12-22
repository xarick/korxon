import { LifeBuoy, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useDeleteHelpdeskCategory, useHelpdeskCategories, useSaveHelpdeskCategory } from '@/api/modules'
import { QueryState } from '@/components/content/QueryState'
import { Badge, Button, Card, Checkbox, confirm, Field, Input, Modal } from '@/components/ui'
import { DepartmentSelect } from '@/features/employees/selects'
import { attempt } from '@/lib/attempt'
import { deptName, localized } from '@/lib/utils'
import type { HelpdeskCategory } from '@/types/modules'

export function CategoriesTab() {
  const { t } = useTranslation()
  const query = useHelpdeskCategories(true)
  const remove = useDeleteHelpdeskCategory()
  const [editing, setEditing] = useState<{ item?: HelpdeskCategory } | null>(null)

  const onDelete = async (c: HelpdeskCategory) => {
    const name = localized(c.name_uz, c.name_ru)
    if (!(await confirm({ title: t('common.confirm_delete_title'), message: t('common.confirm_delete', { name }), confirmText: t('common.delete'), danger: true }))) return
    await attempt(() => remove.mutateAsync(c.id), t('common.deleted'))
  }

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Button icon={<Plus className="size-4" />} onClick={() => setEditing({})}>{t('helpdesk.add_category')}</Button>
        <p className="text-sm text-slate-500">{t('helpdesk.categories_hint')}</p>
      </div>
      <QueryState query={query} empty={!query.data?.length && t('helpdesk.categories_empty')} icon={<LifeBuoy className="size-6" />}>
        <Card>
          <ul className="divide-y divide-slate-100">
            {query.data?.map((c) => (
              <li key={c.id} className="flex items-center gap-3 px-5 py-3">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-slate-900">{localized(c.name_uz, c.name_ru)}</p>
                  <p className="text-xs text-slate-500">{[deptName(c.department) || t('helpdesk.no_department'), c.sla_hours && t('helpdesk.sla', { count: c.sla_hours })].filter(Boolean).join(' · ')}</p>
                </div>
                {!c.is_active && <Badge>{t('common.inactive')}</Badge>}
                <Button variant="ghost" size="icon" aria-label={t('common.edit')} onClick={() => setEditing({ item: c })}><Pencil className="size-4" /></Button>
                <Button variant="ghost" size="icon" className="hover:text-red-600" aria-label={t('common.delete')} onClick={() => onDelete(c)}><Trash2 className="size-4" /></Button>
              </li>
            ))}
          </ul>
        </Card>
      </QueryState>
      {editing && <Editor item={editing.item} onClose={() => setEditing(null)} />}
    </>
  )
}

function Editor({ item, onClose }: { item?: HelpdeskCategory; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useSaveHelpdeskCategory()
  const [uz, setUz] = useState(item?.name_uz ?? '')
  const [ru, setRu] = useState(item?.name_ru ?? '')
  const [department, setDepartment] = useState(String(item?.department?.id ?? ''))
  const [sla, setSla] = useState(String(item?.sla_hours ?? ''))
  const [active, setActive] = useState(item?.is_active ?? true)
  const submit = async () => {
    const data = { name_uz: uz, name_ru: ru || null, department_id: Number(department), sla_hours: Number(sla) || null, is_active: active }
    if (await attempt(() => save.mutateAsync({ id: item?.id, data }), t('common.saved'))) onClose()
  }
  return (
    <Modal
      open
      onClose={onClose}
      title={item ? t('helpdesk.edit_category') : t('helpdesk.add_category')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={save.isPending} disabled={!uz.trim() || !department} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label={t('common.name_uz')} required><Input value={uz} onChange={(e) => setUz(e.target.value)} maxLength={100} /></Field>
        <Field label={t('common.name_ru')}><Input value={ru} onChange={(e) => setRu(e.target.value)} maxLength={100} /></Field>
        <Field label={t('helpdesk.department')} hint={t('helpdesk.department_hint')} required><DepartmentSelect value={department} onChange={(e) => setDepartment(e.target.value)} /></Field>
        <Field label={t('helpdesk.sla_label')} hint={t('helpdesk.sla_hint')}><Input type="number" min={1} max={2000} value={sla} onChange={(e) => setSla(e.target.value)} /></Field>
        <Checkbox label={t('common.active')} checked={active} onChange={(e) => setActive(e.target.checked)} />
      </div>
    </Modal>
  )
}
