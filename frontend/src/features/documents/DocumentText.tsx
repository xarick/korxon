import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

/** `**qalin**` va to'ldirilmagan {{o'zgaruvchi}}larni belgilaydi. */
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*.+?\*\*|\{\{[^{}]*\}\})/g).map((part, i) => {
    if (part.startsWith('**') && part.length > 4) return <strong key={i}>{inline(part.slice(2, -2))}</strong>
    if (part.startsWith('{{')) return <mark key={i} className="rounded bg-amber-100 px-0.5 text-amber-900">{part}</mark>
    return part
  })
}

/** Hujjat matnining ko'rinishi — belgilash qoidalari backend'dagi core/docgen.py bilan bir xil. */
export function DocumentText({ text, className }: { text: string; className?: string }) {
  return (
    <div className={cn('space-y-1.5 font-serif text-[15px] leading-relaxed break-words text-slate-900', className)}>
      {text.split('\n').map((raw, i) => {
        const line = raw.trim()
        if (!line) return <div key={i} className="h-2" />
        if (line.startsWith('## ')) return <p key={i} className="font-bold">{inline(line.slice(3))}</p>
        if (line.startsWith('# ')) return <p key={i} className="text-center text-lg font-bold">{inline(line.slice(2))}</p>
        if (line.startsWith('> ')) return <p key={i} className="text-right">{inline(line.slice(2))}</p>
        if (line.startsWith('- ')) return <p key={i} className="pl-6 before:mr-2 before:content-['•']">{inline(line.slice(2))}</p>
        const split = line.indexOf('||')
        if (split >= 0) {
          return (
            <div key={i} className="flex justify-between gap-6">
              <span>{inline(line.slice(0, split).trim())}</span>
              <span className="text-right">{inline(line.slice(split + 2).trim())}</span>
            </div>
          )
        }
        return <p key={i} className="text-justify">{inline(line)}</p>
      })}
    </div>
  )
}
