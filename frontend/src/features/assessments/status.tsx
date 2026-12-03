import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui'
import type { AssessmentStatus, AttemptStatus } from '@/types/api'

const ATTEMPT_TONE = { in_progress: 'blue', pending_review: 'amber', graded: 'green' } as const
const ASSESSMENT_TONE = { draft: 'gray', published: 'green', archived: 'amber' } as const

export function AttemptStatusBadge({ status }: { status: AttemptStatus }) {
  const { t } = useTranslation()
  return <Badge tone={ATTEMPT_TONE[status]}>{t(`tests.attempt_status.${status}`)}</Badge>
}

export function AssessmentStatusBadge({ status }: { status: AssessmentStatus }) {
  const { t } = useTranslation()
  return <Badge tone={ASSESSMENT_TONE[status]}>{t(`tests.status.${status}`)}</Badge>
}
