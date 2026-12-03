import { Pencil, Trash2 } from 'lucide-react'
import type { UseMutationResult } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { Button, confirm } from '@/components/ui'
import { errorMessage } from '@/lib/api'

/** Tahrirlash va o'chirish tugmalari (o'chirishdan oldin tasdiq so'raladi). */
export function RowActions({
  name,
  onEdit,
  remove,
  id,
}: {
  name: string
  onEdit: () => void
  remove: UseMutationResult<void, Error, number>
  id: number
}) {
  const { t } = useTranslation()
  const onDelete = async () => {
    const ok = await confirm({
      title: t('common.confirm_delete_title'),
      message: t('common.confirm_delete', { name }),
      confirmText: t('common.delete'),
      danger: true,
    })
    if (!ok) return
    try {
      await remove.mutateAsync(id)
      toast.success(t('common.deleted'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  return (
    <div className="flex justify-end gap-1">
      <Button variant="ghost" size="icon" onClick={onEdit} aria-label={t('common.edit')}>
        <Pencil className="size-4" />
      </Button>
      <Button variant="ghost" size="icon" className="text-red-600 hover:bg-red-50" onClick={onDelete} aria-label={t('common.delete')}>
        <Trash2 className="size-4" />
      </Button>
    </div>
  )
}
