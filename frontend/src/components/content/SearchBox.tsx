import { Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Input } from '@/components/ui'
import { cn } from '@/lib/utils'

/** Qidiruv maydoni: yozish to'xtagach (300 ms) `onChange` chaqiriladi. */
export function SearchBox({ onChange, placeholder, className }: { onChange: (q: string) => void; placeholder?: string; className?: string }) {
  const { t } = useTranslation()
  const [value, setValue] = useState('')
  const callback = useRef(onChange)
  const first = useRef(true)
  useEffect(() => {
    callback.current = onChange
  })
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    const timer = setTimeout(() => callback.current(value.trim()), 300)
    return () => clearTimeout(timer)
  }, [value])
  return (
    <div className={cn('relative', className)}>
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
      <Input value={value} onChange={(e) => setValue(e.target.value)} placeholder={placeholder ?? t('common.search')} className="pl-9" />
    </div>
  )
}
