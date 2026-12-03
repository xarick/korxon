import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

export default function NotFoundPage() {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-[50vh] flex-col items-center justify-center text-center">
      <p className="text-6xl font-bold text-slate-200">404</p>
      <h1 className="mt-4 text-xl font-semibold text-slate-900">{t('not_found.title')}</h1>
      <Link to="/" className="mt-4 text-sm font-medium text-brand-700 hover:underline">
        {t('not_found.back')}
      </Link>
    </div>
  )
}
