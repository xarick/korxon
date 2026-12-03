import { Search, X } from 'lucide-react'
import { forwardRef, useEffect, useMemo, useRef, useState, type SelectHTMLAttributes } from 'react'
import { useTranslation } from 'react-i18next'

import { useBranches, useDepartments, useEmployees, usePositions } from '@/api/resources'
import { Avatar, Input, Select, Spinner } from '@/components/ui'
import { ENUMS, type EnumName } from '@/lib/constants'
import { buildTree, flattenTree, localized } from '@/lib/utils'

type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & { placeholder?: string }

export const EnumSelect = forwardRef<HTMLSelectElement, SelectProps & { enumName: EnumName }>(function EnumSelect(
  { enumName, placeholder, ...props },
  ref,
) {
  const { t } = useTranslation()
  return (
    <Select ref={ref} {...props}>
      <option value="">{placeholder ?? t('common.not_selected')}</option>
      {ENUMS[enumName].map((value) => (
        <option key={value} value={value}>
          {t(`enums.${enumName}.${value}`)}
        </option>
      ))}
    </Select>
  )
})

/** Bo'limlar daraxt ko'rinishida (ichki bo'limlar surilgan). */
export const DepartmentSelect = forwardRef<HTMLSelectElement, SelectProps & { exclude?: number }>(
  function DepartmentSelect({ placeholder, exclude, ...props }, ref) {
    const { t } = useTranslation()
    const { data = [] } = useDepartments()
    const options = useMemo(() => flattenTree(buildTree(data)), [data])
    return (
      <Select ref={ref} {...props}>
        <option value="">{placeholder ?? t('common.not_selected')}</option>
        {options
          .filter((n) => n.item.id !== exclude)
          .map(({ item, depth }) => (
            <option key={item.id} value={item.id}>
              {'   '.repeat(depth)}
              {depth ? '└ ' : ''}
              {localized(item.name_uz, item.name_ru)}
            </option>
          ))}
      </Select>
    )
  },
)

export const PositionSelect = forwardRef<HTMLSelectElement, SelectProps>(function PositionSelect(
  { placeholder, ...props },
  ref,
) {
  const { t } = useTranslation()
  const { data = [] } = usePositions()
  return (
    <Select ref={ref} {...props}>
      <option value="">{placeholder ?? t('common.not_selected')}</option>
      {data.map((p) => (
        <option key={p.id} value={p.id}>
          {localized(p.title_uz, p.title_ru)}
        </option>
      ))}
    </Select>
  )
})

export const BranchSelect = forwardRef<HTMLSelectElement, SelectProps>(function BranchSelect(
  { placeholder, ...props },
  ref,
) {
  const { t } = useTranslation()
  const { data = [] } = useBranches()
  return (
    <Select ref={ref} {...props}>
      <option value="">{placeholder ?? t('common.not_selected')}</option>
      {data.map((b) => (
        <option key={b.id} value={b.id}>
          {localized(b.name_uz, b.name_ru)}
        </option>
      ))}
    </Select>
  )
})

interface PickerProps {
  value: number | null
  /** Tanlangan xodim nomi (sahifa ochilganda ko'rsatish uchun) */
  label?: string | null
  onChange: (id: number | null, name: string | null) => void
  excludeId?: number
  placeholder?: string
}

/** Xodimni qidirib tanlash (rahbar, bo'lim boshlig'i va h.k.). */
export function EmployeePicker({ value, label, onChange, excludeId, placeholder }: PickerProps) {
  const { t } = useTranslation()
  const [query, setQuery] = useState('')
  const [debounced, setDebounced] = useState('')
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(query), 250)
    return () => clearTimeout(timer)
  }, [query])

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const { data, isFetching } = useEmployees({ q: debounced, page_size: 8 }, open)
  const results = (data?.items ?? []).filter((e) => e.id !== excludeId)

  if (value && label) {
    return (
      <div className="flex h-10 items-center justify-between gap-2 rounded-lg border border-slate-300 bg-white px-3 text-sm shadow-sm">
        <span className="truncate">{label}</span>
        <button type="button" onClick={() => onChange(null, null)} className="text-slate-400 hover:text-slate-600" aria-label={t('common.reset')}>
          <X className="size-4" />
        </button>
      </div>
    )
  }

  return (
    <div ref={box} className="relative">
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
      <Input
        value={query}
        placeholder={placeholder ?? t('employees.manager_search')}
        className="pl-9"
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          setQuery(e.target.value)
          setOpen(true)
        }}
      />
      {open && (
        <div className="absolute z-20 mt-1 max-h-72 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
          {isFetching && !data ? (
            <div className="flex justify-center py-4">
              <Spinner />
            </div>
          ) : results.length === 0 ? (
            <p className="px-3 py-3 text-sm text-slate-500">{t('common.nothing_found')}</p>
          ) : (
            results.map((e) => (
              <button
                key={e.id}
                type="button"
                className="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-slate-50"
                onClick={() => {
                  onChange(e.id, e.full_name)
                  setQuery('')
                  setOpen(false)
                }}
              >
                <Avatar name={e.full_name} src={e.photo_url} size="sm" />
                <span className="min-w-0">
                  <span className="block truncate text-sm text-slate-900">{e.full_name}</span>
                  <span className="block truncate text-xs text-slate-500">
                    {e.position ? localized(e.position.title_uz, e.position.title_ru) : e.employee_number}
                  </span>
                </span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  )
}
