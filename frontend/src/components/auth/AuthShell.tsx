import type { ReactNode } from 'react'

import { LanguageSwitcher } from '@/components/layout/LanguageSwitcher'

/** Parolni tiklash sahifalari uchun sodda qobiq. */
export function AuthShell({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col bg-white">
      <div className="flex justify-end p-4">
        <LanguageSwitcher />
      </div>
      <div className="flex flex-1 items-center justify-center px-4 pb-24">
        <div className="w-full max-w-sm">
          <img src="/favicon.svg" alt="" className="mb-8 size-12 rounded-xl" />
          <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
          {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
          <div className="mt-8">{children}</div>
        </div>
      </div>
    </div>
  )
}
