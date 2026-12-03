import type { EnumName } from '@/lib/constants'

export type FieldType = 'text' | 'textarea' | 'date' | 'number' | 'email' | 'enum' | 'branch' | 'department' | 'position' | 'manager'

export interface FieldDef {
  name: string
  type?: FieldType
  enumName?: EnumName
  required?: boolean
  /** Formada butun qatorni egallaydi */
  wide?: boolean
  /** Faqat to'liq ko'rinishda mavjud */
  private?: boolean
  hint?: boolean
  inputMode?: 'numeric' | 'tel' | 'decimal'
  maxLength?: number
}

export interface SectionDef {
  key: string
  fields: FieldDef[]
}

/** Xodim kartochkasi bo'limlari — forma ham, ko'rish sahifasi ham shundan quriladi. */
export const SECTIONS: SectionDef[] = [
  {
    key: 'personal',
    fields: [
      { name: 'last_name', required: true },
      { name: 'first_name', required: true },
      { name: 'middle_name' },
      { name: 'gender', type: 'enum', enumName: 'gender' },
      { name: 'birth_date', type: 'date', private: true },
      { name: 'birth_place', private: true },
      { name: 'nationality', private: true },
      { name: 'citizenship', private: true },
      { name: 'marital_status', type: 'enum', enumName: 'marital_status', private: true },
      { name: 'children_count', type: 'number', private: true },
      { name: 'photo_url', wide: true },
    ],
  },
  {
    key: 'work',
    fields: [
      { name: 'employee_number', hint: true, maxLength: 32 },
      { name: 'employment_status', type: 'enum', enumName: 'employment_status' },
      { name: 'branch_id', type: 'branch' },
      { name: 'department_id', type: 'department' },
      { name: 'position_id', type: 'position' },
      { name: 'manager_id', type: 'manager' },
      { name: 'employment_type', type: 'enum', enumName: 'employment_type', private: true },
      { name: 'hire_date', type: 'date' },
      { name: 'probation_end_date', type: 'date', private: true },
      { name: 'contract_number', private: true },
      { name: 'contract_date', type: 'date', private: true },
      { name: 'contract_end_date', type: 'date', private: true },
      { name: 'work_schedule', private: true },
      { name: 'rate', type: 'number', hint: true, inputMode: 'decimal', private: true },
      { name: 'salary', type: 'number', inputMode: 'decimal', private: true },
      { name: 'salary_currency', maxLength: 3, private: true },
      { name: 'office_location' },
      { name: 'dismissal_date', type: 'date', private: true },
      { name: 'dismissal_reason', type: 'textarea', wide: true, private: true },
    ],
  },
  {
    key: 'contacts',
    fields: [
      { name: 'phone', inputMode: 'tel' },
      { name: 'phone_secondary', inputMode: 'tel', private: true },
      { name: 'work_phone', inputMode: 'tel' },
      { name: 'internal_phone', inputMode: 'tel' },
      { name: 'email', type: 'email' },
      { name: 'personal_email', type: 'email', private: true },
      { name: 'telegram_username' },
    ],
  },
  {
    key: 'documents',
    fields: [
      { name: 'pinfl', hint: true, inputMode: 'numeric', maxLength: 14, private: true },
      { name: 'inn', hint: true, inputMode: 'numeric', maxLength: 9, private: true },
      { name: 'passport_series', maxLength: 4, private: true },
      { name: 'passport_number', private: true },
      { name: 'passport_issued_by', private: true },
      { name: 'passport_issued_date', type: 'date', private: true },
      { name: 'passport_expiry_date', type: 'date', private: true },
      { name: 'driver_license_number', private: true },
      { name: 'driver_license_categories', private: true },
    ],
  },
  {
    key: 'address',
    fields: [
      { name: 'region', private: true },
      { name: 'district', private: true },
      { name: 'address_registered', type: 'textarea', wide: true, private: true },
      { name: 'address_actual', type: 'textarea', wide: true, private: true },
    ],
  },
  {
    key: 'education',
    fields: [
      { name: 'education_level', type: 'enum', enumName: 'education_level', private: true },
      { name: 'education_institution', private: true },
      { name: 'specialty', private: true },
      { name: 'graduation_year', type: 'number', private: true },
      { name: 'academic_degree', private: true },
      { name: 'languages', private: true },
    ],
  },
  {
    key: 'bank',
    fields: [
      { name: 'bank_name', private: true },
      { name: 'bank_account', hint: true, inputMode: 'numeric', maxLength: 20, private: true },
      { name: 'bank_mfo', hint: true, inputMode: 'numeric', maxLength: 5, private: true },
    ],
  },
  {
    key: 'emergency',
    fields: [
      { name: 'emergency_contact_name', private: true },
      { name: 'emergency_contact_phone', inputMode: 'tel', private: true },
      { name: 'emergency_contact_relation', private: true },
    ],
  },
  {
    key: 'other',
    fields: [
      { name: 'military_status', type: 'enum', enumName: 'military_status', private: true },
      { name: 'military_rank', private: true },
      { name: 'notes', type: 'textarea', wide: true, private: true },
    ],
  },
]

export const ALL_FIELDS = SECTIONS.flatMap((s) => s.fields)
