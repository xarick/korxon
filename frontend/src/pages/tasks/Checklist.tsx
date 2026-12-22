import { Plus, X } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useAddChecklistItem, useDeleteChecklistItem, useSaveChecklistItem } from '@/api/resources'
import { Button, Input } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { TaskDetail } from '@/types/api'

interface Row {
  key: number
  text: string
  done: boolean
}

/** Qadamlar ro'yxati. Yangi vazifada (hali saqlanmagan) — oddiy matnlar, mavjudida darhol saqlanadi. */
export function Checklist({ rows, editable, onToggle, onRemove, onAdd, busy }: {
  rows: Row[]
  editable: boolean
  onToggle?: (row: Row) => void
  onRemove: (row: Row) => void
  onAdd: (text: string) => Promise<boolean>
  busy?: boolean
}) {
  const { t } = useTranslation()
  const [text, setText] = useState('')
  const done = rows.filter((r) => r.done).length
  const add = async () => {
    const value = text.trim()
    if (value && (await onAdd(value))) setText('')
  }
  if (!rows.length && !editable) return null

  return (
    <section className="border-t border-slate-100 pt-4">
      <h4 className="mb-2 text-sm font-semibold text-slate-900">
        {t('tasks.checklist')} {rows.length > 0 && <span className="font-normal text-slate-400">{done}/{rows.length}</span>}
      </h4>
      <ul className="space-y-1">
        {rows.map((row) => (
          <li key={row.key} className="group flex items-start gap-2 rounded px-1 py-1 hover:bg-slate-50">
            <label className="flex min-w-0 flex-1 cursor-pointer items-start gap-2 text-sm">
              <input
                type="checkbox"
                className="mt-0.5 size-4 rounded border-slate-300 text-brand-600"
                checked={row.done}
                disabled={!editable || !onToggle || busy}
                onChange={() => onToggle?.(row)}
              />
              <span className={cn('min-w-0 break-words text-slate-800', row.done && 'text-slate-400 line-through')}>{row.text}</span>
            </label>
            {editable && (
              <button type="button" onClick={() => onRemove(row)} aria-label={t('common.delete')} className="rounded p-0.5 text-slate-300 hover:text-red-600">
                <X className="size-4" />
              </button>
            )}
          </li>
        ))}
      </ul>
      {editable && (
        <div className="mt-2 flex gap-2">
          <Input
            value={text}
            maxLength={500}
            placeholder={t('tasks.checklist_add')}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                void add()
              }
            }}
          />
          <Button variant="secondary" size="icon" className="h-10 w-10" disabled={!text.trim() || busy} onClick={add} aria-label={t('common.add')}>
            <Plus className="size-4" />
          </Button>
        </div>
      )}
    </section>
  )
}

export function TaskChecklist({ task }: { task: TaskDetail }) {
  const add = useAddChecklistItem(task.id)
  const save = useSaveChecklistItem(task.id)
  const remove = useDeleteChecklistItem(task.id)
  const fail = (e: unknown) => toast.error(errorMessage(e))
  return (
    <Checklist
      rows={task.checklist.map((i) => ({ key: i.id, text: i.text, done: i.is_done }))}
      editable={task.can_edit || task.can_move}
      busy={add.isPending || save.isPending || remove.isPending}
      onToggle={(row) => save.mutate({ id: row.key, is_done: !row.done }, { onError: fail })}
      onRemove={(row) => remove.mutate(row.key, { onError: fail })}
      onAdd={async (text) => {
        try {
          await add.mutateAsync(text)
          return true
        } catch (e) {
          fail(e)
          return false
        }
      }}
    />
  )
}
