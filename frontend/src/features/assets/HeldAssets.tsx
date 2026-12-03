import { AlertTriangle, Package } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

import { useAssets, useMyAssets } from '@/api/resources'
import { Badge, Card, CardHeader } from '@/components/ui'
import { formatDate } from '@/lib/utils'
import type { Asset } from '@/types/api'

function AssetsCard({ title, assets, warning }: { title: string; assets: Asset[]; warning?: string }) {
  const { t } = useTranslation()
  return (
    <Card>
      <CardHeader title={<span className="flex items-center gap-2"><Package className="size-4 text-slate-500" />{title}</span>} />
      {warning && (
        <div className="mx-5 mt-4 flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
          {warning}
        </div>
      )}
      {assets.length ? (
        <ul className="divide-y divide-slate-100">
          {assets.map((a) => (
            <li key={a.id}>
              <Link to={`/assets/${a.id}`} className="flex items-center gap-3 px-5 py-3 text-sm hover:bg-slate-50">
                <span className="font-mono text-xs text-slate-500">{a.inventory_number}</span>
                <span className="min-w-0 flex-1 truncate font-medium text-slate-900">{a.name}</span>
                <Badge>{t(`assets.categories.${a.category}`)}</Badge>
                {a.assigned_at && <span className="hidden text-xs text-slate-500 sm:inline">{formatDate(a.assigned_at)}</span>}
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="px-5 py-4 text-sm text-slate-500">{t('assets.none_held')}</p>
      )}
    </Card>
  )
}

/** Profil sahifasi: menga berilgan jihozlar. */
export function MyAssetsCard() {
  const { t } = useTranslation()
  const { data = [] } = useMyAssets()
  if (!data.length) return null
  return <AssetsCard title={t('assets.my')} assets={data} />
}

/** Xodim kartasi (aktivlarni boshqaradiganlar uchun): unga biriktirilgan jihozlar.
 * Ishdan bo'shagan bo'lsa va jihozlar qaytarilmagan bo'lsa — ogohlantirish. */
export function EmployeeAssetsCard({ employeeId, dismissed }: { employeeId: number; dismissed: boolean }) {
  const { t } = useTranslation()
  const { data } = useAssets({ holder_id: employeeId })
  const items = data?.items ?? []
  if (!items.length && !dismissed) return null
  return (
    <AssetsCard
      title={t('assets.held')}
      assets={items}
      warning={dismissed && items.length ? t('assets.dismissed_warning', { count: items.length }) : undefined}
    />
  )
}
