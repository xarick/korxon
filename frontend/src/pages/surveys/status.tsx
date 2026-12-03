import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui'
import type { Survey } from '@/types/api'

export function SurveyStatusBadge({ s }: { s: Survey }) {
  const { t } = useTranslation()
  if (s.status === 'active' && !s.is_open) return <Badge tone="amber">{t('surveys.expired')}</Badge>
  const tone = { draft: 'gray', active: 'green', closed: 'amber' } as const
  return <Badge tone={tone[s.status]}>{t(`surveys.status.${s.status}`)}</Badge>
}
