import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { changeLanguage } from '@/api/auth'
import { LANGUAGES } from '@/i18n'
import { errorMessage } from '@/lib/api'
import { cn } from '@/lib/utils'

export function LanguageSwitcher({ className }: { className?: string }) {
  const { i18n } = useTranslation()
  return (
    <div className={cn('inline-flex rounded-lg bg-slate-100 p-0.5', className)}>
      {LANGUAGES.map((lng) => (
        <button
          key={lng}
          type="button"
          onClick={() => changeLanguage(lng).catch((e) => toast.error(errorMessage(e)))}
          className={cn(
            'rounded-md px-2.5 py-1 text-xs font-semibold uppercase transition-colors',
            i18n.language === lng ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700',
          )}
        >
          {lng}
        </button>
      ))}
    </div>
  )
}
