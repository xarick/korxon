import { CheckCircle2, Download, FileSpreadsheet, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useImportEmployees } from '@/api/resources'
import { Button, Modal } from '@/components/ui'
import { downloadFile, errorMessage } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { ImportReport } from '@/types/api'

export function ImportModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation()
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [report, setReport] = useState<ImportReport | null>(null)
  const [dragging, setDragging] = useState(false)
  const mutation = useImportEmployees()

  const close = () => {
    setFile(null)
    setReport(null)
    mutation.reset()
    onClose()
  }

  const run = async (dryRun: boolean) => {
    if (!file) return
    try {
      const result = await mutation.mutateAsync({ file, dryRun })
      setReport(result)
      if (!dryRun) toast.success(t('import.done'))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }

  const pick = (f: File | undefined | null) => {
    if (!f) return
    setFile(f)
    setReport(null)
  }

  const finished = report && !report.dry_run

  return (
    <Modal
      open={open}
      onClose={close}
      title={t('import.title')}
      size="lg"
      footer={
        finished ? (
          <Button onClick={close}>{t('common.close')}</Button>
        ) : (
          <>
            <Button variant="secondary" onClick={close}>
              {t('common.cancel')}
            </Button>
            <Button variant="secondary" disabled={!file} loading={mutation.isPending && mutation.variables?.dryRun} onClick={() => run(true)}>
              {t('import.check')}
            </Button>
            <Button disabled={!file} loading={mutation.isPending && !mutation.variables?.dryRun} icon={<Upload className="size-4" />} onClick={() => run(false)}>
              {t('import.run')}
            </Button>
          </>
        )
      }
    >
      <ol className="space-y-5">
        <li>
          <p className="font-medium text-slate-900">1. {t('import.step1')}</p>
          <p className="mt-1 text-sm text-slate-500">{t('import.step1_hint')}</p>
          <Button
            variant="outline"
            size="sm"
            className="mt-3"
            icon={<Download className="size-4" />}
            onClick={() => downloadFile('/employees/import/template', undefined, 'template.xlsx').catch((e) => toast.error(errorMessage(e)))}
          >
            {t('import.download_template')}
          </Button>
        </li>
        <li>
          <p className="font-medium text-slate-900">2. {t('import.step2')}</p>
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => {
              e.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragging(false)
              pick(e.dataTransfer.files[0])
            }}
            className={cn(
              'mt-3 flex w-full flex-col items-center gap-2 rounded-xl border-2 border-dashed px-4 py-8 text-center transition-colors',
              dragging ? 'border-brand-500 bg-brand-50' : 'border-slate-300 hover:border-brand-400 hover:bg-slate-50',
            )}
          >
            <FileSpreadsheet className="size-8 text-emerald-600" />
            <span className="text-sm font-medium text-slate-700">{file ? file.name : t('import.choose_file')}</span>
            <span className="text-xs text-slate-500">{t('import.file_hint')}</span>
          </button>
          <input
            ref={inputRef}
            type="file"
            accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            className="hidden"
            onChange={(e) => {
              pick(e.target.files?.[0])
              e.target.value = ''
            }}
          />
          <p className="mt-2 text-xs text-slate-500">{t('import.rules')}</p>
        </li>
      </ol>

      {report && (
        <div className="mt-6 rounded-xl border border-slate-200 p-4">
          <p className="flex items-center gap-2 font-medium text-slate-900">
            {!report.dry_run && <CheckCircle2 className="size-5 text-emerald-600" />}
            {report.dry_run ? t('import.dry_run_done') : t('import.done')}
          </p>
          <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {(
              [
                ['total', report.total, 'text-slate-900'],
                ['created', report.created, 'text-emerald-700'],
                ['updated', report.updated, 'text-blue-700'],
                ['failed', report.failed, report.failed ? 'text-red-600' : 'text-slate-900'],
              ] as const
            ).map(([key, value, color]) => (
              <div key={key} className="rounded-lg bg-slate-50 px-3 py-2">
                <dt className="text-xs text-slate-500">{t(`import.${key}`)}</dt>
                <dd className={cn('text-xl font-semibold tabular-nums', color)}>{value}</dd>
              </div>
            ))}
          </dl>
          {report.errors.length > 0 && (
            <ul className="mt-4 max-h-56 space-y-1 overflow-y-auto rounded-lg bg-red-50 p-3 text-sm">
              {report.errors.map((err) => (
                <li key={err.row} className="text-red-800">
                  <span className="font-medium">{t('import.row', { row: err.row })}:</span> {err.message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Modal>
  )
}
