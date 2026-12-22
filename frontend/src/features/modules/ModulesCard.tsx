import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { useMeta } from '@/api/auth'
import { useSaveModules } from '@/api/modules'
import { Card, CardHeader, Checkbox } from '@/components/ui'
import { errorMessage } from '@/lib/api'
import type { ModuleCode } from '@/types/modules'

import { MODULES, REQUIRES } from './modules'

/** Tashkilotga keraksiz modullarni o'chirish. Darhol saqlanadi, ma'lumotlar o'chmaydi. */
export function ModulesCard() {
  const { t } = useTranslation()
  const { data: meta } = useMeta()
  const save = useSaveModules()
  if (!meta) return null

  const toggle = (module: ModuleCode, on: boolean) => {
    const enabled = new Set(meta.modules)
    if (on) {
      enabled.add(module)
      const needed = REQUIRES[module]
      if (needed) enabled.add(needed)
    } else {
      enabled.delete(module)
      for (const [child, parent] of Object.entries(REQUIRES)) if (parent === module) enabled.delete(child as ModuleCode)
    }
    save.mutate(MODULES.filter((m) => enabled.has(m)), {
      onSuccess: () => toast.success(t('common.saved')),
      onError: (e) => toast.error(errorMessage(e)),
    })
  }

  return (
    <Card className="lg:col-span-2">
      <CardHeader title={t('modules.title')} description={t('modules.hint')} />
      <div className="grid gap-3 px-5 py-5 sm:grid-cols-2 lg:grid-cols-3">
        {MODULES.map((module) => {
          const needed = REQUIRES[module]
          return (
            <Checkbox
              key={module}
              checked={meta.modules.includes(module)}
              disabled={save.isPending}
              onChange={(e) => toggle(module, e.target.checked)}
              label={
                <span>
                  {t(`modules.names.${module}`)}
                  {needed && <span className="block text-xs text-slate-500">{t('modules.requires', { name: t(`modules.names.${needed}`) })}</span>}
                </span>
              }
            />
          )
        })}
      </div>
    </Card>
  )
}
