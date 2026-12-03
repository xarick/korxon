import { Printer } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'

import { useAssetLabels, useOrganization } from '@/api/resources'
import { Button, ErrorState, PageLoader } from '@/components/ui'
import { errorMessage } from '@/lib/api'

/** Chop etish uchun QR yorliqlar (A4 varaqqa 3 ustun). Brauzerning «PDF sifatida saqlash»
 * orqali PDF ham olinadi. */
export default function AssetLabelsPage() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const ids = (params.get('ids') ?? '').split(',').map(Number).filter(Boolean).slice(0, 200)
  const { data, isLoading, error } = useAssetLabels(ids)
  const { data: org } = useOrganization()

  if (isLoading) return <PageLoader />
  if (error) return <ErrorState message={errorMessage(error)} />

  return (
    <div className="mx-auto max-w-[210mm] bg-white p-6 print:p-0">
      <div className="mb-6 flex items-center justify-between print:hidden">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">{t('assets.labels_title')}</h1>
          <p className="text-sm text-slate-500">{t('assets.labels_hint', { count: data?.length ?? 0 })}</p>
        </div>
        <Button icon={<Printer className="size-4" />} onClick={() => window.print()}>{t('assets.print')}</Button>
      </div>
      <div className="grid grid-cols-3 gap-3 print:gap-2">
        {data?.map((label) => (
          <div key={label.id} className="flex break-inside-avoid items-center gap-2 rounded-md border border-slate-300 p-2">
            <div className="size-24 shrink-0 [&>svg]:size-full" dangerouslySetInnerHTML={{ __html: label.svg }} />
            <div className="min-w-0 text-xs leading-tight">
              <div className="truncate font-semibold text-slate-500">{org?.short_name || org?.name_uz}</div>
              <div className="mt-1 font-mono text-sm font-bold text-slate-900">{label.inventory_number}</div>
              <div className="mt-1 line-clamp-3 text-slate-700">{label.name}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
