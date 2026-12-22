import { useMeta } from '@/api/auth'
import type { ModuleCode } from '@/types/modules'

/** Modul yoqilganmi. Ma'lumot hali kelmagan bo'lsa — yoqilgan deb olinadi (sahifa miltillamasin). */
export function useModules() {
  const { data } = useMeta()
  return (module: ModuleCode) => !data || data.modules.includes(module)
}

export const MODULES: ModuleCode[] = [
  'tasks', 'requests', 'attendance', 'bookings', 'announcements', 'documents', 'knowledge', 'helpdesk',
  'assessments', 'courses', 'surveys', 'candidates', 'onboarding', 'assets', 'warehouse',
]

/** Bu modullar boshqasisiz ishlamaydi (backend: core/modules.py). */
export const REQUIRES: Partial<Record<ModuleCode, ModuleCode>> = {
  courses: 'assessments',
  candidates: 'assessments',
}
