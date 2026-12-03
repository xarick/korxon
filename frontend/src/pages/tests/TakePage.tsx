import { useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'

import { TakeAttempt } from '@/features/assessments/TakeAttempt'
import { api } from '@/lib/api'

export default function TakePage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  return (
    <TakeAttempt
      client={api}
      base="/testing"
      attemptId={Number(id)}
      exitLabel={t('tests.back_to_list')}
      onExit={() => {
        void qc.invalidateQueries({ queryKey: ['testing'] })
        void qc.invalidateQueries({ queryKey: ['dashboard'] })
        navigate('/tests')
      }}
    />
  )
}
