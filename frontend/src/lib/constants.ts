import type { EmploymentStatus, PositionCategory, SystemRole } from '@/types/api'

export const ROLES: SystemRole[] = ['super_admin', 'admin', 'director', 'manager', 'moderator', 'employee']

export const ENUMS = {
  gender: ['male', 'female'],
  marital_status: ['single', 'married', 'divorced', 'widowed'],
  education_level: ['secondary', 'vocational', 'incomplete_higher', 'bachelor', 'master', 'phd', 'doctor'],
  employment_type: ['full_time', 'part_time', 'contract', 'internship', 'remote'],
  employment_status: ['active', 'probation', 'on_leave', 'maternity_leave', 'suspended', 'dismissed'],
  military_status: ['served', 'not_served', 'exempt', 'reserve', 'not_applicable'],
  position_category: ['leadership', 'manager', 'specialist', 'worker', 'technical', 'other'],
} as const satisfies Record<string, readonly string[]>

export type EnumName = keyof typeof ENUMS

export const POSITION_CATEGORIES = ENUMS.position_category as readonly PositionCategory[]

export const STATUS_TONE: Record<EmploymentStatus, 'green' | 'blue' | 'amber' | 'purple' | 'red' | 'gray'> = {
  active: 'green',
  probation: 'blue',
  on_leave: 'amber',
  maternity_leave: 'purple',
  suspended: 'red',
  dismissed: 'gray',
}

export const ROLE_TONE: Record<string, 'red' | 'blue' | 'purple' | 'amber' | 'green' | 'gray'> = {
  super_admin: 'red',
  admin: 'purple',
  director: 'blue',
  manager: 'amber',
  moderator: 'green',
  employee: 'gray',
}
