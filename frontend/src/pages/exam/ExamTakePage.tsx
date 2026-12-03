import { useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'

import { TakeAttempt } from '@/features/assessments/TakeAttempt'
import { examApi } from '@/lib/examApi'

export default function ExamTakePage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  return (
    <TakeAttempt
      client={examApi}
      base="/exam"
      attemptId={Number(id)}
      exitLabel={t('exam.back')}
      onExit={async () => {
        // Hamma test topshirilgan bo'lsa kirish yopiladi: avval profilni yangilab, keyin ro'yxatga o'tamiz
        qc.removeQueries({ queryKey: ['exam', 'assessments'] })
        await qc.refetchQueries({ queryKey: ['exam', 'me'] })
        navigate('/exam')
      }}
    />
  )
}
