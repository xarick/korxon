import { ArrowRight, CornerDownLeft, Search } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type ComponentType } from 'react'
import { createPortal } from 'react-dom'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'

import { useEmployees } from '@/api/resources'
import { Avatar, Spinner } from '@/components/ui'
import { cn, positionTitle } from '@/lib/utils'
import { useCan } from '@/stores/auth'

import { useNav, usePalette } from './nav'

interface Item {
  key: string
  label: string
  hint?: string
  icon?: ComponentType<{ className?: string }>
  avatar?: { name: string; src: string | null }
  to: string
}

/** Ctrl+K: bo'limlarga tez o'tish va xodimni qidirish. */
export function CommandPalette() {
  const { t } = useTranslation()
  const open = usePalette((s) => s.open)
  const navigate = useNavigate()
  const can = useCan()
  const groups = useNav()
  const [query, setQuery] = useState('')
  const [debounced, setDebounced] = useState('')
  const [active, setActive] = useState(0)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        usePalette.setState((s) => ({ open: !s.open }))
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(query.trim()), 200)
    return () => clearTimeout(timer)
  }, [query])

  const { data: people, isFetching } = useEmployees({ q: debounced, page_size: 6 }, open && debounced.length >= 2)

  const items = useMemo<Item[]>(() => {
    const q = query.trim().toLowerCase()
    const pages = groups
      .flatMap((g) => g.items)
      .filter((i) => !i.perm || can(i.perm))
      .filter((i) => !q || i.label.toLowerCase().includes(q))
      .map((i) => ({ key: `page:${i.to}`, label: i.label, icon: i.icon, to: i.to, hint: t('palette.page') }))
    const employees =
      debounced.length >= 2
        ? (people?.items ?? []).map((e) => ({
            key: `emp:${e.id}`,
            label: e.full_name,
            hint: positionTitle(e.position) || e.employee_number || '',
            avatar: { name: e.full_name, src: e.photo_url },
            to: `/employees/${e.id}`,
          }))
        : []
    return [...pages, ...employees]
  }, [groups, can, query, debounced, people, t])

  if (!open) return null

  const close = () => {
    usePalette.setState({ open: false })
    setQuery('')
  }
  const go = (item: Item | undefined) => {
    if (!item) return
    close()
    navigate(item.to)
  }

  return createPortal(
    <div className="fixed inset-0 z-[60] flex items-start justify-center p-4 pt-[12vh]" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-slate-900/40 backdrop-blur-[1px]" onClick={close} />
      <div className="relative w-full max-w-xl overflow-hidden rounded-2xl bg-white shadow-2xl ring-1 ring-slate-200">
        <div className="flex items-center gap-3 border-b border-slate-100 px-4">
          <Search className="size-5 text-slate-400" />
          <input
            ref={input}
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setActive(0)
            }}
            onKeyDown={(e) => {
              if (e.key === 'Escape') close()
              if (e.key === 'ArrowDown') {
                e.preventDefault()
                setActive((i) => Math.min(i + 1, items.length - 1))
              }
              if (e.key === 'ArrowUp') {
                e.preventDefault()
                setActive((i) => Math.max(i - 1, 0))
              }
              if (e.key === 'Enter') go(items[active])
            }}
            placeholder={t('palette.placeholder')}
            className="h-14 flex-1 bg-transparent text-base text-slate-900 outline-none placeholder:text-slate-400"
          />
          {isFetching && <Spinner className="size-4" />}
        </div>
        <ul className="max-h-[50vh] overflow-y-auto p-2">
          {items.map((item, index) => {
            const Icon = item.icon ?? ArrowRight
            return (
              <li key={item.key}>
                <button
                  type="button"
                  onMouseEnter={() => setActive(index)}
                  onClick={() => go(item)}
                  className={cn(
                    'flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left',
                    index === active ? 'bg-brand-50 text-brand-800' : 'text-slate-700',
                  )}
                >
                  {item.avatar ? (
                    <Avatar name={item.avatar.name} src={item.avatar.src} size="sm" />
                  ) : (
                    <span className="flex size-8 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
                      <Icon className="size-4" />
                    </span>
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium">{item.label}</span>
                    {item.hint && <span className="block truncate text-xs text-slate-500">{item.hint}</span>}
                  </span>
                  {index === active && <CornerDownLeft className="size-4 text-slate-400" />}
                </button>
              </li>
            )
          })}
          {!items.length && <li className="px-3 py-8 text-center text-sm text-slate-500">{t('common.nothing_found')}</li>}
        </ul>
        <p className="border-t border-slate-100 px-4 py-2 text-xs text-slate-400">{t('palette.hint')}</p>
      </div>
    </div>,
    document.body,
  )
}
