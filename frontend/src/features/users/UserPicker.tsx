import { Search, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { useUserDirectory } from '@/api/resources'
import { Avatar, Input, Spinner } from '@/components/ui'
import { localized } from '@/lib/utils'

interface UserPickerProps {
  value: number | null
  /** Tanlangan foydalanuvchi ismi (oyna ochilganda ko'rsatish uchun) */
  label?: string | null
  onChange: (id: number | null, name: string | null) => void
  placeholder?: string
  disabled?: boolean
}

/** Faol foydalanuvchini qidirib tanlash (vazifa ijrochisi, tasdiqlovchi va h.k.). */
export function UserPicker({ value, label, onChange, placeholder, disabled }: UserPickerProps) {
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

  const { data, isFetching } = useUserDirectory(debounced, open)

  if (value && label) {
    return (
      <div className="flex h-10 items-center justify-between gap-2 rounded-lg border border-slate-300 bg-white px-3 text-sm shadow-sm">
        <span className="flex min-w-0 items-center gap-2">
          <Avatar name={label} size="sm" />
          <span className="truncate">{label}</span>
        </span>
        {!disabled && (
          <button type="button" onClick={() => onChange(null, null)} className="text-slate-400 hover:text-slate-600" aria-label={t('common.reset')}>
            <X className="size-4" />
          </button>
        )}
      </div>
    )
  }

  return (
    <div ref={box} className="relative">
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
      <Input
        value={query}
        disabled={disabled}
        placeholder={placeholder ?? t('common.search')}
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
          ) : !data?.length ? (
            <p className="px-3 py-3 text-sm text-slate-500">{t('common.nothing_found')}</p>
          ) : (
            data.map((u) => (
              <button
                key={u.id}
                type="button"
                className="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-slate-50"
                onClick={() => {
                  onChange(u.id, u.full_name)
                  setQuery('')
                  setOpen(false)
                }}
              >
                <Avatar name={u.full_name} src={u.photo_url} size="sm" />
                <span className="min-w-0">
                  <span className="block truncate text-sm text-slate-900">{u.full_name}</span>
                  <span className="block truncate text-xs text-slate-500">
                    {[localized(u.position_uz, u.position_ru), localized(u.department_uz, u.department_ru)]
                      .filter(Boolean)
                      .join(' · ')}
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
