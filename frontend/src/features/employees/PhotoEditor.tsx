import { Camera, Trash2 } from 'lucide-react'
import { useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useSaveImage } from '@/api/resources'
import { Avatar, confirm, Spinner } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { IMAGE_TYPES, shrinkImage } from '@/lib/image'

/** Avatar ustida surat yuklash va o'chirish tugmalari. */
export function PhotoEditor({ employeeId, name, src }: { employeeId: number; name: string; src: string | null }) {
  const { t } = useTranslation()
  const input = useRef<HTMLInputElement>(null)
  const save = useSaveImage(`/employees/${employeeId}/photo`, [['employees'], ['dashboard'], ['users', 'directory'], ['me']])

  const upload = async (file: File) => {
    let photo: File
    try {
      photo = await shrinkImage(file, 512, true)
    } catch (e) {
      toast.error((e as Error).message)
      return
    }
    save.mutate(photo, { onSuccess: () => toast.success(t('common.saved')), onError: (e) => toast.error(errorMessage(e)) })
  }

  const remove = async () => {
    if (!(await confirm({ title: t('employees.photo_delete'), message: t('employees.photo_delete_confirm'), danger: true }))) return
    save.mutate(null, { onError: (e) => toast.error(errorMessage(e)) })
  }

  return (
    <div className="group relative size-20 shrink-0">
      <Avatar name={name} src={src} size="xl" />
      {save.isPending && (
        <span className="absolute inset-0 flex items-center justify-center rounded-full bg-white/70"><Spinner /></span>
      )}
      <button
        type="button"
        onClick={() => input.current?.click()}
        disabled={save.isPending}
        title={t('employees.photo_upload')}
        aria-label={t('employees.photo_upload')}
        className="absolute -right-1 -bottom-1 rounded-full border border-slate-200 bg-white p-1.5 text-slate-600 shadow-sm hover:text-brand-700"
      >
        <Camera className="size-4" />
      </button>
      {src && (
        <button
          type="button"
          onClick={remove}
          disabled={save.isPending}
          title={t('employees.photo_delete')}
          aria-label={t('employees.photo_delete')}
          className="absolute -bottom-1 -left-1 rounded-full border border-slate-200 bg-white p-1.5 text-slate-500 shadow-sm hover:text-red-600"
        >
          <Trash2 className="size-4" />
        </button>
      )}
      <input
        ref={input}
        type="file"
        accept={IMAGE_TYPES}
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (file) void upload(file)
        }}
      />
    </div>
  )
}
