import { Star } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { Button, Field, Modal, Textarea } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import { cn } from '@/lib/utils'

interface FeedbackModalProps {
  title: string
  onClose: () => void
  onSubmit: (data: Record<string, unknown>) => Promise<unknown>
}

/** Suhbat xulosasi: natija, baho va izoh. */
export function FeedbackModal({ title, onClose, onSubmit }: FeedbackModalProps) {
  const { t } = useTranslation()
  const [result, setResult] = useState<'passed' | 'failed' | null>(null)
  const [rating, setRating] = useState<number | null>(null)
  const [feedback, setFeedback] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async () => {
    setBusy(true)
    try {
      await onSubmit({ result, rating, feedback: feedback.trim() || null })
      toast.success(t('common.saved'))
      onClose()
    } catch (e) {
      toast.error(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={t('interviews.give_result')}
      description={title}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={busy} disabled={!result} onClick={submit}>{t('common.save')}</Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-2">
          {(['passed', 'failed'] as const).map((r) => (
            <button
              key={r}
              type="button"
              aria-pressed={result === r}
              onClick={() => setResult(r)}
              className={cn(
                'rounded-lg border px-3 py-2.5 text-sm font-medium',
                result !== r && 'border-slate-300 text-slate-700 hover:bg-slate-50',
                result === r && (r === 'passed' ? 'border-emerald-500 bg-emerald-50 text-emerald-800' : 'border-red-400 bg-red-50 text-red-800'),
              )}
            >
              {t(`interviews.results.${r}`)}
            </button>
          ))}
        </div>
        <Field label={t('interviews.rating')}>
          <div className="flex gap-1">
            {[1, 2, 3, 4, 5].map((n) => (
              <button key={n} type="button" aria-label={String(n)} onClick={() => setRating(n === rating ? null : n)} className="p-1 text-amber-500">
                <Star className={cn('size-6', rating && n <= rating ? 'fill-current' : 'text-slate-300')} />
              </button>
            ))}
          </div>
        </Field>
        <Field label={t('interviews.feedback')}><Textarea rows={5} maxLength={5000} value={feedback} onChange={(e) => setFeedback(e.target.value)} /></Field>
      </div>
    </Modal>
  )
}
