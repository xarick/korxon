import { Building2 } from 'lucide-react'
import { useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useMeta } from '@/api/auth'
import { useSaveImage } from '@/api/resources'
import { Button, Card, CardHeader } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { IMAGE_TYPES, shrinkImage } from '@/lib/image'

export function LogoCard() {
  const { t } = useTranslation()
  const { data: meta } = useMeta()
  const input = useRef<HTMLInputElement>(null)
  // Faqat `meta` yangilanadi: tashkilot formasidagi saqlanmagan o'zgarishlar yo'qolmasin
  const save = useSaveImage('/organization/logo', [['meta']])
  const send = (file: File | null) =>
    save.mutate(file, { onSuccess: () => toast.success(t('common.saved')), onError: (e) => toast.error(errorMessage(e)) })

  const upload = async (file: File) => {
    try {
      send(await shrinkImage(file, 512))
    } catch (e) {
      toast.error((e as Error).message)
    }
  }

  return (
    <Card>
      <CardHeader title={t('organization.logo')} description={t('organization.logo_hint')} />
      <div className="flex flex-wrap items-center gap-4 px-5 py-5">
        {meta?.logo_url ? (
          <img src={meta.logo_url} alt="" className="size-16 rounded-lg border border-slate-200 object-contain" />
        ) : (
          <span className="flex size-16 items-center justify-center rounded-lg bg-slate-100 text-slate-400"><Building2 className="size-7" /></span>
        )}
        <Button variant="secondary" loading={save.isPending} onClick={() => input.current?.click()}>{t('common.upload')}</Button>
        {meta?.logo_url && <Button variant="ghost" className="text-red-600" disabled={save.isPending} onClick={() => send(null)}>{t('common.delete')}</Button>}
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
    </Card>
  )
}
