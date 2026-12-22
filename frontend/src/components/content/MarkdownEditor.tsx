import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Tabs, Textarea } from '@/components/ui'

import { Markdown } from './Markdown'

/** Markdown matn maydoni: yozish va ko'rish. */
export function MarkdownEditor({ value, onChange, rows = 14 }: { value: string; onChange: (v: string) => void; rows?: number }) {
  const { t } = useTranslation()
  const [tab, setTab] = useState<'write' | 'preview'>('write')
  return (
    <div className="space-y-2">
      <Tabs value={tab} onChange={setTab} tabs={[{ value: 'write', label: t('editor.write') }, { value: 'preview', label: t('editor.preview') }]} />
      {tab === 'write' ? (
        <>
          <Textarea rows={rows} value={value} onChange={(e) => onChange(e.target.value)} className="font-mono text-[13px]" />
          <p className="text-xs text-slate-500">{t('editor.markdown_hint')}</p>
        </>
      ) : (
        <div className="min-h-40 rounded-lg border border-slate-200 px-4 py-3">
          <Markdown>{value || '—'}</Markdown>
        </div>
      )}
    </div>
  )
}
