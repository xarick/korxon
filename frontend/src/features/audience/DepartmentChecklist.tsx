import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useDepartments } from '@/api/resources'
import { Input } from '@/components/ui'
import { buildTree, flattenTree, localized } from '@/lib/utils'

/** Bo'limlarni daraxt ko'rinishida belgilash. */
export function DepartmentChecklist({ value, onChange }: { value: number[]; onChange: (ids: number[]) => void }) {
  const { t } = useTranslation()
  const { data: departments = [] } = useDepartments()
  const [filter, setFilter] = useState('')
  const tree = useMemo(() => flattenTree(buildTree(departments)), [departments])
  const shown = tree.filter(({ item }) => localized(item.name_uz, item.name_ru).toLowerCase().includes(filter.toLowerCase()))

  return (
    <div>
      {departments.length > 8 && <Input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder={t('common.search')} className="mb-2 h-9" />}
      <div className="max-h-44 space-y-0.5 overflow-y-auto rounded-md border border-slate-200 bg-white p-1.5">
        {shown.map(({ item, depth }) => (
          <label key={item.id} className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 text-sm hover:bg-slate-50" style={{ paddingLeft: 8 + depth * 16 }}>
            <input
              type="checkbox"
              className="size-4 rounded border-slate-300 text-brand-600"
              checked={value.includes(item.id)}
              onChange={() => onChange(value.includes(item.id) ? value.filter((x) => x !== item.id) : [...value, item.id])}
            />
            {localized(item.name_uz, item.name_ru)}
          </label>
        ))}
        {!shown.length && <p className="px-2 py-2 text-sm text-slate-400">{t('common.nothing_found')}</p>}
      </div>
    </div>
  )
}
