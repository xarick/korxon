import { X } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Avatar } from '@/components/ui'
import type { UserMini } from '@/types/api'

import { UserPicker } from './UserPicker'

/** Bir nechta foydalanuvchini tanlash (chiplar ko'rinishida). */
export function MultiUserPicker({ value, onChange, placeholder }: { value: UserMini[]; onChange: (users: UserMini[]) => void; placeholder?: string }) {
  const { t } = useTranslation()
  return (
    <div className="space-y-2">
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5">
          {value.map((u) => (
            <li key={u.id} className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 py-0.5 pr-1 pl-0.5 text-sm text-slate-700">
              <Avatar name={u.full_name} size="sm" />
              <span className="max-w-48 truncate">{u.full_name}</span>
              <button
                type="button"
                onClick={() => onChange(value.filter((x) => x.id !== u.id))}
                className="rounded-full p-0.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700"
                aria-label={t('common.delete')}
              >
                <X className="size-3.5" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <UserPicker
        value={null}
        placeholder={placeholder}
        onChange={(id, name) => {
          if (id && name && !value.some((u) => u.id === id)) onChange([...value, { id, full_name: name }])
        }}
      />
    </div>
  )
}
