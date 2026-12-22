import { BadgeCheck, XCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router'

import { useCertificate } from '@/api/modules'
import { AuthShell } from '@/components/auth/AuthShell'
import { InfoItem, PageLoader } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { formatDate } from '@/lib/utils'

/** Sertifikat haqiqiyligini tekshirish (QR kod orqali ochiladi). */
export default function VerifyPage() {
  const { t } = useTranslation()
  const { data, isLoading, error } = useCertificate(useParams().code ?? '')
  return (
    <AuthShell title={t('courses.verify_title')}>
      {isLoading ? (
        <PageLoader />
      ) : data ? (
        <div className="space-y-5">
          <p className="flex items-center gap-2 font-medium text-emerald-700"><BadgeCheck className="size-5" />{t('courses.verify_ok')}</p>
          <dl className="space-y-4">
            <InfoItem label={t('courses.verify_name')} value={data.full_name} />
            <InfoItem label={t('courses.verify_course')} value={data.course} />
            <InfoItem label={t('courses.verify_date')} value={formatDate(data.completed_at)} />
            {data.organization && <InfoItem label={t('nav.organization')} value={data.organization} />}
          </dl>
        </div>
      ) : (
        <p className="flex items-center gap-2 text-red-600"><XCircle className="size-5 shrink-0" />{errorMessage(error)}</p>
      )}
    </AuthShell>
  )
}
